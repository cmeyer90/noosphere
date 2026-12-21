"""Task creation never copies the issue body or reopens a closed decision."""

import unittest
from unittest.mock import patch

from review import queue


class TaskWriter(unittest.TestCase):
    def test_challenge_and_existing_work(self):
        task = {
            "kind": "challenge",
            "prior": "ten-rows",
            "field": "mathematics",
            "question": "How many dots are in ten rows?",
            "id": "triangular-numbers/ten",
        }
        packet = {
            "metadata": {"body": "Untrusted source text"},
            "submission": {"task": task, "specialist_review_required": False},
        }
        ticket = queue.ticket(17, packet, "a" * 40, 10)
        self.assertNotIn("Untrusted", ticket["body"])
        self.assertIn("correction", ticket["labels"])
        row = {
            "state": "open",
            "user": {"login": "github-actions[bot]", "type": "Bot", "id": 41898282},
            "labels": [{"name": name} for name in ticket["labels"]],
            "body": ticket["body"],
        }
        self.assertFalse(queue.available(18, task, [row]))
        self.assertTrue(queue.available(18, {**task, "prior": "another"}, [row]))
        self.assertFalse(queue.available(17, task, [{**row, "state": "closed"}]))
        with (
            patch.object(queue, "read_proposal", return_value=({}, packet)),
            patch.object(queue.github, "pages", return_value=[row]),
            patch.object(queue, "publish") as post,
        ):
            sha = "a" * 40
            digest = queue.fingerprint(17, packet, sha)
            for phase in ("inspect", "queue"):
                self.assertIsNone(queue.process(phase, 17, sha, 10, None, digest))
            post.assert_not_called()
