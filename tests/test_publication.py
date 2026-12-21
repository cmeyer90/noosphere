"""Exercise the trusted approval and merge jobs against simulated GitHub state."""

import base64
import os
import tempfile
import unittest
from contextlib import ExitStack, redirect_stdout
from dataclasses import replace
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from review import audit, collect, complete, evidence, judge, policy, propose, publish
from tests.test_atlas import corpus
from tests.test_review import GUIDE, META, PATH, blob, files, raw
from tests.test_source_catalog import packet as source_packet
from tools import github

BOT = {"id": 41898282, "login": "github-actions[bot]", "type": "Bot"}
AUTHOR = {"id": 32, "login": "researcher", "type": "User"}
HEAD, BASE, OTHER = "a" * 40, "b" * 40, "c" * 40
META_FIELDS = {"title": META["title"], "body": META["description"]}
ROOT = Path(__file__).resolve().parents[1]
SOURCE = "sources/study.json"


class Boundaries(unittest.TestCase):
    def test_eligible_diffs(self):
        topic = "data/topics/primes.json"
        field = "data/fields/new-area.json"
        for kind, paths in [
            ("finding", [PATH, GUIDE]),
            ("guide", [GUIDE]),
            ("source", [SOURCE]),
            ("expansion", [topic]),
            ("expansion", [field, topic]),
        ]:
            self.assertTrue(collect.research_only(kind, paths))
            publish.check_files(
                kind, [{"filename": p, "status": "added"} for p in paths], len(paths)
            )
        publish.check_files("guide", [{"filename": GUIDE, "status": "modified"}], 1)
        publish.check_files("expansion", [{"filename": topic, "status": "modified"}], 1)

    def test_no_trusted_file_or_wrong_group_gets_automatic_approval(self):
        for path in [
            ".github/CODEOWNERS",
            ".github/workflows/review.yml",
            "review/publish.py",
            "sources/nested/example.json",
            "site/app.js",
            "tools/records.py",
            "AGENTS.md",
            "docs/review.md",
            "README.md",
            "tests/test_publication.py",
            "data/fields/../../site/app.js",
            "data/guides/nested/entry.json",
            "data/guides/claim.json.js",
            "data/guides/two.json\n",
            "data/guides/bad.JSoN",
        ]:
            for kind in ["guide", "finding", "expansion", "maintenance", "source"]:
                self.assertFalse(collect.research_only(kind, [path]))
                self.assertFalse(collect.research_only(kind, [PATH, GUIDE, path]))
        for kind, paths in [
            ("finding", [PATH, "data/guides/different.json"]),
            ("finding", [PATH]),
            ("guide", [PATH]),
            ("expansion", ["data/fields/new.json"]),
            ("guide", [GUIDE, GUIDE]),
            ("expansion", [GUIDE]),
            ("maintenance", [GUIDE]),
            ("source", [SOURCE, "sources/other.json"]),
            ("source", [SOURCE, GUIDE]),
        ]:
            self.assertFalse(collect.research_only(kind, paths))

    def test_operation_count_rename_and_replacement(self):
        for status in ("removed", "renamed", "modified"):
            with self.assertRaises(policy.Hold):
                publish.check_files("source", [{"filename": SOURCE, "status": status}], 1)
        guide = {"filename": GUIDE, "status": "added"}
        for change in [{"status": "removed"}, {"status": "renamed"}, {"previous_filename": "a"}]:
            with self.assertRaises(policy.Hold):
                publish.check_files("guide", [guide | change], 1)
        with self.assertRaises(policy.Hold):
            publish.check_files("guide", [guide], 2)
        with self.assertRaises(policy.Hold):
            publish.check_files("finding", [guide, {"filename": PATH, "status": "modified"}], 2)

    def test_code_ownership_covers_every_other_file(self):
        owners = (ROOT / ".github/CODEOWNERS").read_text()
        self.assertTrue(audit.owner_rules(owners))
        for text in [
            owners.replace("* @cmeyer90", "* @someone"),
            owners + "\n/site/\n",
            owners + "\n/sources/*.json\n",
        ]:
            self.assertFalse(audit.owner_rules(text))

    def test_workflow_separates_capabilities(self):
        text = (ROOT / ".github/workflows/review.yml").read_text()
        self.assertIn("permissions: {}", text)
        self.assertNotIn("pull_request.head.repo", text)
        self.assertEqual(text.count("persist-credentials: false"), text.count("actions/checkout@"))
        self.assertEqual(text.count("ref: ${{ github.sha }}"), text.count("actions/checkout@"))

        def job(name):
            return text.split(f"\n  {name}:\n", 1)[1].split("\n\n  ", 1)[0]

        self.assertNotIn(": write", job("audit"))
        for name, permission in [("approve", "pull-requests"), ("merge", "contents")]:
            block = job(name)
            self.assertIn("needs.audit.outputs.lane == 'research'", block)
            self.assertIn("github.event_name == 'pull_request_target'", block)
            self.assertIn(permission + ": write", block)
            self.assertEqual(block.count(": write"), 1)
        self.assertIn("needs.merge.result == 'success'", job("complete"))
        self.assertIn("issues: write", job("complete"))
        self.assertEqual(job("complete").count(": write"), 1)
        self.assertIn("needs.merge.result == 'success'", job("refresh"))
        self.assertIn("pages.yml/dispatches", job("refresh"))
        self.assertIn("-f ref=main", job("refresh"))
        self.assertIn("statuses: read", (ROOT / ".github/workflows/pages.yml").read_text())

    def test_public_source_check(self):
        packet = source_packet("https://example.org/study#page=2") | {"lane": "research"}
        with tempfile.TemporaryDirectory() as folder, patch.object(evidence, "_read") as read:
            read.return_value = b"302 text/html", b"redirect"
            with self.assertRaises(policy.Hold):
                evidence.download(packet, Path(folder))
            read.return_value = b"200 text/html", b"Access denied. " * 30
            evidence.download(packet, Path(folder))
            with self.assertRaises(policy.Hold):
                evidence.excerpts(packet, Path(folder))
            read.return_value = b"200 text/plain", b"Trial design and primary outcomes. " * 10
            evidence.download(packet, Path(folder))
            read.assert_called_with("https://example.org/study", evidence.LIMIT)
            evidence.excerpts(packet, Path(folder))
            self.assertFalse(packet["references"])

    def test_medical_research_requires_an_additional_decision(self):
        packet = policy.package(corpus(), files(), META)
        packet["lane"] = "research"
        packet["submission"]["medical_research"] = True
        evidence = [{"reference": 1, "passages": ["Public research methods."]}]
        for label in judge.MEDICAL:

            def predict(_instructions, choices, _payload, verdict=label):
                return verdict if choices is judge.MEDICAL else next(iter(choices))

            passed, report = judge.review(packet, evidence, predict)
            self.assertEqual(passed, label == "RESEARCH")
            self.assertIn("Medical research limits", report)
            self.assertIn("Research passed" if passed else "Publication held", report)

    def test_methods_review_must_pass_on_both_findings_and_guide_edits(self):
        packet = policy.package(corpus(), files(), META)
        packet["lane"] = "research"
        change = packet["submission"]
        evidence = [{"reference": 1, "passages": ["Source passage."]}]
        for medical in [True, False]:
            change["medical_research"] = medical
            change["specialist_review"] = not medical
            for kind in ["finding", "guide"]:
                change["type"] = kind
                for verdict in judge.METHODS:
                    seen = []

                    def review(prompt, choices, data, seen=seen, verdict=verdict):
                        if choices is judge.METHODS:
                            seen.append(prompt)
                            self.assertEqual(data["retrieved"], evidence)
                            self.assertEqual(data["guide"], change["reader_guide"])
                            return verdict
                        return next(iter(choices))

                    ok, report = judge.review(packet, evidence, review)
                    self.assertEqual(seen, [judge.CLINICAL if medical else judge.SPECIALIST])
                    self.assertEqual(ok, verdict == "JUSTIFIED")
                    self.assertEqual("Medical research limits" in report, medical)

    def test_task_label_adds_an_ai_check_without_owner_routing(self):
        issue = {"labels": [{"name": "specialist review"}]}
        with patch.object(github, "checked_issue", return_value=issue):
            change = policy.package(corpus(), files(), META, online=True)["submission"]
        self.assertTrue(change["specialist_review"])
        self.assertNotIn("owner_review", change)

    def test_reader_safety_can_hold_an_otherwise_clear_medical_guide(self):
        packet = policy.package(corpus(), files(), META)
        packet["lane"] = "research"
        change = packet["submission"]
        change.update(type="guide", medical_research=True)
        evidence = [{"reference": 1, "passages": ["Study description."]}]

        def review(prompt, choices, data):
            if prompt == judge.READER_SAFETY:
                self.assertEqual(data["connections"], change["reader_guide"]["connections"])
                self.assertNotIn("retrieved", data)
                self.assertNotIn("sources", data)
                return "ADVICE"
            return next(iter(choices))

        passed, report = judge.review(packet, evidence, review)
        self.assertFalse(passed)
        self.assertIn("Reader safety | **ADVICE**", report)

    def test_a_passing_scope_check_cannot_override_a_leading_topic(self):
        change = {"type": "expansion", "screened_topic": True, "changes": {}}
        packet = {"submission": change, "lane": "research", "metadata": {}}

        def review(prompt, choices, data):
            if prompt == judge.OPEN_TOPIC:
                return "UNSUPPORTED"
            return next(iter(choices))

        ok, report = judge.review(packet, [], review)
        self.assertFalse(ok)
        self.assertIn("Open question only", report)
        self.assertIn("Publication held", report)


