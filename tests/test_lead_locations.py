import unittest
from unittest.mock import patch

from review import leads, policy
from tools import records, references


def proposal(question, text="", prior=None, kind="research"):
    heading = {
        "research": "Starting points",
        "challenge": "Evidence",
        "expansion": "Sources and review",
    }[kind]
    return {
        "submission": {"task": dict(id=question, prior=prior, kind=kind)},
        "metadata": {"body": f"### {heading}\n\n{text}"},
    }


class LeadLocations(unittest.TestCase):
    def setUp(self):
        self.data = records.load()
        self.sky = self.data["findings"]["timbuktu-seasons"]
        self.law = self.data["findings"]["timbuktu-commercial-verse"]
        self.url = self.sky["sources"][0]["url"]
        self.assertEqual(self.law["sources"][0]["url"], self.url)
        mock = patch.object(records, "load", return_value=self.data)
        mock.start()
        self.addCleanup(mock.stop)

    def test_resolve_the_object_from_the_selected_question(self):
        for item in (self.sky, self.law):
            qid, fid = item["question"], item["id"]
            for packet in (
                proposal(qid, self.url),
                proposal(qid, fid),
                proposal(qid, prior=fid),
                proposal(qid, prior=fid, kind="challenge"),
            ):
                with self.subTest(packet=packet):
                    (lead,) = leads.resolve(packet)
                    self.assertIn(item["sources"][0]["locator"], lead)

    def test_prior_location_wins_on_a_question_with_several_findings(self):
        self.law["question"] = self.sky["question"]
        for prior, other in ((self.sky, self.law), (self.law, self.sky)):
            (lead,) = leads.resolve(proposal(prior["question"], other["id"], prior["id"]))
            self.assertIn(prior["sources"][0]["locator"], lead)

    @patch.object(leads, "fetch")
    @patch.object(leads, "_read")
    def test_no_new_addresses_or_extra_leads(self, read, fetch):
        qid = self.sky["question"]
        with patch.object(references, "library", return_value=({}, [], {})):
            with self.assertRaises(policy.Hold):
                leads.resolve(proposal(qid, self.url, self.sky["id"]))
        with self.assertRaises(policy.Hold):
            leads.resolve(proposal(qid, self.law["id"]))
        with self.assertRaises(policy.Hold):
            leads.resolve(proposal(qid, "https://example.org/uncited"))
        with self.assertRaises(policy.Hold):
            leads.resolve(
                proposal("new/definition", f"{self.url} {self.url}#obj4", kind="expansion")
            )
        read.assert_not_called()
        fetch.assert_not_called()
