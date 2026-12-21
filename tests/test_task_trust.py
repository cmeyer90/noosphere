import json
import unittest
from unittest.mock import patch

from review import complete, policy
from tools import github, records

QUESTION = "Which outcomes did the trial registry specify before enrollment?"
QID = "trial-outcomes/registry"


def labels(*names):
    return [{"name": name} for name in names]


class TaskTrust(unittest.TestCase):
    def setUp(self):
        self.data = records.load()
        self.task = {
            "number": 21,
            "state": "open",
            "title": "Map trial outcomes",
            "user": {"login": "github-actions[bot]", "type": "Bot", "id": 41898282},
            "labels": labels("accepted", "expansion", "specialist review"),
            "body": "\n\n".join(
                [
                    "<!-- noosphere-proposal-v1 17 " + "a" * 64 + " -->",
                    "Screened from #17 by [automated review](https://github.com/cmeyer90/noosphere/actions/runs/10).",
                    "### Question ID",
                    QID,
                    "### Field ID",
                    "medicine",
                    "### Research question",
                    QUESTION,
                    "### Approved path",
                    "data/topics/trial-outcomes.json",
                    "",
                ]
            ),
        }

    def test_screened_task(self):
        self.assertEqual(github.trim_issue(self.task)["proposal"], 17)
        for row in [
            {**self.task, "user": {"login": "outsider"}},
            {**self.task, "user": {**self.task["user"], "id": 1}},
            {**self.task, "body": self.task["body"].replace("from #17", "from #29")},
            {**self.task, "labels": labels("expansion", "accepted")},
            {**self.task, "labels": self.task["labels"] + labels("atlas-ready")},
        ]:
            self.assertFalse(github.screened(row))

        self.assertFalse(github.research_task(self.task))

    def test_screened_recheck_must_address_the_original_finding(self):
        row = {
            **self.task,
            "labels": labels("accepted", "atlas-ready", "source check", "correction"),
            "body": self.task["body"].split("### Question ID")[0]
            + "### Question ID\n\ntriangular-numbers/ten\n\n### Field ID\n\nmathematics\n\n"
            + "### Research question\n\nHow many dots are there?\n\n### Finding ID\n\nten-rows",
        }
        response = {"question": "triangular-numbers/ten", "issue": 21}
        with patch.object(github, "request", return_value=row):
            with self.assertRaises(records.Invalid):
                github.check_issue(response)
            self.assertIn(
                "Matched #21", github.check_issue({**response, "responds_to": "ten-rows"})
            )

            with patch.object(
                complete, "request", return_value={"number": 21, "state": "closed"}
            ) as post:
                complete.complete(policy.task_snapshot(21, row))
                self.assertEqual(post.call_args.args[1], "issues/21")

    def test_expansion_pr_must_match_the_exact_approved_question(self):
        topic = {
            "id": "trial-outcomes",
            "field": "medicine",
            "title": "Study outcomes",
            "summary": "A comparison of outcome information recorded at different stages.",
            "aliases": [],
            "questions": [{"id": QID, "text": QUESTION}],
            "links": [
                {
                    "topic": "clinical-trials",
                    "reason": "The registry defines the outcomes for comparison.",
                }
            ],
        }
        meta = {"owner_branch": False, "title": "Map trial outcomes", "description": "Refs #21"}

        def check(record):
            files = {"data/topics/trial-outcomes.json": json.dumps(record).encode()}
            return policy.package(self.data, files, meta, online=True)

        with patch.object(github, "request", return_value=self.task):
            packet = check(topic)
            self.assertEqual(packet["submission"]["type"], "expansion")
            self.assertTrue(packet["submission"]["owner_review"])
            for row in [
                {**topic, "field": "history"},
                {
                    **topic,
                    "questions": [{"id": QID, "text": "What other information was recorded?"}],
                },
                {
                    **topic,
                    "questions": topic["questions"]
                    + [{"id": "trial-outcomes/other", "text": "Who recorded it?"}],
                },
            ]:
                with self.assertRaises(policy.Hold):
                    check(row)
