import unittest
from unittest.mock import patch

from tools import github, knowledge, pages, records


class Versions(unittest.TestCase):
    def setUp(self):
        self.data = records.load()
        self.key = "ten-rows"
        self.old = {"sha": "a" * 40, "reviews": [{"pr": 1}]}
        self.history = {"provenance": {self.key: self.old}, "commits": [{"sha": "c" * 40}]}
        self.data.update(knowledge=knowledge.index(self.data), github=self.history)

    def record(self):
        result = knowledge.export(self.data)
        self.assertEqual(result["local_changes"], self.history.get("local_changes", False))
        return next(
            f for row in result["questions"] for f in row["findings"] if f["id"] == self.key
        )

    def test_findings_and_guides_can_have_distinct_commits(self):
        self.assertIn("a" * 40 + "/data/guides/", self.record()["guide_permalink"])
        self.old["guide"] = {"sha": "b" * 40, "reviews": []}
        entry = self.record()
        self.assertIn("a" * 40 + "/data/findings/", entry["permalink"])
        self.assertIn("b" * 40 + "/data/guides/", entry["guide_permalink"])
        self.assertIn("/blob/main/", entry["url"])

    def test_changed_guide_never_inherits_an_approval(self):
        github.mark_local(self.history, ["data/guides/ten-rows.json"])
        entry = self.record()
        self.assertTrue(self.history["local_changes"])
        self.assertTrue(entry["permalink"])
        self.assertTrue(entry["provenance"]["reviews"])
        self.assertFalse(entry["provenance"]["guide"]["reviews"])
        self.assertIsNone(entry["guide_permalink"])

    def test_other_export_inputs_affect_the_snapshot_without_altering_reviews(self):
        for path in ("atlas.py", "review/access.json", "tools/branches.json"):
            self.history.pop("local_changes", None)
            github.mark_local(self.history, [path])
            self.assertTrue(self.history["local_changes"])
            self.assertTrue(self.record()["provenance"]["reviews"])

    def test_automated_lookup_failure_preserves_human_approval(self):
        sha = "a" * 40
        log = f":{sha}\ndata/findings/ten-rows.json"
        merged = {
            "base": {"ref": "main", "repo": {"full_name": github.REPO}},
            "head": {"sha": "b" * 40},
            "merged_at": "2026-02-01",
            "merge_commit_sha": sha,
            "number": 17,
            "user": {"login": "author"},
        }
        review = {
            "user": {"login": "reviewer", "type": "User"},
            "state": "APPROVED",
            "commit_id": "b" * 40,
            "submitted_at": "2026-01-31",
        }
        with (
            patch.object(github, "git", return_value=log.encode()),
            patch.object(github, "request", side_effect=[[merged], [review], TimeoutError]),
        ):
            self.history["provenance"] = github.provenance(True)
        history = self.record()["provenance"]
        self.assertEqual(history["review_lookup"], "partial")
        receipt = history["reviews"][0]
        self.assertEqual(receipt["reviewers"], ["reviewer"])
        self.assertEqual(receipt["automation_lookup"], "unavailable")
        self.assertNotIn("approved_by_ai", receipt)
        self.assertIn("Human approval", pages.approvals(history))
        receipt["reviewers"] = []
        self.assertEqual(pages.approvals(history), "Automated review history incomplete")

    def test_shallow_history_does_not_give_every_finding_the_last_commit_review(self):
        oldest, newer = "a" * 40, "b" * 40
        history = (
            f":{newer}\ndata/guides/ten-rows.json\n:{oldest}\n"
            "data/findings/ten-rows.json\ndata/guides/ten-rows.json\ndata/findings/another.json"
        )

        def short(*args):
            return {"rev-parse": "true", "rev-list": oldest, "log": history}[args[0]].encode()

        with (
            patch.object(github, "git", side_effect=short),
            patch.object(github, "review_receipts", return_value=[{"pr": 5}]) as fetch,
        ):
            info = github.provenance(True)
            fetch.assert_called_once_with(newer)
        self.assertEqual(
            info["another"], {"sha": oldest, "reviews": [], "review_lookup": "shallow"}
        )
        self.assertEqual(info[self.key]["reviews"], [])
        self.assertEqual(info[self.key]["guide"], {"sha": newer, "reviews": [{"pr": 5}]})

    def test_distinguish_failed_lookups_and_offline_builds_from_no_review(self):
        sha = "a" * 40
        log = f":{sha}\ndata/findings/ten-rows.json\ndata/findings/another.json"
        with (
            patch.object(github, "git", return_value=log.encode()),
            patch.object(github, "review_receipts", side_effect=TimeoutError) as fetch,
        ):
            self.assertEqual(github.provenance(False)[self.key]["review_lookup"], "offline")
            fetch.assert_not_called()
            result = github.provenance(True)
            fetch.assert_called_once_with(sha)
            self.assertEqual(result[self.key]["review_lookup"], "unavailable")
            self.assertEqual(result["another"]["review_lookup"], "unavailable")
        with (
            patch.object(github, "git", return_value=log.encode()),
            patch.object(github, "review_receipts", return_value=[]),
        ):
            self.assertNotIn("review_lookup", github.provenance(True)[self.key])

    def test_changed_finding_and_new_local_pair(self):
        github.mark_local(self.history, ["data/findings/ten-rows.json"])
        entry = self.record()
        self.assertIsNone(entry["permalink"])
        self.assertFalse(entry["provenance"]["reviews"])
        self.assertTrue(entry["guide_permalink"])
        self.history["provenance"].clear()
        github.mark_local(
            self.history, ["data/guides/ten-rows.json", "data/findings/ten-rows.json"]
        )
        self.assertIsNone(self.record()["permalink"])
        self.assertIsNone(self.record()["guide_permalink"])
