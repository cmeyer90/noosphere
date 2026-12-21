import unittest

from review import evidence, feedback, judge, policy, raters
from tests.test_raters import TEXT, example


class Recheck(unittest.TestCase):
    def test_supplement(self):
        row = {"passages": ["Primary result."], "additional_context": "Correction."}
        docs = ["Test limitations." + " more" * 400 + " As a limitation, follow-up was short."]
        evidence.supplement([{"locator": "Results and limitations"}], docs, [row])
        self.assertIn("follow-up was short", row["locator_context"])
        self.assertEqual(row["passages"], ["Primary result."])
        self.assertEqual(row["additional_context"], "Correction.")
        self.assertLessEqual(len(row["locator_context"]), 450)

    def test_hold_with_hint(self):
        item = example("Experts adjudicated cases.", "Three adjudicators agreed.")
        rows = [{"reference": 1, "passages": ["Private source"]}]

        def score(rule, choices, data):
            return "SWAPPED" if rule == raters.INSTRUCTION else next(iter(choices))

        ok, report = judge.review(item, rows, score)
        self.assertFalse(ok)
        for label in ("CLAIM_A", "UNCLEAR"):
            line = judge.diagnose(item["submission"], rows, lambda *_, v=label: v)
            self.assertNotIn("Private source", line)
            codes = list(feedback.codes(report + "\n" + line))
            self.assertIn("OUTCOME_ASSESSORS.SWAPPED", codes)
            self.assertEqual("SECOND_LOOK.CLAIM_A" in codes, label == "CLAIM_A")
        for label in ("CLAIM_B", "CLAIM_A\nunsafe"):
            with self.assertRaises(policy.Hold):
                judge.diagnose(item["submission"], rows, lambda *_, v=label: v)

    def test_active_swap(self):
        rows = [{"reference": 1, "passages": [TEXT]}]
        with self.assertRaisesRegex(policy.Hold, "assessor conflict"):
            list(judge.questions(example("The clinician completed ABC."), rows))
