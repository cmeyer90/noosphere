import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

import atlas
from review.queue import estimate, ticket
from tests.reading_examples import before_expansion
from tools import github


class WorkQueue(unittest.TestCase):
    def setUp(self):
        self.issue = dict(
            number=35,
            state="open",
            comments=1,
            locked=False,
            assignees=[],
            title="Study groups",
            user=dict(login=github.OWNER),
            labels=[dict(name="atlas-ready")],
            body="### Question ID\n\naps/populations\n\n### Time budget\n\n30 minutes",
        )

    def show(self, *rows, subject="aps"):
        with patch.object(github, "pages", return_value=rows), redirect_stdout(StringIO()) as out:
            atlas.work(before_expansion(), subject, False)
        return out.getvalue()

    def test_fork_overlap_is_a_number_only(self):
        pr = dict(number=78, state="open", pull_request={}, body="Refs #35\nOutside text")
        text = self.show(self.issue, pr, pr | dict(number=81, state="closed"))
        self.assertIn("#35  aps/populations", text)
        self.assertIn("30 min", text)
        self.assertIn("#78", text)
        self.assertNotIn("#81", text)
        self.assertNotIn("Outside text", text)

    def test_budget_matches_queue_and_respects_the_operator_limit(self):
        data = before_expansion()
        cases = [
            ("30mins", 30, []),
            ("1 HR", 60, ["over_budget"]),
            ("24hours", 1440, ["over_budget"]),
            ("25h", None, ["unknown_duration"]),
            ("1441 min", None, ["unknown_duration"]),
            ("30-60 min", None, ["unknown_duration"]),
        ]
        for value, expected, flags in cases:
            with self.subTest(value=value):
                body = self.issue["body"].replace("30 minutes", value)
                row = self.issue | dict(body=body)
                task = atlas.brief(data, [row], minutes=30)["tasks"][0]
                self.assertEqual(task["minutes"], expected)
                self.assertEqual(estimate(dict(metadata=dict(body=body))), expected)
                self.assertEqual(task["flags"], flags)

    def test_mixed_case_reservation_stays_unavailable(self):
        labels = self.issue["labels"] + [dict(name="In-Progress")]
        row = self.issue | dict(labels=labels)
        self.assertNotIn("#35  aps/populations", self.show(row))
        self.assertIn("unavailable", atlas.brief(before_expansion(), [row])["tasks"][0]["flags"])

    def test_only_the_screened_expansion_enters_the_queue(self):
        task = dict(
            kind="expansion",
            id="aps/selection",
            field="medicine",
            question="How were the groups selected?",
            builds_on="aps/populations",
        )
        packet = dict(submission=dict(task=task, specialist_review_required=True))
        row = self.issue | ticket(18, packet, "1" * 40, 1)
        row["user"] = dict(login="github-actions[bot]", id=41898282, type="Bot")
        row["labels"] = [dict(name=x) for x in row["labels"]]
        text = self.show(row, subject=task["id"])
        self.assertIn(task["question"], text)
        self.assertIn("Builds on aps/populations", text)
        self.assertIn("data/topics/aps.json. Leave it unanswered.", text)
        self.assertNotIn("Screened question", self.show(row | dict(locked=True)))
        self.assertNotIn("Screened question", self.show(row | dict(user=dict(login="outside"))))
