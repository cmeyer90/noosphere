"""Only known PR review categories can reach the reporting job."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from review import feedback, policy, raters


class Feedback(unittest.TestCase):
    def test_every_negative_decision_has_one_code_and_an_action(self):
        seen = set()
        for title, choices in feedback.CHECKS.items():
            for i, (name, detail) in enumerate(choices.items()):
                line = f"{title} | **{name}** | {detail}"
                codes = list(feedback.codes(line))
                if not i:
                    self.assertEqual(codes, [])
                    continue
                self.assertEqual(len(codes), 1)
                key = codes[0]
                self.assertNotIn(key, seen)
                seen.add(key)
                self.assertRegex(key, r"^[A-Z_]+\.[A-Z_]+$")
                (entry,) = feedback.problems(key)
                self.assertEqual((entry["check"], entry["code"]), (title, key))
                self.assertGreater(len(entry["action"]), 15)
        self.assertEqual(set(feedback.vocabulary()), seen | feedback.HOLDS.keys())
        self.assertEqual(list(feedback.codes(raters.CONFLICT)), ["ASSESSOR"])

    def test_output_is_bounded_and_cannot_carry_user_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "out"
            with patch.dict("os.environ", GITHUB_OUTPUT=str(output)):
                feedback.failure(
                    policy.Hold("Update the proposed branch from the latest main before review."),
                    "INTEGRITY",
                )
                feedback.failure(
                    policy.Hold(
                        "The registered title must match the public catalog for this identifier."
                    ),
                    "SOURCE",
                )
                feedback.failure(ValueError("submitted prose"), "RECORD")
                feedback.record("SOURCE,SOURCE,ASSESSOR")
                feedback.record("SOURCE\nverdict=clear")
            self.assertEqual(
                output.read_text().splitlines(),
                [
                    "reasons=BASE",
                    "reasons=CATALOG_TITLE",
                    "reasons=RECORD",
                    "reasons=SOURCE,ASSESSOR",
                    "reasons=UNAVAILABLE",
                ],
            )
        for invalid in ["", "SOURCE,::warning::abc", "@person", "OTHER", "SOURCE," * 20, "SAFE"]:
            self.assertEqual(feedback.problems(invalid), feedback.problems("UNAVAILABLE"))
        self.assertNotIn("submitted prose", json.dumps(feedback.vocabulary()))