class Publication(unittest.TestCase):
    def setUp(self):
        self.task = {
            "state": "open",
            "title": "Test",
            "user": {"login": github.OWNER},
            "labels": [{"name": "atlas-ready"}],
            "body": "### Question ID\ntriangular-numbers/hundred",
        }
        self.rev = publish.Revision(
            16,
            HEAD,
            BASE,
            "finding",
            policy.fingerprint(META_FIELDS),
            902,
            policy.task_snapshot(1, self.task),
        )
        self.pr = {
            **META_FIELDS,
            "state": "open",
            "labels": [],
            "locked": False,
            "head": {"sha": HEAD},
            "base": {"sha": BASE, "repo": {"full_name": github.REPO}, "ref": "main"},
            "changed_files": 2,
            "user": AUTHOR,
            "draft": False,
            "mergeable": True,
            "mergeable_state": "clean",
        }
        self.approval = {
            "user": BOT,
            "commit_id": HEAD,
            "state": "APPROVED",
            "body": github.approval_body(self.rev.link),
            "submitted_at": "2026-06-01",
        }
        self.statuses = [
            {
                "context": ctx,
                "state": "success",
                "target_url": self.rev.link,
                "creator": BOT,
                "created_at": "2026-06-01",
            }
            for ctx in publish.CONTEXTS
        ]
        self.checks = {"check_runs": [], "total_count": 0}
        self.reviews = []
        self.api = {
            "pulls/16/files?per_page=100": [
                {"filename": f, "status": "added"} for f in [PATH, GUIDE]
            ],
            "pulls/16": self.pr,
            "commits/main": {"sha": BASE},
            f"commits/{HEAD}/check-runs?filter=latest&per_page=100": self.checks,
            f"commits/{HEAD}/statuses?per_page=100&page=1": self.statuses,
            "pulls/16/reviews?per_page=100&page=1": self.reviews,
            "issues/1": self.task,
        }
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(redirect_stdout(StringIO()))
        stack.enter_context(patch.object(github, "request", side_effect=self.api.__getitem__))
        stack.enter_context(patch.object(publish.time, "sleep"))
        self.write = stack.enter_context(patch.object(publish, "request"))

    def test_approve_then_squash_exact_head(self):
        self.assertEqual(publish.guard(self.rev), (False, "clean"))
        self.pr["mergeable_state"] = "blocked"
        self.write.return_value = self.approval
        publish.approve(self.rev)
        self.write.assert_called_once_with(
            "POST",
            "pulls/16/reviews",
            {"event": "APPROVE", "commit_id": HEAD, "body": github.approval_body(self.rev.link)},
        )
        self.reviews.append(self.approval)
        publish.approve(self.rev)
        self.assertEqual(self.write.call_count, 1)
        self.pr["mergeable_state"] = "clean"
        self.write.return_value = {"merged": True, "sha": OTHER}
        publish.merge(self.rev)
        method, endpoint, body = self.write.call_args.args
        self.assertEqual((method, endpoint), ("PUT", "pulls/16/merge"))
        self.assertEqual((body["sha"], body["merge_method"]), (HEAD, "squash"))
        self.assertNotIn(self.pr["title"], body["commit_title"])

    def test_contributor_source_approval_merge_and_task_recheck(self):
        item = source_packet("https://example.org/paper")["submission"]["registration"]
        data = raw(item | {"task": 1})
        self.api["git/blobs/" + HEAD] = dict(
            sha=HEAD, encoding="base64", content=base64.b64encode(data).decode()
        )
        self.pr.update(body="Refs #1", changed_files=1)
        self.pr["head"]["repo"] = {"full_name": "researcher/fork"}
        self.api["pulls/16/files?per_page=100"] = [{"filename": SOURCE, "status": "added"}]
        self.api[f"compare/{BASE}...{HEAD}?per_page=1"] = {
            "status": "ahead",
            "merge_base_commit": {"sha": BASE},
        }

        def inspect():
            with (
                patch.object(collect, "git", return_value=BASE.encode()),
                patch.object(collect, "manifest", side_effect=[{}, {SOURCE: blob(SOURCE, data)}]),
                patch.object(collect.records, "load", return_value=corpus()),
            ):
                return collect.collect(16, HEAD, BASE)

        with patch.dict(self.pr, user=BOT, head={"sha": HEAD, "repo": {"full_name": github.REPO}}):
            self.assertEqual(inspect()["lane"], "owner")
        for body in ("Refs #1\nRefs #2", "Refs #1\nCloses: #1"):
            with patch.dict(self.pr, body=body), self.assertRaises(policy.Hold):
                inspect()
        packet = inspect()
        self.assertEqual(packet["lane"], "research")
        self.assertEqual(collect.completion_task(packet), "")
        rev = replace(
            self.rev,
            kind="source",
            task=packet["task"],
            metadata=policy.fingerprint(packet["metadata"]),
        )
        self.write.return_value = self.approval
        publish.approve(rev)
        self.reviews.append(self.approval)
        with patch.dict(self.task, state="closed"), self.assertRaises(policy.Hold):
            publish.merge(rev)
        self.assertEqual(self.write.call_count, 1)
        self.write.return_value = {"merged": True, "sha": OTHER}
        publish.merge(rev)
        self.assertEqual(self.write.call_args.args[2]["sha"], HEAD)

    def test_only_the_reviewed_closing_line_can_request_completion(self):
        packet = {
            "submission": {"type": "finding"},
            "lane": "research",
            "task": self.rev.task,
            "metadata": {"body": "Closes #1"},
        }
        self.assertEqual(collect.completion_task(packet), self.rev.task)
        self.assertEqual(collect.completion_task(packet | {"lane": "owner"}), "")
        self.assertEqual(collect.completion_task(packet | {"submission": {"type": "guide"}}), "")
        for body in ("Refs #1", "Closes #11", "Closes #1\nFixes #12", "Read #1"):
            packet["metadata"]["body"] = body
            self.assertEqual(collect.completion_task(packet), "")

    def test_finish_only_an_unchanged_open_issue(self):
        with patch.object(
            complete, "request", return_value={"number": 1, "state": "closed"}
        ) as write:
            complete.complete(self.rev.task, "finding")
            write.assert_called_once_with(
                "PATCH", "issues/1", {"state": "closed", "state_reason": "completed"}
            )
            write.reset_mock()
            with patch.dict(self.task, state="closed"):
                complete.complete(self.rev.task, "finding")
            for changes in [
                {"locked": True},
                {"labels": [{"name": "hold"}]},
                {"pull_request": {}},
                {"body": "Edited"},
                {"user": AUTHOR},
            ]:
                with patch.dict(self.task, changes), self.assertRaises(policy.Hold):
                    complete.complete(self.rev.task, "finding")
            with self.assertRaises(policy.Hold):
                complete.complete("invalid", "finding")
            write.assert_not_called()

    def test_no_approval_or_different_approval_stops_merge(self):
        for changes in [
            None,
            {"body": github.approval_body(self.rev.link + "1")},
            {"user": AUTHOR},
            {"user": BOT | {"id": 12}},
            {"commit_id": OTHER},
            {"state": "DISMISSED"},
            {"state": "CHANGES_REQUESTED"},
            {"body": ""},
        ]:
            self.reviews[:] = [] if changes is None else [self.approval | changes]
            with self.subTest(changes=changes), self.assertRaises(policy.Hold):
                publish.merge(self.rev)
        self.reviews[:] = [self.approval, self.approval | {"state": "DISMISSED"}]
        with self.assertRaises(policy.Hold):
            publish.merge(self.rev)
        self.write.assert_not_called()

    def test_human_objection_and_unresolved_github_block(self):
        self.reviews.extend([self.approval, {"user": AUTHOR, "state": "CHANGES_REQUESTED"}])
        with self.assertRaises(policy.Hold):
            publish.merge(self.rev)
        self.reviews.pop()
        for state in ["blocked", "behind", "dirty", "draft", "unknown", None]:
            self.pr["mergeable_state"] = state
            with self.assertRaises(policy.Hold):
                publish.merge(self.rev)
        self.write.assert_not_called()

    def test_pr_metadata_task_and_base_must_still_match(self):
        for changes in [
            {"draft": True},
            {"locked": True},
            {"user": BOT},
            {"state": "closed"},
            {"title": "Edited"},
            {"body": "Closes #999"},
            {"head": {"sha": OTHER}},
            {"changed_files": 3},
            {"mergeable": None},
            {"base": self.pr["base"] | {"ref": "other"}},
            {"base": self.pr["base"] | {"sha": OTHER}},
            {"labels": [{"name": "HoLD"}]},
            {"labels": [{"name": "security"}]},
        ]:
            with (
                patch.dict(self.pr, changes),
                self.subTest(changes=changes),
                self.assertRaises(policy.Hold),
            ):
                publish.approve(self.rev)
        for changes in [
            {"state": "closed"},
            {"body": "different scope"},
            {"locked": True},
            {"labels": [{"name": "hold"}]},
            {"user": AUTHOR},
        ]:
            with patch.dict(self.task, changes), self.assertRaises(policy.Hold):
                publish.approve(self.rev)
        self.api["commits/main"] = {"sha": OTHER}
        with self.assertRaises(policy.Hold):
            publish.approve(self.rev)
        self.write.assert_not_called()

    def test_latest_status_and_issuer_required(self):
        for changes in [
            {"state": "pending"},
            {"state": "failure"},
            {"target_url": self.rev.link + "1"},
            {"creator": BOT | {"type": "User"}},
            {"creator": BOT | {"id": 12}},
            {"creator": None},
        ]:
            with self.assertRaises(policy.Hold):
                publish.verify_statuses(
                    self.rev, [self.statuses[0] | changes] + self.statuses, self.checks
                )
        with self.assertRaises(policy.Hold):
            publish.verify_statuses(self.rev, self.statuses[:1], self.checks)
        self.statuses.append({"context": "Other check", "state": "error"})
        with self.assertRaises(policy.Hold):
            publish.approve(self.rev)
        self.write.assert_not_called()

    def test_other_pending_checks_or_incomplete_api_prevent_approval(self):
        run = {
            "app": {"id": publish.ACTIONS_APP},
            "details_url": self.rev.link + "/job/3",
            "status": "in_progress",
            "conclusion": None,
        }
        self.checks.update(total_count=1, check_runs=[run])
        self.assertEqual(publish.guard(self.rev), (False, "clean"))
        for changes in [
            {"app": {"id": 112}},
            {"details_url": None},
            {"details_url": self.rev.link + "1/job/3"},
            {"details_url": "other", "conclusion": "failure", "status": "completed"},
        ]:
            with patch.dict(run, changes), self.assertRaises(policy.Hold):
                publish.approve(self.rev)
        self.checks["total_count"] = 101
        with self.assertRaises(policy.Hold):
            publish.approve(self.rev)
        self.write.assert_not_called()

    def test_invalid_revision_cannot_publish(self):
        for changes in [
            {"head": BASE},
            {"head": "invalid"},
            {"kind": "maintenance"},
            {"kind": "source", "task": "none"},
            {"run": 0},
            {"number": -1},
            {"task": "none"},
            {"task": "../other"},
            {"metadata": ""},
        ]:
            with self.assertRaises(policy.Hold):
                replace(self.rev, **changes)
        with patch.dict(os.environ, {"GITHUB_EVENT_NAME": "workflow_dispatch"}):
            self.assertEqual(publish.main(), 1)
        self.write.assert_not_called()

    def test_api_must_confirm_approval_and_merge(self):
        self.write.return_value = self.approval | {"commit_id": OTHER}
        with self.assertRaises(policy.Hold):
            publish.approve(self.rev)
        self.reviews.append(self.approval)
        self.write.return_value = {"merged": False}
        with self.assertRaises(policy.Hold):
            publish.merge(self.rev)

    def test_public_receipt_needs_both_statuses_and_a_matching_native_review(self):
        self.api[f"commits/{OTHER}/pulls"] = [
            self.pr | {"merged_at": "2026-06-02", "merge_commit_sha": OTHER, "number": 16}
        ]
        for changes in [
            {},
            {"submitted_at": "2026-06-03"},
            {"user": BOT | {"id": 52}},
            {"state": "DISMISSED"},
            {"commit_id": OTHER},
            {"body": "Looks good"},
        ]:
            self.reviews[:] = [self.approval | changes]
            receipt = github.review_receipts(OTHER)[0]
            self.assertEqual(receipt["automation"], self.rev.link)
            self.assertEqual(receipt.get("approved_by_ai", False), not changes)
            self.assertEqual(receipt["reviewers"], [])
        self.reviews[:] = [self.approval]
        self.statuses.pop()
        self.assertEqual(github.review_receipts(OTHER), [{"pr": 16, "reviewers": []}])

    def test_changed_explanation_is_never_credited_to_the_finding(self):
        log = f":{OTHER}\ndata/guides/example.json\n:{BASE}\ndata/findings/example.json\ndata/guides/example.json"
        with (
            patch.object(github, "git", return_value=log.encode()),
            patch.object(
                github,
                "review_receipts",
                side_effect=lambda sha: [{"pr": 2}] if sha == OTHER else [],
            ),
        ):
            info = github.provenance(True)["example"]
        self.assertEqual(info["reviews"], [])
        self.assertEqual(info["guide"], {"sha": OTHER, "reviews": [{"pr": 2}]})


