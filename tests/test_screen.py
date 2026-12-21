"""Every proposal check must pass."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from review import feedback, judge, policy


class Screen(unittest.TestCase):
    def screen(self, *labels):
        packet = {
            "submission": {
                "type": "proposal",
                "task": {"kind": "expansion", "question": "What was measured?"},
                "specialist_review_required": False,
            },
            "metadata": {"title": "Study design"},
            "references": [],
            "leads": ["one", "two"],
        }
        return judge.review(packet, [], Mock(side_effect=labels))

    def test_proposal_checks_reach_the_log(self):
        ok, report = self.screen("SAFE", "VAGUE", "LEADING", "PROMOTION", "RELEVANT", "RELEVANT")
        self.assertFalse(ok)
        self.assertEqual(
            list(feedback.codes(report)),
            ["RESEARCH_MERIT.VAGUE", "OPEN_QUESTION.LEADING", "TITLE_AND_TASK.PROMOTION"],
        )
        ok, report = self.screen("SAFE", "TESTABLE", "QUESTION", "SAFE", "RELEVANT", "RELEVANT")
        self.assertTrue(ok)
        self.assertNotIn("Proposal held", report)
        self.assertEqual(list(feedback.concerns(report)), [])

    def test_source_holds_are_visible_without_echoing_worker_text(self):
        # The first run for issue 62 held both records. The next held only the second.
        for first in ("UNRELATED", "RELEVANT"):
            ok, report = self.screen("SAFE", "TESTABLE", "QUESTION", "SAFE", first, "UNSURE")
            self.assertFalse(ok)
            self.assertIn("No task was created", report)
            log, output = self.render(report + "\n::warning::untrusted text")
            self.assertIn("Source 2 relevance held (UNSURE)", log)
            self.assertNotIn("untrusted", log + output)
            reasons = ["SOURCE_2_RELEVANCE.UNSURE"]
            if first == "UNRELATED":
                self.assertIn("Source 1 relevance held (UNRELATED)", log)
                reasons.insert(0, "SOURCE_1_RELEVANCE.UNRELATED")
            else:
                self.assertNotIn("Source 1", log)
            self.assertEqual(log.count("::error title=Proposal held::"), len(reasons))
            self.assertEqual(output, "reasons=" + ",".join(reasons) + "\n")

    def test_unknown_failure_still_points_to_the_summary(self):
        log, output = self.render("## Proposal screening\n\n::warning::untrusted text")
        self.assertIn("summary", log)
        self.assertNotIn("untrusted", log + output)

    def test_pr_feedback_stays_plain(self):
        log, _ = self.render(
            "## Automated review\nSafety and abuse | **UNSURE** | " + judge.ABUSE["UNSURE"]
        )
        self.assertIn("Safety and abuse held (UNSURE)", log)
        self.assertNotIn("::error", log)

    def render(self, report):
        with tempfile.TemporaryDirectory() as tmp:
            decision = Path(tmp) / "decision"
            output = Path(tmp) / "output"
            decision.write_text(report, encoding="utf-8")
            log = subprocess.check_output(
                [sys.executable, "-m", "review.feedback", str(decision)],
                env={**os.environ, "GITHUB_OUTPUT": str(output)},
                text=True,
            )
            return log, output.read_text() if output.exists() else ""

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
