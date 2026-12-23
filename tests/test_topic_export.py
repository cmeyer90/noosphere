import json
import unittest
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory

from tests.reading_examples import before_expansion
from tools import knowledge, reading


class TopicExport(unittest.TestCase):
    def setUp(self):
        self.data = before_expansion()
        self.data.update(github={"commits": [{"sha": "1" * 40}], "provenance": {}})
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.site = Path(tmp.name)

    def build(self):
        data = self.data
        index = knowledge.index(data)
        data.update(knowledge=index, paths=reading.outlines(data, index))
        answers = knowledge.export(data)
        knowledge.write_topics(self.site, data, answers)
        return answers

    def read(self, name):
        return json.loads((self.site / (name + ".json")).read_text(encoding="utf-8"))

    def test_questions_and_evidence_match_the_bulk_download(self):
        answers = self.build()
        catalog = self.read("topics")
        self.assertEqual(catalog["revision"], answers["revision"])
        rows = {q["id"]: q for q in answers["questions"]}
        for entry in catalog["topics"]:
            key = entry["id"]
            packet = self.read("topics/" + key)
            self.assertEqual(packet["topic"], entry)
            self.assertTrue(entry["url"].endswith("/topics/" + key + ".json"))
            self.assertEqual(packet["revision"], catalog["revision"])
            self.assertEqual(packet["field"], self.data["fields"][entry["field"]])
            path = answers["paths"][key]
            self.assertEqual([q["id"] for q in packet["questions"]], list(path["questions"]))
            for q in packet["questions"]:
                row = rows.pop(q["id"])
                self.assertEqual({k: q[k] for k in row}, row)
                for edge in q["related"] + packet["related"]:
                    self.assertTrue(edge["url"].endswith("/topics/" + edge["topic"] + ".json"))
                    self.assertIn(edge["question"], answers["paths"][edge["topic"]]["questions"])
        self.assertFalse(rows)
        self.assertEqual(self.read("topics/aps")["definition"]["status"], "unmapped")

    def test_directory_includes_every_topic_and_escapes_text(self):
        topic = self.data["topics"]["aps"]
        topic["title"] = 'A <script> & "quotation"'
        self.build()
        page = (self.site / "topics/index.html").read_text(encoding="utf-8")
        self.assertIn("A &lt;script&gt; &amp; &quot;quotation&quot;", page)
        self.assertNotIn("<script", page)
        for row in self.read("topics")["topics"]:
            self.assertEqual(page.count('href="' + row["id"] + '.json"'), 1)
            self.assertIn('id="field-' + row["field"] + '"', page)

    def test_static_reader_preserves_order_and_evidence(self):
        self.data["github"]["provenance"]["aps-criteria-purpose"] = {
            "sha": "2" * 40,
            "reviews": [{"pr": 73, "approved_by_ai": True, "automation": "run"}],
            "guide": {"sha": "3" * 40, "reviews": [{"pr": 74, "reviewers": ["another"]}]},
        }
        self.build()
        for entry in self.read("topics")["topics"]:
            key = entry["id"]
            data = self.read("topics/" + key)
            page = (self.site / "topics" / key / "index.html").read_text(encoding="utf-8")
            self.assertIn(escape(data["introduction"]["text"]), page)
            self.assertIn(escape(data["field"]["standard"]), page)
            self.assertNotIn("<script", page)
            pos = 0
            for q in data["questions"]:
                target = 'id="' + q["id"] + '"'
                self.assertEqual(page.count(target), 1)
                self.assertGreater(page.index(target), pos)
                pos = page.index(target)
                self.assertIn(escape(q["question"]), page)
                for f in q["findings"]:
                    for label in ("method", "claim", "limits"):
                        self.assertIn(escape(f[label]), page)
                    for ref in f["sources"] + (f["guide"] or {}).get("sources", []):
                        self.assertIn(escape(ref["locator"]), page)
                        self.assertIn('href="' + escape(ref["url"]) + '"', page)
            if key == "aps":
                self.assertIn("AI approval · #73", page)
                self.assertIn("Human approval · #74", page)

    def test_keep_disputes_and_missing_answers_separate_from_introductions(self):
        f = self.data["findings"]["aps-criteria-purpose"]
        self.data["findings"]["response"] = dict(
            f, id="response", kind="disagreement", responds_to=f["id"]
        )
        self.data["topics"]["aps"]["questions"].append(
            {"id": "aps/definition", "text": "What does APS mean?"}
        )
        self.build()
        packet = self.read("topics/aps")
        first, second = packet["questions"][:2]
        self.assertEqual(first["id"], "aps/definition")
        self.assertEqual(packet["definition"]["status"], "open")
        self.assertIsNone(first["answer"])
        self.assertEqual(second["status"], "contested")
        self.assertIsNone(second["answer"])
        self.assertEqual(len(second["findings"]), 2)
        self.assertEqual(packet["topic"]["answered"], 0)
        page = (self.site / "topics/aps/index.html").read_text(encoding="utf-8")
        self.assertIn("Contested", page)
        self.assertNotIn(escape(self.data["guides"][f["id"]]["answer"]), page)
        self.assertIn('id="finding-response"', page)
        self.assertIn('id="finding-aps-criteria-purpose"', page)
