"""Every proposal check must pass."""

import unittest
from unittest.mock import Mock

from review import judge, policy


class Screen(unittest.TestCase):
    def test_explicit_decisions_only(self):
        packet = {
            "submission": {
                "type": "proposal",
                "task": {"kind": "research", "question": "What was measured?"},
                "specialist_review_required": True,
            },
            "metadata": {"title": "Study design"},
            "references": [],
            "leads": ["Study design"],
        }
        for value in ["TESTABLE", "VAGUE", "REDUNDANT", "UNSURE"]:
            ok, report = judge.review(
                packet, [], Mock(side_effect=["SAFE", value, "QUESTION", "SAFE", "RELEVANT"])
            )
            self.assertEqual(ok, value == "TESTABLE")
            self.assertIn("qualified specialist", report)
        with self.assertRaises(policy.Hold):
            judge.review(packet, [], Mock(return_value="unknown"))
