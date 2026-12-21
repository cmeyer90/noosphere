import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from review import evidence, policy

URL = "https://clinicaltrials.gov/study/NCT12345678"
OUTCOME = {"measure": "Scale", "description": "Score < 5 & change", "timeFrame": "Week 8"}


def response(identifier="NCT12345678", outcomes=None):
    return b"200 application/json", json.dumps(
        {
            "protocolSection": {
                "identificationModule": {"nctId": identifier, "briefTitle": "Example"},
                "outcomesModule": {"primaryOutcomes": [OUTCOME] if outcomes is None else outcomes},
                "contactsLocationsModule": {"contact": "Omit contact information"},
            },
            "resultsSection": {"outcomeMeasuresModule": "Results are outside this scope"},
        }
    ).encode()


class TrialReading(unittest.TestCase):
    @patch.object(evidence, "_read")
    def test_only_an_approved_study_can_use_its_fixed_endpoint(self, read):
        for other in [URL + "?other=1", URL + "/extra", URL[:-1], URL.replace(".gov", ".com")]:
            with self.assertRaises(policy.Hold):
                evidence.fetch(other, {URL})
        with self.assertRaises(policy.Hold):
            evidence.fetch(URL, set())
        read.assert_not_called()
        read.return_value = response()
        raw = evidence.fetch(URL + "#outcomes", {URL})
        endpoint, limit = read.call_args.args
        self.assertTrue(
            endpoint.startswith("https://clinicaltrials.gov/api/v2/studies/NCT12345678?fields=")
        )
        self.assertEqual(limit, 256 * 1024)
        text = evidence.readable(raw, {"url": URL})
        self.assertIn(OUTCOME["description"], text)
        self.assertNotIn("contactsLocations", text)
        self.assertNotIn("resultsSection", text)

    @patch.object(evidence, "_read")
    def test_other_identifiers_redirects_or_incomplete_details_stop_review(self, read):
        for row in [
            (b"302 text/html", b"Redirect"),
            (b"200 text/html", b"Cannot read registry"),
            response("NCT00000000"),
            response(outcomes=[]),
            response(outcomes=[OUTCOME | {"timeFrame": ""}]),
            response(outcomes=[OUTCOME | {"measure": 0}]),
        ]:
            read.return_value = row
            with self.assertRaises(policy.Hold):
                evidence.fetch(URL, {URL})

    @patch.object(evidence, "_read")
    def test_never_clip_the_second_primary_outcome(self, read):
        item = {"url": URL, "locator": "Primary outcomes"}
        packet = {
            "references": [item],
            "submission": {
                "topic": "Studies",
                "question": {"text": "Which outcomes?"},
                "finding": {"claim": "Two outcomes."},
                "reader_guide": {"answer": "Two outcomes."},
            },
        }
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for count in (1600, 7000):
                first = OUTCOME | {"description": "a" * count}
                read.return_value = response(outcomes=[first, OUTCOME | {"measure": "Second"}])
                (folder / "source-1").write_bytes(evidence.fetch(URL, {URL}))
                if count == 1600:
                    rows = evidence.excerpts(packet, folder)
                    self.assertIn("Second", rows[0]["passages"][0])
                else:
                    with self.assertRaises(policy.Hold):
                        evidence.excerpts(packet, folder)
