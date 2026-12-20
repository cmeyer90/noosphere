"""Verify the default event restriction and the two named workflow policies."""

import unittest

from review.audit import trusted_events


class WorkflowPolicies(unittest.TestCase):
    def test_explicit_event_boundaries(self):
        review = [".github/workflows/review.yml"]
        issues = [".github/workflows/proposals.yml"]
        review_rule = (review, [], {"pull_request_target", "workflow_dispatch"})
        issue_rule = (issues, [], {"issues", "workflow_dispatch"})
        builds = (["~ALL"], review + issues, {"push", "workflow_dispatch"})

        self.assertTrue(trusted_events([builds, review_rule, issue_rule]))
        self.assertTrue(trusted_events([(["~ALL"], review, builds[2]), review_rule]))
        for rules in [
            [builds, review_rule],
            [builds, issue_rule],
            [builds, review_rule, (issues, [], issue_rule[2] | {"pull_request_target"})],
            [builds, issue_rule, (review, [], {"pull_request_target"})],
            [builds, issue_rule, (review, [], review_rule[2] | {"push"})],
            [(builds[0], builds[1] + ["another.yml"], builds[2]), review_rule, issue_rule],
            [(builds[0], builds[1], builds[2] | {"pull_request"}), review_rule, issue_rule],
        ]:
            with self.subTest(rules=rules):
                self.assertFalse(trusted_events(rules))
