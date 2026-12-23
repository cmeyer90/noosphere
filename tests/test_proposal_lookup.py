import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

import atlas
from review.queue import ticket
from tests.reading_examples import before_expansion
from tools import github
from tools.brief import brief


class ProposalLookup(unittest.TestCase):
    def setUp(self):
        self.data = before_expansion()
        self.proposal = dict(
            number=85,
            user=dict(login="outside"),
            state="open",
            labels=[],
            assignees=[],
            locked=False,
            comments=0,
            body="### Question ID\n\nnew-area/definition\n\nUnreviewed text",
        )

    def screened(self, question="new-area/definition"):
        task = dict(
            kind="expansion",
            id=question,
            field="mathematics",
            question="What does this area of mathematics cover?",
        )
        packet = dict(submission=dict(task=task, specialist_review_required=False))
        row = self.proposal | ticket(85, packet, "a" * 40, 10)
        return row | dict(
            number=86,
            labels=[dict(name=x) for x in row["labels"]],
            user=dict(login="github-actions[bot]", type="Bot", id=41898282),
        )

    def test_exact_unmapped_id_warns_about_duplicate_proposals(self):
        rows = [self.proposal, self.screened("new-area/definitions")]
        result = brief(self.data, rows, " NEW-AREA/DEFINITION ")
        self.assertEqual(result["next"], "inspect_issues")
        self.assertEqual(result["issues"], [85])
        self.assertEqual(result["tasks"], [])
        self.assertNotIn("Unreviewed text", json.dumps(result))
        with patch.object(github, "pages", return_value=rows), redirect_stdout(StringIO()) as out:
            atlas.work(self.data, "new-area/definition", False)
        self.assertIn("#85", out.getvalue())
        self.assertNotIn("#86", out.getvalue())
        self.assertNotIn("Unreviewed text", out.getvalue())

    def test_a_proposal_cannot_shadow_an_alias(self):
        row = self.proposal | dict(body="### Question ID\n\nacr/eular")
        result = brief(self.data, [row], "ACR/EULAR")
        self.assertIn("aps/purpose", [q["id"] for q in result["questions"]])

    def test_followup_is_a_hint_until_the_exact_task_is_inspected(self):
        row = self.screened()
        result = brief(self.data, [row], issue=85)
        self.assertEqual(result["next"], "inspect_issues")
        self.assertEqual(result["issues"], [86])
        self.assertEqual(result["tasks"], [])
        self.assertNotIn("reading", result)
        task = brief(self.data, [row], issue=86)["tasks"][0]
        self.assertEqual((task["type"], task["proposal"]), ("expansion", 85))
        self.assertNotIn("issues", brief(self.data, [row], "aps", issue=85))

    def test_closed_or_imitation_tasks_are_excluded(self):
        row = self.screened()
        for change in [
            dict(state="closed"),
            dict(user=dict(login="outside")),
            dict(pull_request={}),
        ]:
            result = brief(self.data, [self.proposal, row | change], issue=85)
            self.assertEqual(result["next"], "check_issue")
            self.assertNotIn("issues", result)
