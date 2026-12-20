"""Task creation never copies the issue body or reopens a closed decision."""

import unittest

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
