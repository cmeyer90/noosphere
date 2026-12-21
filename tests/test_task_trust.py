import base64
import json
import unittest
from unittest.mock import patch

from review import collect, complete, policy, propose
from tests.test_review import blob
from tools import github, records

QUESTION = "Which outcomes did the trial registry specify before enrollment?"
QID = "trial-outcomes/registry"


def labels(*names):
    return [{"name": name} for name in names]


class TaskTrust(unittest.TestCase):
    def setUp(self):
        self.data = records.load()
        self.task = {
            "number": 21,
            "state": "open",
            "title": "Map trial outcomes",
            "user": {"login": "github-actions[bot]", "type": "Bot", "id": 41898282},
            "labels": labels("accepted", "expansion", "specialist review"),
            "body": "\n\n".join(
                [
                    "<!-- noosphere-proposal-v1 17 " + "a" * 64 + " -->",
                    "Screened from #17 by [automated review](https://github.com/cmeyer90/noosphere/actions/runs/10).",
                    "### Question ID",
                    QID,
                    "### Field ID",
                    "medicine",
                    "### Research question",
                    QUESTION,
                    "### Approved path",
                    "data/topics/trial-outcomes.json",
                    "",
                ]
            ),
        }

    def test_screened_task(self):
        self.assertEqual(github.trim_issue(self.task)["proposal"], 17)
        for row in [
            {**self.task, "user": {"login": "outsider"}},
            {**self.task, "user": {**self.task["user"], "id": 1}},
            {**self.task, "body": self.task["body"].replace("from #17", "from #29")},
            {**self.task, "labels": labels("expansion", "accepted")},
            {**self.task, "labels": self.task["labels"] + labels("atlas-ready")},
        ]:
            self.assertFalse(github.screened(row))

        self.assertFalse(github.research_task(self.task))

    def test_screened_recheck_must_address_the_original_finding(self):
        row = {
            **self.task,
            "labels": labels("accepted", "atlas-ready", "source check", "correction"),
            "body": self.task["body"].split("### Question ID")[0]
            + "### Question ID\n\ntriangular-numbers/ten\n\n### Field ID\n\nmathematics\n\n"
            + "### Research question\n\nHow many dots are there?\n\n### Finding ID\n\nten-rows",
        }
        response = {"question": "triangular-numbers/ten", "issue": 21}
        with patch.object(github, "request", return_value=row):
            with self.assertRaises(records.Invalid):
                github.check_issue(response)
            self.assertIn(
                "Matched #21", github.check_issue({**response, "responds_to": "ten-rows"})
            )

            with patch.object(
                complete, "request", return_value={"number": 21, "state": "closed"}
            ) as post:
                complete.complete(policy.task_snapshot(21, row), "finding")
                self.assertEqual(post.call_args.args[1], "issues/21")

    def topic(self):
        return {
            "id": "trial-outcomes",
            "field": "medicine",
            "title": "Study outcomes",
            "summary": "A comparison of outcome information recorded at different stages.",
            "aliases": [],
            "questions": [{"id": QID, "text": QUESTION}],
            "links": [
                {
                    "topic": "clinical-trials",
                    "reason": "The registry defines the outcomes for comparison.",
                }
            ],
        }

    def test_expansion_pr_must_match_the_exact_approved_question(self):
        topic = self.topic()
        meta = {"owner_branch": False, "title": "Map trial outcomes", "description": "Refs #21"}

        def check(record):
            files = {"data/topics/trial-outcomes.json": json.dumps(record).encode()}
            return policy.package(self.data, files, meta, online=True)

        with patch.object(github, "request", return_value=self.task):
            packet = check(topic)
            self.assertEqual(packet["submission"]["type"], "expansion")
            self.assertTrue(packet["submission"]["screened_topic"])
            self.assertNotIn("owner_review", packet["submission"])
            for row in [
                {
                    **topic,
                    "questions": [
                        {
                            **topic["questions"][0],
                            "check": {"operation": "sum-range", "start": 1, "end": 2},
                        }
                    ],
                },
                {**topic, "field": "history"},
                {
                    **topic,
                    "questions": [{"id": QID, "text": "What other information was recorded?"}],
                },
                {
                    **topic,
                    "questions": topic["questions"]
                    + [{"id": "trial-outcomes/other", "text": "Who recorded it?"}],
                },
            ]:
                with self.assertRaises(policy.Hold):
                    check(row)

    def test_only_the_screened_topic_can_be_opened_by_actions(self):
        base, head = "b" * 40, "c" * 40
        env = {
            "GITHUB_REPOSITORY": github.REPO,
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_ACTOR": github.OWNER,
            "TRIGGERED_BY": github.OWNER,
            "GITHUB_SHA": base,
            "GITHUB_REF": "refs/heads/main",
            "BRANCH": "topic",
            "TITLE": "Map trial outcomes",
            "DESCRIPTION": "Closes #21",
        }
        repo = {"full_name": github.REPO}
        pr = {
            "number": 25,
            "user": self.task["user"],
            "state": "open",
            "head": {"sha": head, "repo": repo},
            "base": {"ref": "main", "repo": repo},
            "changed_files": 1,
            "title": env["TITLE"],
            "body": env["DESCRIPTION"],
        }
        raw = json.dumps(self.topic()).encode()
        entry = blob("data/topics/trial-outcomes.json", raw)
        api = {
            "issues/21": self.task,
            "pulls/25": pr,
            "commits/main": {"sha": base},
            "git/ref/heads/topic": {"object": {"sha": head}},
            f"compare/{base}...{head}?per_page=1": {
                "status": "ahead",
                "merge_base_commit": {"sha": base},
            },
            f"git/trees/{base}?recursive=1": {"tree": [], "truncated": False},
            f"git/trees/{head}?recursive=1": {"tree": [entry], "truncated": False},
            "git/blobs/" + entry["sha"]: {
                "encoding": "base64",
                "sha": entry["sha"],
                "content": base64.b64encode(raw).decode(),
            },
        }
        with (
            patch.object(collect, "git", return_value=base.encode()),
            patch.object(propose, "git", return_value=base.encode()),
            patch.object(github, "request", side_effect=api.__getitem__),
            patch.object(propose, "request", return_value=pr) as write,
        ):
            for changes in [
                {"user": {"login": github.OWNER}},
                {"state": "closed"},
                {"labels": self.task["labels"] + labels("hold")},
                {"body": self.task["body"].replace(QUESTION, "What was reported instead?")},
            ]:
                api["issues/21"] = self.task | changes
                with self.assertRaises(policy.Hold):
                    propose.propose(env)
                with self.assertRaises(policy.Hold):
                    collect.collect(25, head, base)
            write.assert_not_called()
            api["issues/21"] = self.task
            self.assertEqual(propose.propose(env), (25, head))
            write.assert_called_once()
            packet = collect.collect(25, head, base)
            self.assertEqual(packet["lane"], "screened")
            self.assertEqual(collect.completion_task(packet), "")
            with self.assertRaises(policy.Hold):
                collect.ready(pr)
            for source in [github.REPO, "outside/noosphere"]:
                contributor = pr | {
                    "user": {"id": 12, "login": "research-agent[bot]", "type": "Bot"},
                    "head": {"sha": head, "repo": {"full_name": source}},
                }
                api["pulls/25"] = contributor
                packet = collect.collect(25, head, base)
                self.assertEqual(packet["lane"], "research")
                task = policy.task_snapshot(21, self.task)
                self.assertEqual(collect.completion_task(packet), task)
                for changes in [{"draft": True}, {"locked": True}, {"labels": labels("hold")}]:
                    api["pulls/25"] = contributor | changes
                    with self.assertRaises(policy.Hold):
                        collect.collect(25, head, base)
            for changes in [
                {"draft": True},
                {"locked": True},
                {"labels": labels("hold")},
                {"head": {"sha": head, "repo": {"full_name": "another/repo"}}},
            ]:
                api["pulls/25"] = pr | changes
                with self.assertRaises(policy.Hold):
                    collect.collect(25, head, base)

    def test_complete_only_the_reviewed_task_kind_and_revision(self):
        task = policy.task_snapshot(21, self.task)
        with (
            patch.object(github, "request", return_value=self.task),
            patch.object(
                complete, "request", return_value={"number": 21, "state": "closed"}
            ) as write,
        ):
            for kind in ("guide", "finding"):
                with self.assertRaises(policy.Hold):
                    complete.complete(task, kind)
            for changes in [{"locked": True}, {"title": "Changed"}, {"user": {"login": "other"}}]:
                with patch.dict(self.task, changes), self.assertRaises(policy.Hold):
                    complete.complete(task, "expansion")
            write.assert_not_called()
            complete.complete(task, "expansion")
            write.assert_called_once_with(
                "PATCH", "issues/21", {"state": "closed", "state_reason": "completed"}
            )
