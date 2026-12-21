"""Only matching catalog records can go to the relevance check."""

import json
import unittest
from unittest.mock import Mock, patch

from review import judge, leads, policy

TRIAL = "https://clinicaltrials.gov/study/NCT12345678"
PAPER = "https://pmc.ncbi.nlm.nih.gov/articles/PMC12345678/"


def example(text):
    return {
        "submission": {
            "type": "proposal",
            "task": {"kind": "expansion", "id": "trial/results", "question": "What was measured?"},
            "specialist_review_required": True,
        },
        "metadata": {"title": "Study design", "body": "### Sources and review\n\n" + text},
        "references": [],
    }


class Leads(unittest.TestCase):
    @patch("review.leads._read")
    def test_fixed_hosts_and_exact_ids(self, read):
        for url in [TRIAL + "/extra", TRIAL + "?next=x", PAPER.replace(".gov", ".gov.example")]:
            self.assertIsNone(leads.lookup(url, {}))
        read.assert_not_called()
        trial = {"identificationModule": {"nctId": "NCT12345678", "briefTitle": "Trial"}}
        paper = {"pmcid": "PMC12345678", "title": "Reported endpoints"}
        read.side_effect = [
            (b"200 application/json", json.dumps(data).encode())
            for data in [{"protocolSection": trial}, {"resultList": {"result": [paper]}}]
        ]
        urls = " ".join([TRIAL, TRIAL.replace("/study/", "/api/v2/studies/"), PAPER])
        self.assertEqual(leads.resolve(example(urls)), ["Trial", paper["title"]])
        self.assertEqual(read.call_count, 2)
        self.assertIn("/api/v2/studies/NCT12345678?", read.call_args_list[0].args[0])
        self.assertIn("query=PMC12345678&", read.call_args_list[1].args[0])
        read.side_effect = None
        read.return_value = b"200 application/json", b'{"message":{"DOI":"10.1000/wrong"}}'
        with self.assertRaises(policy.Hold):
            leads.lookup("https://doi.org/10.1000/example", {})

    def test_per_record_relevance(self):
        packet = example("Source notes")
        for values in [[], "ab", ["one"], ["one", "one"]]:
            with self.assertRaises(policy.Hold):
                judge.review({**packet, "leads": values}, [], Mock())
        for result in ["RELEVANT", "UNRELATED", "UNSURE"]:
            assess = Mock(side_effect=["SAFE", "TESTABLE", "QUESTION", "SAFE", "RELEVANT", result])
            passed, _ = judge.review({**packet, "leads": ["one", "two"]}, [], assess)
            self.assertEqual(passed, result == "RELEVANT")
            self.assertEqual(
                [r.args[2]["record"] for r in assess.call_args_list[-2:]], ["one", "two"]
            )
