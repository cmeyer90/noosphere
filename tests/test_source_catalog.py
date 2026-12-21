"""Registration can consult a fixed catalog without opening a submitted URL."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from review import evidence, judge, policy

TRIAL = "https://clinicaltrials.gov/study/NCT12345678"


def packet(url=TRIAL, title="Trial design"):
    ref = {"title": title, "url": url, "locator": "Primary outcomes", "author": "Study group"}
    return {
        "submission": {
            "type": "source",
            "registration": {"task": 7, "source": ref},
            "question": "What outcome was specified?",
        },
        "references": [],
        "metadata": {"title": "Register a source", "body": "Refs #7"},
        "lane": "owner",
    }


def trial(identifier="NCT12345678"):
    return {
        "protocolSection": {
            "identificationModule": {"nctId": identifier, "briefTitle": "Trial design"},
            "outcomesModule": {"primaryOutcomes": [{"measure": "Study measure"}]},
        }
    }


class CatalogCheck(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    @patch.object(evidence, "fetch")
    @patch("review.leads._read")
    def test_catalog_metadata_only_then_every_ai_decision(self, read, fetch):
        for url, payload, host in [
            (TRIAL, trial(), "https://clinicaltrials.gov/api/v2/studies/"),
            (
                "https://pmc.ncbi.nlm.nih.gov/articles/PMC42/",
                {"resultList": {"result": [{"pmcid": "PMC42", "title": "Trial design."}]}},
                "https://www.ebi.ac.uk/europepmc/",
            ),
            (
                "https://doi.org/10.1000/study",
                {"message": {"DOI": "10.1000/study", "title": ["Trial design"]}},
                "https://api.crossref.org/works/",
            ),
        ]:
            read.return_value = b"200 application/json", json.dumps(payload).encode()
            evidence.download(packet(url), self.folder)
            proposal = json.loads((self.folder / "proposal.json").read_bytes())
            self.assertTrue(read.call_args.args[0].startswith(host))
            checks = list(judge.questions(proposal, []))
            self.assertEqual(len(checks), 4)
            self.assertEqual(proposal["lane"], "owner")
            for index, (_, _, labels, _) in enumerate(checks):
                for label in list(labels)[1:]:
                    answers = [next(iter(row[2])) for row in checks]
                    answers[index] = label
                    passed, _ = judge.review(proposal, [], Mock(side_effect=answers))
                    self.assertFalse(passed)
            for key in (None, "NCT00000000"):
                with self.assertRaises(policy.Hold):
                    list(judge.questions(proposal | {"catalog_id": key}, []))
        fetch.assert_not_called()

    @patch("review.leads._read")
    def test_unknown_addresses_never_enter_the_catalog_path(self, read):
        for url in [TRIAL + "?extra=1", TRIAL.replace(".gov", ".gov.example.org"), TRIAL + "/x"]:
            value = packet(url)
            evidence.download(value, self.folder)
            self.assertNotIn("catalog_id", value)
            self.assertEqual(len(list(judge.questions(value, []))), 3)
        read.assert_not_called()

    @patch("review.leads._read")
    def test_missing_inconsistent_and_changed_catalog_held(self, read):
        for title, content, status in [
            ("Different study", trial(), b"200 application/json"),
            ("Trial design", trial("NCT00000000"), b"200 application/json"),
            ("Trial design", trial(), b"302 text/html"),
        ]:
            read.return_value = status, json.dumps(content).encode()
            with self.assertRaises(policy.Hold):
                evidence.download(packet(title=title), self.folder)
        self.assertFalse((self.folder / "proposal.json").exists())
