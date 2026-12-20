"""Falsification must be able to stop a plausible, otherwise passing submission."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from review import evidence, judge, policy
from tests.test_atlas import corpus, sample
from tests.test_review import META, files


class Challenge(unittest.TestCase):
    def setUp(self):
        self.packet = policy.package(corpus(), files(), META)
        self.source = [{"reference": 1, "passages": ["Selected text."]}]

    def test_seek_an_exception_outside_the_authors_window(self):
        with TemporaryDirectory() as root:
            page = (
                "Triangular number formula, rows, equations (1) and (2). " * 26
                + "Other material. " * 150
                + "Correction to the triangular number formula for odd rows. "
            )
            Path(root, "source-1").write_text(page)
            read = evidence.excerpts(self.packet, Path(root))
        checks = {title: data for title, _, _, data in judge.questions(self.packet, read)}
        self.assertNotIn("Correction", str(checks["Evidence and attribution"]))
        test = checks["Counterevidence"]
        self.assertIn("Correction", test["sources"][0]["additional_context"])
        self.assertEqual(test["sources"][0]["host"], "mathworld.wolfram.com")
        self.assertNotIn(META["title"], str(test))
        self.assertNotIn(sample()["method"], str(test))
        self.assertIn("5,050", test["independent_calculation"])

    def test_every_objection_holds_and_text_stays_private(self):
        for label in judge.OBJECTIONS:

            def vote(_prompt, choices, _data, result=label):
                return result if choices is judge.OBJECTIONS else next(iter(choices))

            ok, report = judge.review(self.packet, self.source, vote)
            self.assertEqual(ok, label == "SURVIVES")
            self.assertIn(label, report)
            self.assertNotIn("Selected text", report)
            self.assertRegex(report, r"\b[a-f0-9]{64}\b")
            self.assertLess(len(report.encode()), 4096)

    def test_missing_or_mismatched_passages_hold(self):
        for reference, spans in [(1, []), (1, [" "]), (2, ["unrelated"])]:
            with self.assertRaises(policy.Hold):
                list(judge.questions(self.packet, [{"reference": reference, "passages": spans}]))

    def test_numbered_heading_beats_cross_reference(self):
        text = "1.1 Pairing Each pair has eleven dots. " + "Unrelated text. " * 130
        text += "See Section 1.1 for pairing dots into rows."
        ref = {"locator": "Section 1.1, Pairing"}
        span = evidence.passages(text, self.packet["submission"], ref, 1250)
        self.assertIn("Each pair", span[0])
