import unittest

from tests.reading_examples import before_expansion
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
        self.assertEqual(list(path["questions"]), ["tree/" + key for key in "bacde"])

    def test_appended_definition_comes_first(self):
        data = before_expansion()
        topic = data["topics"]["aps"]
        q = dict(id="aps/definition", text="What is antiphospholipid syndrome?")
        topic["questions"].append(q)
        first = reading.paths(data["topics"])["aps"]
        self.assertEqual(first["roots"], ["aps/definition", "aps/purpose"])
        self.assertEqual(next(iter(first["questions"])), q["id"])
        self.assertIsNone(first["questions"][q["id"]]["builds_on"])
        self.assertEqual(topic["questions"][-1], q)
        q["builds_on"] = "aps/purpose"
        with self.assertRaises(records.Invalid):
            records.validate(data)
        with self.assertRaises(records.Invalid):
            reading.paths(data["topics"])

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

    def test_each_live_introduction_respects_current_evidence(self):
        status = knowledge.index(self.data)
        for key, path in reading.outlines(self.data, status).items():
            intro = path["introduction"]
            definition = status.get(key + "/definition")
            if definition:
                self.assertEqual(path["roots"][0], key + "/definition")
                if definition["lead"]:
                    self.assertEqual(intro["kind"], "answer")
                    self.assertEqual(intro["text"], definition["answer"])
                elif definition["findings"]:
                    self.assertEqual(intro["kind"], "scope")
            if "finding" in intro:
                q = self.data["findings"][intro["finding"]]["question"]
                self.assertEqual(status[q]["lead"], intro["finding"])
                self.assertTrue(q.startswith(key + "/"))

    def test_editorial_introduction_after_challenge(self):
        data = before_expansion()
        index = knowledge.index(data)
        # Exercise both fallbacks even after dedicated definitions arrive.
        for key in ("rett-syndrome/definition", "warp-drive/definition"):
            index[key] = dict(lead=None, answer=None, findings=[])
        paths = reading.outlines(data, index)
        info = paths["aps"]["introduction"]
        self.assertEqual(info["kind"], "guide")
        self.assertIn("nhlbi.nih.gov", info["source"]["url"])
        self.assertIn("autoimmune", info["text"])
        self.assertEqual(paths["rett-syndrome"]["introduction"]["kind"], "lead")
        self.assertEqual(paths["warp-drive"]["introduction"]["kind"], "scope")
        index["aps/purpose"].update(lead=None, status="contested", answer=None)
        intro = reading.outlines(data, index)["aps"]["introduction"]
        self.assertEqual(intro, {"kind": "scope", "text": self.topics["aps"]["summary"]})

    def test_definition_answer_and_challenge(self):
        data = before_expansion()
        index = knowledge.index(data)
        index["aps/definition"] = dict(lead="new", answer="New definition", findings=["new"])
        info = reading.outlines(data, index)["aps"]["introduction"]
        self.assertEqual(info, dict(kind="answer", text="New definition", finding="new"))
        index["aps/definition"].update(lead=None, answer=None)
        self.assertEqual(reading.outlines(data, index)["aps"]["introduction"]["kind"], "scope")

    def test_related_problems(self):
        paths = reading.outlines(self.data, knowledge.index(self.data))
        for key, path in paths.items():
            neighbors = set()
            for link in path["related"]:
                target = link["topic"]
                self.assertNotIn(target, neighbors | {key})
                neighbors.add(target)
                self.assertIn(link["question"], paths[target]["questions"])
                if not link.get("direct"):
                    self.assertIn(link["suggestion"], {"first", "reciprocal", "editorial"})
                self.assertIn(key, [e["topic"] for e in paths[target]["related"]])
        self.assertIn("clinical-trials", [e["topic"] for e in paths["aps"]["related"]])

    def test_named_connection_to_an_open_problem_and_back(self):
        data = before_expansion()
        fid = "aps-criteria-purpose"
        target = "graph-theory/open-walk"
        edge = dict(
            topic="graph-theory",
            question=target,
            reason="An example link to a specific problem in another field.",
        )
        data["guides"][fid]["connections"] = [edge]
        status = knowledge.index(data)
        paths = reading.outlines(records.validate(data), status)
        forward = paths["aps"]["questions"]["aps/purpose"]["related"]
        self.assertIn(dict(edge, direct=True, finding=fid), forward)
        reverse = paths["graph-theory"]["questions"][target]["related"]
        self.assertEqual(reverse[0]["question"], "aps/purpose")
        self.assertTrue(reverse[0]["incoming"])
        self.assertEqual(reverse[0]["finding"], fid)
        self.assertIsNone(status[target]["lead"])
        status["aps/purpose"]["lead"] = None
        updated = reading.outlines(data, status)
        self.assertNotIn("related", updated["graph-theory"]["questions"][target])

    def test_topic_suggestions_route_only_existing_links_to_matching_problems(self):
        data = before_expansion()
        status = knowledge.index(data)
        for source, topic, target in [
            ("light-fronts", "gravitational-waves", "gravitational-waves/arrival"),
            ("poincare-light", "spectroscopy", "spectroscopy/sodium"),
        ]:
            # Isolate the original topic connection from later guides.
            for key, row in status.items():
                if key.startswith((source + "/", topic + "/")):
                    row["lead"] = None
            link = next(e for e in data["topics"][source]["links"] if e["topic"] == topic)
            data["topics"][topic]["links"] = []
            edges = reading.outlines(data, status)[source]["related"]
            selected = next(e for e in edges if e["topic"] == topic)
            self.assertEqual(selected["reason"], link["reason"])
            self.assertEqual(selected["suggestion"], "editorial")
            self.assertEqual(selected["question"], target)
            self.assertNotIn("direct", selected)
            data["topics"][source]["links"].remove(link)
            edges = reading.outlines(data, status)[source]["related"]
            self.assertNotIn(topic, [e["topic"] for e in edges])

    def test_suggestion_cannot_create_or_overrule_a_guide_link(self):
        data = before_expansion()
        fid = "trial-registration-timing"
        status = knowledge.index(data)
        status["clinical-trials/timing"]["lead"] = fid

        def destinations():
            path = reading.outlines(data, status)["clinical-trials"]
            links = path["questions"]["clinical-trials/timing"]["related"]
            return [e for e in links if e["topic"] == "aps" and e["finding"] == fid]

        guide = data["guides"][fid]
        reason = "Compare the study population with the planned group."
        guide["connections"] = [dict(topic="aps", reason=reason)]
        (link,) = destinations()
        self.assertEqual(link["suggestion"], "editorial")
        self.assertEqual(link["question"], "aps/populations")
        guide["connections"][0]["question"] = "aps/comparison"
        self.assertEqual(destinations()[0]["question"], "aps/comparison")
        guide["connections"] = [dict(topic="graph-theory", reason=reason)]
        self.assertEqual(destinations(), [])

    def test_question_connections_follow_the_current_guide(self):
        status = knowledge.index(self.data)
        paths = reading.outlines(self.data, status)
        for path in paths.values():
            for qid, node in path["questions"].items():
                guide = self.data["guides"].get(status[qid]["lead"])
                forward = [e for e in node.get("related", []) if not e.get("incoming")]
                if not guide:
                    self.assertFalse(forward)
                    continue
                for link, edge in zip(guide["connections"], forward, strict=True):
                    self.assertEqual(edge["reason"], link["reason"])
                    self.assertEqual(edge["finding"], guide["id"])
                    self.assertIn(edge["question"], paths[link["topic"]]["questions"])
        chain = paths["timbuktu"]["questions"]
        self.assertNotEqual(
            chain["timbuktu/astronomy"]["related"], chain["timbuktu/commerce"]["related"]
        )
        status["timbuktu/commerce"].update(lead=None, status="contested", answer=None)
        paths = reading.outlines(self.data, status)
        remaining = paths["timbuktu"]["questions"]["timbuktu/commerce"].get("related", [])
        self.assertTrue(all(e.get("incoming") for e in remaining))
        self.assertFalse(
            any(
                edge.get("finding") == "timbuktu-commercial-verse"
                for path in paths.values()
                for edge in path["related"]
            )
        )
