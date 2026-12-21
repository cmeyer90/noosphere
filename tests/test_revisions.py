"""A correction needs a distinct reproduction that addresses the complete history."""

import json
import unittest
from copy import deepcopy

from review import judge, policy
from tests.test_atlas import corpus, guide_sample, sample
from tools import knowledge, records


class Revisions(unittest.TestCase):
    def setUp(self):
        self.data = corpus()
        self.qid = sample()["question"]
        self.add("original", "calculation")
        self.add("revision", "correction", responds_to="original")

    def add(self, key, kind, **extra):
        f = {
            **sample(),
            "id": key,
            "kind": kind,
            "claim": f"Counting 5,050 dots with method {key} gives this total.",
            **extra,
        }
        self.data["findings"][key] = f
        self.data["guides"][key] = {**guide_sample(), "id": key, "answer": f["claim"]}
        return f

    def status(self):
        return knowledge.index(records.validate(self.data))[self.qid]

    def test_a_complete_resolution_can_be_reopened(self):
        original = deepcopy(self.data["findings"]["original"])
        self.assertIsNone(self.status()["answer"])
        self.add("repeat", "verification", responds_to="revision")
        self.assertEqual(self.status()["status"], "contested")
        self.add(
            "resolve",
            "verification",
            responds_to="revision",
            resolves=["original", "revision", "repeat"],
        )
        self.assertEqual(self.status()["lead"], "revision")
        self.assertEqual(self.status()["answer"], self.data["guides"]["revision"]["answer"])
        for kind in ("disagreement", "negative", "inconclusive", "verification"):
            self.add("new", kind, responds_to="original")
            self.assertIsNone(self.status()["lead"])
            self.assertIsNone(self.status()["answer"])
        self.assertEqual(self.data["findings"]["original"], original)

    def test_failed_replication_withholds_the_original_alone(self):
        for kind in ("negative", "inconclusive"):
            self.add("revision", kind, responds_to="original")
            self.assertEqual(self.status()["status"], "contested")
            self.assertIsNone(self.status()["answer"])

    def test_no_cycles_partial_resolution_or_wrong_target(self):
        for ids in [
            ["original", "original"],
            ["original", "ten-rows"],
            ["resolve", "revision"],
            ["original", "missing"],
        ]:
            self.add("resolve", "verification", responds_to="revision", resolves=ids)
            with self.assertRaises(records.Invalid):
                self.status()
        v = self.add(
            "resolve", "verification", responds_to="original", resolves=["original", "revision"]
        )
        with self.assertRaises(records.Invalid):
            self.status()
        v["responds_to"] = "revision"
        self.add("later", "negative", responds_to="resolve")
        v["resolves"].append("later")
        with self.assertRaisesRegex(records.Invalid, "cycle"):
            self.status()

    def test_resolution_pr_must_include_every_prior_result(self):
        self.add("dissent", "disagreement", responds_to="original")
        before = deepcopy(self.data)
        vote = self.add(
            "vote", "verification", responds_to="revision", resolves=["original", "revision"]
        )
        vote["claim"] = "Pairing opposite rows produces 50 groups of 101 dots for a total of 5,050."

        def packet():
            files = {
                f"data/{group}/vote.json": json.dumps(self.data[group]["vote"]).encode()
                for group in ("findings", "guides")
            }
            meta = {
                "title": "Recheck the corrected sum",
                "description": "Refs #1",
                "owner_branch": False,
            }
            return policy.package(before, files, meta)

        with self.assertRaisesRegex(records.Invalid, "every prior"):
            packet()
        vote["resolves"].append("dissent")
        evidence = [{"reference": 1, "passages": ["Relevant definition"]}]
        support = next(
            row[3] for row in judge.questions(packet(), evidence) if row[2] is judge.EVIDENCE
        )
        context = support["prior_claims_for_comparison_only"]
        self.assertEqual(context[0]["id"], "revision")
        self.assertEqual({row["id"] for row in context}, set(vote["resolves"]))