class OwnerProposal(unittest.TestCase):
    def test_maintenance_branch_requires_owner_dispatch_and_can_only_open_a_pr(self):
        env = {
            "GITHUB_REPOSITORY": github.REPO,
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_ACTOR": github.OWNER,
            "TRIGGERED_BY": github.OWNER,
            "GITHUB_SHA": BASE,
            "GITHUB_REF": "refs/heads/main",
            "BRANCH": "maintenance/example",
            "TITLE": "Improve the index",
            "DESCRIPTION": "An accessibility fix tested locally.",
        }
        tree = [blob("site/app.js", b"change")]
        api = {
            "commits/main": {"sha": BASE},
            "git/ref/heads/maintenance/example": {"object": {"sha": HEAD}},
            f"compare/{BASE}...{HEAD}?per_page=1": {
                "status": "ahead",
                "merge_base_commit": {"sha": BASE},
            },
            f"git/trees/{HEAD}?recursive=1": {"tree": tree, "truncated": False},
            f"git/trees/{BASE}?recursive=1": {"tree": [], "truncated": False},
        }
        with (
            patch.object(propose, "git", return_value=BASE.encode()),
            patch.object(github, "request", side_effect=api.__getitem__),
            patch.object(
                propose, "request", return_value={"number": 202, "user": BOT, "head": {"sha": HEAD}}
            ) as write,
        ):
            for changes in [
                {"GITHUB_ACTOR": "other"},
                {"TRIGGERED_BY": "other"},
                {"GITHUB_REF": "refs/heads/feature"},
                {"GITHUB_EVENT_NAME": "pull_request_target"},
                {"BRANCH": "main"},
                {"BRANCH": "../outside"},
                {"GITHUB_REPOSITORY": "other/repo"},
            ]:
                with self.assertRaises(policy.Hold):
                    propose.propose(env | changes)
            tree.append(blob(GUIDE, b"{}"))
            with self.assertRaises(policy.Hold):
                propose.propose(env)
            tree.pop()
            write.assert_not_called()
            self.assertEqual(propose.propose(env), (202, HEAD))
            write.assert_called_once_with(
                "POST",
                "pulls",
                {
                    "head": env["BRANCH"],
                    "base": "main",
                    "title": env["TITLE"],
                    "body": env["DESCRIPTION"],
                },
            )
