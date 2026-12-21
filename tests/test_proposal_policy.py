"""An exception for exactly one issue workflow must cover no other path or event."""

import unittest

from review.audit import trusted_events


class EventRules(unittest.TestCase):
    def test_named_exceptions_only(self):
        pr = [".github/workflows/review.yml"]
        issue = [".github/workflows/proposals.yml"]
        review = (pr, [], {"pull_request_target", "workflow_dispatch"})
        intake = (issue, [], {"issues", "workflow_dispatch"})
        default = (["~ALL"], issue + pr, {"push", "workflow_dispatch"})
        self.assertTrue(trusted_events([intake, default, review]))
        for invalid in [
            [review, default],
            [intake, default],
            [review, intake, default, default],
            [review, default, (issue, [], intake[2] | {"pull_request_target"})],
            [intake, default, (pr, [], review[2] | {"issues"})],
            [intake, review, (default[0], pr, default[2])],
            [intake, review, (default[0], issue + pr + ["other.yml"], default[2])],
            [intake, review, (default[0], issue + pr, default[2] | {"issues"})],
        ]:
            with self.subTest(invalid):
                self.assertFalse(trusted_events(invalid))
