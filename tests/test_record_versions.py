import unittest

from tools import github, knowledge, records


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
