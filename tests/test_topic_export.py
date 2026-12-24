import json
import unittest
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory

from tests.reading_examples import before_expansion
from tools import knowledge, reading


class Links(HTMLParser):
    def __init__(self, file):
        super().__init__()
        self.targets = []
        self.links = []
        self.feed(file.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.targets.append(attrs["id"])
        if tag == "a":
            self.links.append(attrs["href"])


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

    def test_lookup_by_line_and_question_input_match_the_records(self):
        answers = self.build()
        by_id = {row["id"]: row for row in answers["questions"]}

        def on_separate_lines(name, items):
            lines = (self.site / (name + ".json")).read_text(encoding="utf-8").split("\n")
            self.assertEqual(
                [json.loads(line.removesuffix(",")) for line in lines if line.startswith('{"id":')],
                items,
            )

        rows = self.read("topics")["topics"]
        on_separate_lines("topics", rows)
        for row in rows:
            key = row["id"]
            address = "topics/" + key
            questions = self.read(address)["questions"]
            on_separate_lines(address, questions)
            original = self.data["topics"][key]["questions"]
            for q in original:
                entry = by_id[q["id"]]
                self.assertEqual(entry["html"], row["html"] + "#" + q["id"])
                self.assertEqual(entry["check"], q.get("check"))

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
                self.assertIn("<code>" + q["id"] + "</code>", page)
                for f in q["findings"]:
                    self.assertIn("<code>" + f["id"] + "</code>", page)
                    for label in ("method", "claim", "limits"):
                        self.assertIn(escape(f[label]), page)
                    for ref in f["sources"] + (f["guide"] or {}).get("sources", []):
                        self.assertIn(escape(ref["locator"]), page)
                        self.assertIn('href="' + escape(ref["url"]) + '"', page)
            if key == "aps":
                self.assertIn("AI approval · #73", page)
                self.assertIn("Human approval · #74", page)

    def test_all_html_links_land_on_their_destination_under_a_project_prefix(self):
        self.build()
        root = self.site / "topics"
        files = {p.parent: Links(p) for p in root.rglob("index.html")}
        for folder, page in files.items():
            self.assertEqual(len(set(page.targets)), len(page.targets))
            for url in page.links:
                if url.startswith("https://"):
                    continue
                self.assertFalse(url.startswith("/"))
                path, _, anchor = url.partition("#")
                dest = (folder / path).resolve()
                if dest == self.site.resolve() or dest.suffix == ".json":
                    self.assertTrue(dest.exists())
                    continue
                dest = self.site / dest.relative_to(self.site.resolve())
                self.assertIn(dest, files)
                if anchor:
                    self.assertIn(anchor, files[dest].targets)
        for row in self.read("topics")["topics"]:
            key = row["id"]
            self.assertTrue(row["html"].endswith("/noosphere/topics/" + key + "/"))
            data = self.read("topics/" + key)
            page = files[root / key]
            for node in [data] + data["questions"]:
                for edge in node["related"]:
                    self.assertIn(f"../{edge['topic']}/#{edge['question']}", page.links)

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
        self.assertNotIn("Current answer ·", page)
        self.assertIn('Responds to <a href="#finding-aps-criteria-purpose">', page)
        self.assertIn('id="finding-response"', page)
        self.assertIn('id="finding-aps-criteria-purpose"', page)
        self.assertFalse(second["reading_leads"])
        self.assertFalse(packet["questions"][-1]["reading_leads"])

    def test_open_questions_offer_a_live_search_and_labeled_reading_leads(self):
        self.build()
        packet = self.read("topics/aps")
        root, child = packet["questions"][:2]
        self.assertFalse(root["reading_leads"])
        self.assertIsNone(child["answer"])
        lead = child["reading_leads"][0]
        self.assertEqual(lead["from"], root["id"])
        self.assertEqual(lead["finding"], root["lead"])
        self.assertEqual(lead["source"], root["findings"][0]["sources"][0])
        page = (self.site / "topics/aps/index.html").read_text(encoding="utf-8")
        self.assertIn("Where to look", page)
        self.assertIn('From <a href="#aps/purpose">', page)
        for kind, path in (("issue", "issues"), ("pr", "pulls")):
            self.assertIn(f"/{path}?q=is%3A{kind}+is%3Aopen+%22aps%2Fpopulations%22", page)

    def test_lead_and_resolution_are_separate_from_original_work(self):
        records = self.data["findings"]
        original = records["ten-rows"]
        records["updated"] = dict(
            original, id="updated", kind="correction", responds_to=original["id"]
        )
        records["recheck"] = dict(
            original,
            id="recheck",
            kind="verification",
            responds_to="updated",
            resolves=[original["id"], "updated"],
        )
        self.build()
        page = (self.site / "topics/triangular-numbers/index.html").read_text(encoding="utf-8")
        self.assertIn("Current answer · correction", page)
        self.assertIn("Finding · calculation", page)
        self.assertIn("Finding · verification", page)
        self.assertIn('Responds to <a href="#finding-updated">', page)
        self.assertIn('href="#finding-ten-rows">ten-rows</a>, <a href="#finding-updated"', page)
        self.assertNotIn("A proof you can draw", page)

    def test_each_current_section_cites_the_original_source_locations(self):
        self.build()
        for entry in self.read("topics")["topics"]:
            key = entry["id"]
            page = (self.site / "topics" / key / "index.html").read_text(encoding="utf-8")
            for q in self.read("topics/" + key)["questions"]:
                lead = q["lead"]
                guide = self.data["guides"].get(lead, {})
                for section in guide.get("sections", []):
                    self.assertIn(escape(section["heading"]), page)
                    self.assertIn(escape(section["text"]), page)
                    for number in section["cite"]:
                        self.assertIn(f'href="#source-{lead}-{number}"', page)
                        self.assertIn(f'id="source-{lead}-{number}"', page)
