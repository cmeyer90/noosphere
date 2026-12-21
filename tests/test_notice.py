"""The feedback job can only update its own comment on the current PR."""

import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from review import notice
from tools import github

BOT = {"id": 41898282, "type": "Bot", "login": "github-actions[bot]"}
HEAD, BASE = "a" * 40, "b" * 40


class Note(unittest.TestCase):
    def setUp(self):
        self.comments = []
        self.statuses = [
            {
                "context": name,
                "state": "failure",
                "creator": BOT,
                "target_url": notice.ROOT + "/actions/runs/8",
            }
            for name in notice.CONTEXTS
        ]
        self.main = BASE
        self.pr = {
            "state": "open",
            "locked": False,
            "head": {"sha": HEAD},
            "base": {"ref": "main", "sha": BASE, "repo": {"full_name": github.REPO}},
        }

    def send(self, keys="READING_LOCATION.VAGUE", result=None, summary="", **jobs):
        routes = {
            "issues/7/comments?per_page=100&page=1": self.comments,
            f"commits/{HEAD}/statuses?per_page=100": self.statuses,
            "pulls/7": self.pr,
            "commits/main": {"sha": self.main},
        }
        with (
            patch.dict(os.environ, GITHUB_STEP_SUMMARY=summary),
            patch("sys.stdout", new_callable=io.StringIO) as log,
            patch.object(github, "request", side_effect=routes.__getitem__),
            patch.object(notice, "request") as write,
        ):
            write.side_effect = result or (
                lambda method, endpoint, data: {
                    "user": BOT,
                    "id": int(endpoint.split("/")[-1]) if method == "PATCH" else 3,
                    **data,
                }
            )
            try:
                notice.notify(7, HEAD, 8, BASE, keys, **jobs)
            finally:
                self.log = log.getvalue()
        return write

    def test_feedback_is_specific_and_machine_readable(self):
        self.comments.append({"id": 2, "user": BOT | {"id": 10}, "body": notice.MARK})
        method, path, data = self.send().call_args.args
        self.assertEqual((method, path), ("POST", "issues/7/comments"))
        body = data["body"]
        self.assertIn("Specify a section", body)
        packet = json.loads(body.split("```json\n")[1].split("\n```")[0])
        self.assertEqual((packet["head_sha"], packet["pr"], packet["status"]), (HEAD, 7, "held"))
        self.assertEqual(packet["problems"][0]["code"], "READING_LOCATION.VAGUE")
        self.assertNotIn("@author", self.send("@author").call_args.args[2]["body"])
        self.comments.append({"id": 3, "user": BOT, "body": body})
        self.send().assert_not_called()
        self.assertEqual(self.send("BASE").call_args.args[:2], ("PATCH", "issues/comments/3"))

    def test_success_resolves_only_an_existing_note(self):
        for status in self.statuses:
            status["state"] = "success"
        self.send().assert_not_called()
        self.comments.append({"id": 9, "user": BOT, "body": notice.MARK + "old"})
        method, path, data = self.send().call_args.args
        self.assertEqual((method, path), ("PATCH", "issues/comments/9"))
        self.assertIn("checks_passed", data["body"])
        self.assertEqual(self.log, "")

    def test_failed_publication_job_after_green_checks(self):
        for row in self.statuses:
            row["state"] = "success"
        for job in ["approval", "merge"]:
            data = self.send(**{job: "failure"}).call_args.args[2]
            self.assertIn(f'"code": "{job.upper()}"', data["body"])
            self.assertNotIn("checks_passed", data["body"])
        self.statuses[0]["state"] = "failure"
        self.assertIn(
            '"code": "BASE"', self.send("BASE", approval="failure").call_args.args[2]["body"]
        )

    def test_only_a_verified_current_merge_resolves_a_closed_pr(self):
        for row in self.statuses:
            row["state"] = "success"
        self.main = "d" * 40
        self.pr.update(state="closed", merged=True, merged_by=BOT, merge_commit_sha=self.main)
        self.send(merge="success").assert_not_called()
        self.comments.append({"id": 3, "user": BOT, "body": notice.MARK})
        self.send(merge="failure").assert_not_called()
        method, endpoint, data = self.send(merge="success").call_args.args
        self.assertEqual((method, endpoint), ("PATCH", "issues/comments/3"))
        self.assertIn("checks_passed", data["body"])
        self.pr["merged_by"] = BOT | {"id": 42}
        self.send(merge="success").assert_not_called()
        self.pr["merged_by"] = BOT
        self.main = "e" * 40
        self.send(merge="success").assert_not_called()

    def test_delivery_failure_keeps_a_safe_summary_and_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            summary = Path(tmp) / "summary"
            with self.assertRaisesRegex(SystemExit, notice.DELIVERY_ERROR):
                self.send("BASE", RuntimeError("untrusted response"), str(summary))
            expected = notice.body(7, HEAD, 8, True, "BASE") + "\n"
            self.assertEqual(summary.read_text(), expected)
            self.assertEqual(self.log, expected)
            self.statuses[0]["state"] = "pending"
            self.send("BASE", summary=str(summary))
            self.assertEqual(self.log, "")
            self.assertEqual(summary.read_text(), expected)

    def test_unconfirmed_comment_is_a_delivery_failure(self):
        with self.assertRaisesRegex(SystemExit, notice.DELIVERY_ERROR):
            self.send(result=lambda *args: {"user": BOT, "body": "different"})
        self.comments.append({"id": 7, "user": BOT, "body": notice.MARK})
        with self.assertRaisesRegex(SystemExit, notice.DELIVERY_ERROR):
            self.send(result=lambda method, url, data: {"user": BOT, "id": 8, **data})

    def test_moved_or_forged_results_never_write(self):
        for change in [{"creator": BOT | {"id": 1}}, {"target_url": "old"}, {"state": "pending"}]:
            self.statuses.insert(0, self.statuses[-1] | change)
            self.send().assert_not_called()
            self.statuses.pop(0)
        original = self.pr
        for change in [
            {"locked": True},
            {"state": "closed"},
            {"head": {"sha": BASE}},
            {"base": original["base"] | {"ref": "another"}},
        ]:
            self.pr = original | change
            self.send().assert_not_called()
        self.statuses.pop()
        self.send().assert_not_called()

    def test_behind_branch_gets_help_but_superseded_run_cannot_write(self):
        self.pr["base"]["sha"] = "c" * 40
        self.assertIn("latest main", self.send("BASE").call_args.args[2]["body"])
        self.main = "d" * 40
        self.send("BASE").assert_not_called()

    def test_isolated_job(self):
        job = (
            Path(".github/workflows/review.yml")
            .read_text()
            .split("\n  feedback:\n")[1]
            .split("\n\n  ")[0]
        )
        self.assertEqual(job.count(": write"), 1)
        self.assertIn("pull-requests: write", job)
        self.assertNotIn("issues:", job)
        self.assertIn("statuses: read", job)
        self.assertIn("contents: read", job)
        self.assertIn("needs.report.result == 'failure'", job)
        self.assertIn("needs.approve.result", job)
        self.assertIn("needs.merge.result", job)
        self.assertIn("ref: ${{ github.sha }}", job)
