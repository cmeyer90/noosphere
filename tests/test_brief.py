import json
import unittest

from review.queue import ticket
from tools import records
from tools.brief import brief


class Brief(unittest.TestCase):
    def setUp(self):
        self.data = records.load()
        self.row = dict(
            number=40,
            user={"login": "cmeyer90"},
            state="open",
            labels=[{"name": "atlas-ready"}],
            comments=0,
            locked=False,
            assignees=[],
            body="### Question ID\r\n\r\n`graph-theory/open-walk`\r\n\r\n### Time budget\r\n\r\n25 minutes",
        )

    def test_task_and_sources(self):
        source = self.data["findings"]["ten-rows"]["sources"][0]
        result = brief(
            self.data,
            [self.row],
            "Königsberg",
            minutes=25,
            registrations=[dict(task=40, source=source)],
        )
        self.assertEqual(result["next"], "inspect_task")
        self.assertEqual(result["reading"]["starting_sources"][0], source)
        self.assertIn("voting", result["reading"]["related_topics"])

    def test_offline_reading_order(self):
        result = brief(self.data, None, "infinity")
        route = [q["id"] for q in result["questions"]]
        self.assertLess(route.index("infinity/fractions"), route.index("infinity/sizes"))
        child = brief(self.data, None, "aps/populations")["questions"][0]
        self.assertEqual(child["builds_on"], "aps/purpose")
        self.assertEqual(child["depth"], 2)

    def test_pull_references_are_only_hints(self):
        other = self.row | dict(user={"login": "other"}, number=41, body="secret")
        pr = other | dict(number=77, pull_request={}, body="Closes #40\nRefs #40\nsecret")
        result = brief(self.data, [self.row, other, pr, pr | dict(number=78, state="closed")])
        self.assertEqual(result["next"], "review_flags")
        self.assertEqual([t["pull_requests"] for t in result["tasks"]], [[77]])
        self.assertNotIn("secret", json.dumps(result))

        hint = brief(self.data, [other | dict(body=self.row["body"])])
        self.assertEqual(
            (hint["next"], hint["issues"], hint["tasks"]), ("inspect_issues", [41], [])
        )

    def test_no_claim(self):
        for edit in [
            dict(locked=True),
            dict(assignees=[{}]),
            dict(labels=self.row["labels"] + [{"name": "HOLD"}]),
            dict(body=self.row["body"].replace("25", "60")),
        ]:
            result = brief(self.data, [self.row | edit], issue=40, minutes=30)
            self.assertTrue(result["tasks"][0]["flags"])
        self.assertEqual(brief(self.data, [], issue=9)["next"], "check_issue")
        self.assertEqual(brief(self.data, None)["next"], "offline")
        self.assertEqual(brief(self.data, [], "unicode")["next"], "propose_task")
        self.assertEqual(brief(self.data, [], "missing-fixture-245")["next"], "propose_area")

    def test_screened_expansion(self):
        task = dict(
            id="graph-theory/testing",
            field="mathematics",
            kind="expansion",
            question="What makes a graph connected?",
        )
        packet = {"submission": dict(task=task, specialist_review_required=False)}
        new = self.row | ticket(35, packet, "1" * 40, 10)
        new.update(
            user=dict(login="github-actions[bot]", id=41898282, type="Bot"),
            labels=[{"name": x} for x in new["labels"]],
        )
        result = brief(self.data, [new], issue=40)
        self.assertEqual(result["tasks"][0]["type"], "expansion")
        self.assertEqual(result["tasks"][0]["proposal"], 35)
        self.assertEqual(result["questions"], [])

    def test_screened_parent(self):
        task = dict(
            id="graph-theory/ends",
            field="mathematics",
            kind="expansion",
            question="Which endpoints can a walk have?",
            builds_on="graph-theory/open-walk",
        )
        packet = {"submission": dict(task=task, specialist_review_required=False)}
        row = self.row | ticket(35, packet, "1" * 40, 10)
        row.update(
            user=dict(login="github-actions[bot]", id=41898282, type="Bot"),
            labels=[{"name": x} for x in row["labels"]],
        )
        result = brief(self.data, [row], issue=40)
        self.assertEqual(result["tasks"][0]["builds_on"], task["builds_on"])
        row["body"] = row["body"].replace(task["builds_on"], "aps/purpose")
        self.assertFalse(brief(self.data, [row], issue=40)["tasks"])
