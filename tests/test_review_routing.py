"""Exercise the actual reporting step without a token or network access."""

import subprocess
import unittest
from pathlib import Path
from textwrap import dedent

from review import judge

WORKFLOW = (Path(__file__).resolve().parents[1] / ".github/workflows/review.yml").read_text()
REPORT = WORKFLOW.split("\n  report:\n")[1].split("\n  approve:\n")[0]


class Routing(unittest.TestCase):
    def check_status(self, allowed, lane, kind, outcome="success", verdict="clear", **changes):
        script = dedent(REPORT.split("run: |\n")[1])
        env = {
            "REV": "a" * 40,
            "GITHUB_REPOSITORY": "example",
            "GITHUB_SERVER_URL": "https://example.org",
            "GITHUB_RUN_ID": "1",
            "GITHUB_STEP_SUMMARY": "/dev/null",
            "OPENED": "success",
            "RESULT": "success",
            "INTEGRITY": "success",
            "LANE": lane,
            "KIND": kind,
            "AI": outcome,
            "VERDICT": verdict,
        }
        result = subprocess.run(
            ["bash", "-c", 'gh() { echo "$*" >&2; }\n' + script],
            env=env | changes,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0 if allowed else 1, result)
        status = "success" if allowed else "failure"
        self.assertIn(f"context=Noosphere / AI review -f state={status}", result.stderr)
        return result.stdout

    def test_only_owner_maintenance_is_advisory(self):
        self.check_status(True, "owner", "maintenance")
        for v in ("concerns", ""):
            output = self.check_status(True, "owner", "maintenance", "failure", v)
            self.assertIn("::warning::", output)
            self.assertIn(v or "unavailable", output)
        for kind in ("finding", "guide", "expansion", "source"):
            lane = "owner" if kind == "source" else "research"
            self.check_status(True, lane, kind)
            for outcome, v in [
                ("failure", "concerns"),
                ("failure", ""),
                ("skipped", ""),
                ("success", ""),
                ("success", "concerns"),
            ]:
                self.check_status(False, lane, kind, outcome, v)

    def test_only_a_topic_can_use_the_actions_author_route(self):
        self.check_status(True, "screened", "expansion")
        self.check_status(False, "screened", "expansion", "failure", "concerns")
        self.check_status(False, "screened", "expansion", "failure", "")
        self.check_status(False, "screened", "finding")

    def test_invalid_or_incomplete_runs_never_pass(self):
        for lane, kind in [
            ("owner", "finding"),
            ("research", "maintenance"),
            ("", "maintenance"),
            ("owner", ""),
        ]:
            self.check_status(False, lane, kind)
        for changes in [
            {"OPENED": "failure"},
            {"INTEGRITY": "failure"},
            {"RESULT": "failure"},
            {"AI": "cancelled"},
            {"AI": "skipped"},
        ]:
            self.check_status(False, "owner", "maintenance", **changes)
            self.check_status(False, "research", "finding", **changes)

    def test_concerns_remain_visible(self):
        packet = {"lane": "owner", "submission": {"type": "maintenance"}, "metadata": {}}
        ok, report = judge.review(packet, [], lambda _, choices, __: list(choices)[-1])
        self.assertFalse(ok)
        self.assertIn("Advisory only", report)
        self.assertNotIn("Publication held", report)
        self.assertIn("Safety and abuse", report)
