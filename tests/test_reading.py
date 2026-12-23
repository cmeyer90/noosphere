import unittest

from tools import knowledge, reading, records


class Reading(unittest.TestCase):
    def setUp(self):
        self.data = records.load()
        self.topics = self.data["topics"]

    def test_coverage(self):
        paths = reading.paths(self.topics)
        exported = knowledge.export(
            dict(
                self.data,
                knowledge=knowledge.index(self.data),
                paths=paths,
                github=dict(commits=[dict(sha="a" * 40)], provenance={}),
            )
        )
        self.assertEqual(exported["paths"], paths)
        self.assertEqual(
            {key for path in paths.values() for key in path["questions"]},
            {q["id"] for q in exported["questions"]},
        )
        self.assertEqual(paths["aps"]["questions"]["aps/populations"]["builds_on"], "aps/purpose")
        self.assertIn("infinity/fractions", paths["infinity"]["roots"])

    def test_branches(self):
        topics = {"tree": dict(questions=[dict(id="tree/" + key) for key in "abcde"])}
        branches = {"tree/a": "tree/b", "tree/c": "tree/a", "tree/d": "tree/b"}
        path = reading.paths(topics, branches)["tree"]
        self.assertEqual(path["roots"], ["tree/b", "tree/e"])
        self.assertEqual(path["questions"]["tree/b"]["branches"], ["tree/a", "tree/d"])
        self.assertEqual(path["questions"]["tree/c"]["depth"], 3)

    def test_unknown_or_circular(self):
        for extra in [
            {"aps/purpose": "aps/purpose"},
            {"aps/purpose": "aps/populations", "aps/populations": "aps/purpose"},
            {"aps/purpose": "the-web/proposal"},
            {"aps/missing": "aps/purpose"},
            {"aps/purpose": "aps/missing"},
        ]:
            with self.assertRaises(records.Invalid):
                reading.paths(self.topics, extra)
