"""A subproblem must keep its approved parent through screening and publication."""

import json
import unittest
from copy import deepcopy
from unittest.mock import patch

from review import judge, policy, proposals, queue
from tests.reading_examples import before_expansion
from tests.test_agent_proposals import body
from tools import github, reading, records


class Branches(unittest.TestCase):
    def setUp(self):
        self.data = before_expansion()
        self.q = dict(
            id="graph-theory/ends",
            text="Which pairs of endpoints are possible for an open walk?",
            builds_on="graph-theory/open-walk",
        )
        self.form = {
            "Working name and aliases": "Graph theory",
            "Field ID": "mathematics",
            "Question ID": self.q["id"],
            "Builds on": self.q["builds_on"],
            "Scope and connections": "Extend graph-theory by classifying the possible endpoints.",
            "Sources and review": "https://example.org/one and https://example.org/two",
            "First question and task": self.q["text"]
            + "\nCount the edges at each vertex and compare.",
        }

    def prepare(self, **edits):
        return proposals.prepare(
            dict(
                state="open", labels=[], title="Study possible ends", body=body(self.form | edits)
            ),
            self.data,
        )

    def test_earlier_in_same_topic(self):
        data = deepcopy(self.data)
        data["topics"]["graph-theory"]["questions"].append(self.q)
        records.validate(data)
        nodes = reading.paths(data["topics"])["graph-theory"]["questions"]
        self.assertEqual(nodes[self.q["id"]]["depth"], 3)
        for parent in ("aps/purpose", "graph-theory/unknown", self.q["id"], None, []):
            self.q["builds_on"] = parent
            with self.assertRaises(records.Invalid):
                records.validate(data)

    def test_proposal(self):
        packet = self.prepare()
        task = packet["submission"]["task"]
        self.assertEqual(task["builds_on"], self.q["builds_on"])
        self.assertIn("finish", task["parent_question"])
        packet["leads"] = ["one", "two"]
        decisions = iter(["SAFE", "VAGUE", "QUESTION", "SAFE", "RELEVANT", "RELEVANT"])
        self.assertFalse(judge.review(packet, [], lambda *a: next(decisions))[0])
        for parent in ("aps/purpose", "graph-theory/missing", "graph-theory/ends", "prose"):
            with self.assertRaises(policy.Hold):
                self.prepare(**{"Builds on": parent})
        for blank in ("", "_No response_"):
            card = self.prepare(**{"Builds on": blank})["submission"]["task"]
            self.assertNotIn("builds_on", card)

    def test_definition_needs_a_starting_point(self):
        question = {
            "Question ID": "graph-theory/definition",
            "First question and task": "What is graph theory?\nCompare the definitions of a graph and identify their common elements.",
        }
        with self.assertRaises(policy.Hold):
            self.prepare(**question)
        packet = self.prepare(**question, **{"Builds on": ""})
        task = packet["submission"]["task"]
        self.assertEqual(task["definition_of"], self.data["topics"]["graph-theory"]["title"])
        self.assertNotIn("builds_on", task)
        packet["leads"] = ["one", "two"]
        prompts = []

        def choose(ins, choices, data):
            prompts.append(ins)
            return next(iter(choices))

        judge.review(packet, [], choose)
        self.assertTrue(any("introduce the named topic" in prompt for prompt in prompts))

    def test_pr_matches_ticket(self):
        def submit(q):
            topic = self.data["topics"]["graph-theory"]
            row = topic | {"questions": topic["questions"] + [q]}
            return policy.package(
                self.data,
                {"data/topics/graph-theory.json": json.dumps(row).encode()},
                dict(title="Map possible ends", description="Closes #23", owner_branch=False),
                online=True,
            )

        for parent in ["", self.q["builds_on"]]:
            packet = self.prepare(**{"Builds on": parent})
            issue = queue.ticket(13, packet, "f" * 40, 713)
            issue.update(
                state="open",
                user=dict(id=41898282, login="github-actions[bot]", type="Bot"),
                labels=[{"name": value} for value in issue["labels"]],
            )
            self.assertEqual(github.screened(issue), 13)
            with patch.object(github, "request", return_value=issue):
                intro = {k: v for k, v in self.q.items() if k != "builds_on"}
                self.assertTrue(submit(self.q if parent else intro)["submission"]["screened_topic"])
                for other in [
                    intro if parent else self.q,
                    self.q | {"builds_on": "graph-theory/bridges"},
                ]:
                    with self.assertRaises(policy.Hold):
                        submit(other)
