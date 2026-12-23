import json
import unittest
from argparse import Namespace
from contextlib import redirect_stdout
from io import BytesIO, StringIO
from unittest.mock import patch
from zipfile import ZipFile

from atlas import work
from review.queue import ticket
from tests.reading_examples import before_expansion
from tools.brief import brief, from_revision


class Brief(unittest.TestCase):
    def setUp(self):
        self.data = before_expansion()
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
        self.assertEqual(child["read_first"][-1]["id"], "aps/purpose")

    def test_topic_id_is_exact_across_published_and_proposed_questions(self):
        # The letters in ren also occur within the word "different".
        other = self.data["topics"]["graph-theory"]
        other["summary"] = "How do different graphs work?"

        def expansion(number, topic, field):
            task = dict(
                id=topic + "/examples",
                field=field,
                kind="expansion",
                question="Which different examples are available?",
            )
            packet = {"submission": dict(task=task, specialist_review_required=False)}
            row = self.row | ticket(number + 2, packet, "1" * 40, 10)
            return row | dict(
                number=number,
                user=dict(login="github-actions[bot]", id=41898282, type="Bot"),
                labels=[{"name": x} for x in row["labels"]],
            )

        rows = [
            self.row,
            expansion(41, "graph-theory", "mathematics"),
            expansion(42, "ren", "philosophy"),
        ]
        for name in ("ren", " REN "):
            result = brief(self.data, rows, name)
            self.assertEqual(list(result["topics"]), ["ren"])
            self.assertEqual([t["issue"] for t in result["tasks"]], [42])
            with redirect_stdout(StringIO()) as printed:
                work(self.data, name, True)
            self.assertIn("ren/readings", printed.getvalue())
            self.assertNotIn("graph-theory/", printed.getvalue())
        broader = brief(self.data, rows, "different")
        self.assertEqual({t["issue"] for t in broader["tasks"]}, {40, 41, 42})
        self.assertIn("ren", brief(self.data, None, "仁")["topics"])

    def test_missing_definition_keeps_the_topic_and_excludes_similar_ids(self):
        topic = self.data["topics"]["aps"]
        topic["questions"].append(dict(id="aps/definitions", text="How do the definitions differ?"))
        for phrase in ("aps/definition", " APS/DEFINITION "):
            result = brief(self.data, None, phrase)
            self.assertEqual(result["next"], "offline")
            self.assertEqual(result["questions"], [])
            intro = result["topics"]["aps"]
            self.assertEqual(intro["definition"], dict(id="aps/definition", status="unmapped"))
            self.assertEqual(intro["field"], "medicine")
            self.assertEqual(intro["introduction"]["finding"], "aps-criteria-purpose")
            self.assertIn("aps/purpose", intro["roots"])
            with redirect_stdout(StringIO()) as printed:
                work(self.data, phrase, True)
            self.assertIn(intro["introduction"]["text"], printed.getvalue())
            self.assertIn("No mapped question with ID aps/definition.", printed.getvalue())
            self.assertNotIn("aps/definitions", printed.getvalue())
        self.assertTrue(brief(self.data, None, "definitions")["questions"])
        result = brief(self.data, None, "ACR/EULAR")
        self.assertIn("aps/purpose", [q["id"] for q in result["questions"]])
        self.assertIn("p-vs-np", brief(self.data, None, "P/NP")["topics"])
        topic["questions"].append(dict(id="aps/definition", text="What does APS mean?"))
        result = brief(self.data, [], "aps/definition")
        self.assertEqual([x["id"] for x in result["questions"]], ["aps/definition"])
        self.assertEqual(result["topics"]["aps"]["definition"]["status"], "open")

    def test_unscreened_definition_is_an_issue_hint_only(self):
        row = self.row | dict(
            user=dict(login="outside"), body="### Question ID\n\naps/definition\n\nUntrusted text"
        )
        rows = [
            row,
            row | dict(number=52, pull_request={}),
            row | dict(number=53, state="closed"),
            row | dict(number=54, body=row["body"].replace("/definition", "/definitions")),
        ]
        result = brief(self.data, rows, "aps/definition")
        self.assertEqual(result["next"], "inspect_issues")
        self.assertEqual(result["issues"], [40])
        self.assertEqual(result["tasks"], [])
        self.assertEqual(result["questions"], [])
        self.assertNotIn("Untrusted text", json.dumps(result))
        self.assertEqual(
            brief(self.data, rows, "aps")["topics"]["aps"]["definition"]["issues"], [40]
        )
        self.assertEqual(brief(self.data, [], "aps/definition")["next"], "propose_area")

    def test_task_order_favors_available_starting_points(self):
        topic = self.data["topics"]["graph-theory"]
        topic["questions"].append(dict(id="graph-theory/definition", text="What is a graph?"))
        parent = self.row | dict(number=50, body=self.row["body"].replace("open-walk", "bridges"))
        intro = self.row | dict(number=60, body=self.row["body"].replace("open-walk", "definition"))

        def order(**edit):
            result = brief(self.data, [self.row, parent, intro | edit], "Königsberg", minutes=30)
            return [t["issue"] for t in result["tasks"]]

        self.assertEqual(order(), [60, 50, 40])
        self.assertEqual(order(locked=True), [50, 40, 60])
        self.assertEqual(order(comments=1), [50, 40, 60])
        task = brief(self.data, [self.row], issue=40)["tasks"][0]
        question = brief(self.data, None, "graph-theory/open-walk")["questions"][0]
        self.assertEqual(question["read_first"], task["read_first"])

    def test_brief_opens_with_definition_and_context(self):
        result = brief(self.data, None, "APS")
        topic = result["topics"]["aps"]
        self.assertIn("autoimmune", topic["introduction"]["text"])
        self.assertIn("nhlbi.nih.gov", topic["introduction"]["source"]["url"])
        self.assertIn("clinical-trials", [edge["topic"] for edge in topic["related"]])
        data = self.data["topics"]["aps"]
        data["questions"].extend(
            [
                dict(id="aps/definition", text="What is antiphospholipid syndrome?"),
                dict(
                    id="aps/test",
                    text="Who counted in the first group?",
                    builds_on="aps/populations",
                ),
            ]
        )
        row = self.row | {"body": self.row["body"].replace("graph-theory/open-walk", "aps/test")}
        result = brief(self.data, [row], issue=row["number"])
        self.assertEqual(result["topics"]["aps"]["roots"][0], "aps/definition")
        self.assertEqual([q["id"] for q in result["questions"]], ["aps/test"])
        trail = result["tasks"][0]["read_first"]
        self.assertEqual(
            [q["id"] for q in trail], ["aps/definition", "aps/purpose", "aps/populations"]
        )
        self.assertEqual([q["status"] for q in trail], ["open", "answered", "open"])
        self.assertIn("aps-criteria-purpose", trail[1]["findings"])

    def test_brief_uses_only_committed_editorial_files(self):
        args = Namespace(subject="APS", issue=None, minutes=None)
        for legacy in (True, False):
            buf = BytesIO()
            text = "A definition from the requested revision."
            with ZipFile(buf, "w") as archive:
                if not legacy:
                    archive.writestr(
                        "tools/introductions.json", json.dumps({"aps": {"text": text}})
                    )
                    archive.writestr("tools/branches.json", "{}")
            with patch("tools.changes.git", return_value=buf.getvalue()) as git:
                result = from_revision("c" * 40, self.data, None, args)
                self.assertIn("c" * 40, git.call_args.args)
            topic = result["topics"]["aps"]
            self.assertIn("aps/populations", topic["roots"])
            expected = self.data["topics"]["aps"]["summary"] if legacy else text
            self.assertEqual(topic["introduction"], dict(kind="scope", text=expected))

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
        self.assertEqual(brief(self.data, [new], "graph-theory/test")["tasks"], [])
        result = brief(self.data, [new], "graph-theory/testing")
        self.assertEqual(result["tasks"][0]["issue"], 40)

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
        by_name = brief(self.data, [row], "Königsberg")
        self.assertEqual(by_name["tasks"], result["tasks"])
        invalid = row | dict(body=row["body"].replace(task["id"], "graph-theory/definition"))
        self.assertFalse(brief(self.data, [invalid], issue=40)["tasks"])
        self.assertEqual(
            [q["id"] for q in result["tasks"][0]["read_first"]],
            ["graph-theory/bridges", "graph-theory/open-walk"],
        )
        row["body"] = row["body"].replace(task["builds_on"], "aps/purpose")
        self.assertFalse(brief(self.data, [row], issue=40)["tasks"])
