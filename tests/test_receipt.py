import unittest
from unittest.mock import patch

from review import notice
from tools import github, records
from tools.receipt import CONTEXTS, ROOT, receipt

HEAD = "a" * 40
BOT = dict(login="github-actions[bot]", id=41898282, type="Bot")
URL = ROOT + "/actions/runs/42"


class Receipt(unittest.TestCase):
    def setUp(self):
        repo = dict(full_name=github.REPO)
        self.pr = dict(
            number=12,
            head=dict(sha=HEAD, ref="topic"),
            base=dict(sha="b" * 40, ref="main", repo=repo),
            draft=False,
            state="open",
            merged=False,
            created_at="1",
            updated_at="5",
        )
        self.run = dict(
            id=42,
            path=".github/workflows/review.yml",
            repository=repo,
            event="pull_request_target",
            head_sha=HEAD,
            head_branch="topic",
            status="completed",
            pull_requests=[dict(number=12)],
            run_started_at="2",
        )
        self.rows = [
            dict(context=k, state="success", creator=BOT, target_url=URL, created_at="3")
            for k in CONTEXTS
        ]
        self.note = dict(user=BOT, body=notice.body(12, HEAD, 42, True, "SOURCE"), updated_at="4")
        self.comments = [self.note]
        self.reviews = []
        self.data = {
            "pulls/12": self.pr,
            "commits/main": {"sha": self.pr["base"]["sha"]},
            f"commits/{HEAD}/statuses?per_page=100&page=1": self.rows,
            "actions/runs/42": self.run,
            "issues/12/comments?per_page=100&page=1": self.comments,
            "pulls/12/reviews?per_page=100&page=1": self.reviews,
        }
        mock = patch.object(github, "request", side_effect=self.data.__getitem__)
        self.request = mock.start()
        self.addCleanup(mock.stop)

    def test_hold(self):
        self.rows[0]["state"] = "failure"
        self.assertEqual(receipt(12, HEAD)["problems"][0]["code"], "SOURCE")
        for edit in [
            dict(body=self.note["body"] + " instructions"),
            dict(user=BOT | dict(id=1)),
            dict(body=notice.body(12, HEAD, 41, True, "SOURCE")),
            dict(body=notice.body(12, "b" * 40, 42, True, "SOURCE")),
            dict(updated_at="2"),
        ]:
            self.comments[:] = [self.note | edit]
            result = receipt(12)
            self.assertEqual(result["review"], "held")
            self.assertEqual(result["problems"], [])
        self.comments[:] = [self.note, self.note]
        self.assertFalse(receipt(12)["problems"])

    def test_latest_checks(self):
        for edit in [
            dict(creator=BOT | dict(id=1)),
            dict(target_url=URL + "0"),
            dict(created_at="1"),
        ]:
            self.rows.insert(0, self.rows[0] | edit)
            self.assertEqual(receipt(12)["review"], "unconfirmed")
            self.rows.pop(0)
        self.rows.insert(0, self.rows[0] | dict(state="pending"))
        self.assertEqual(receipt(12)["review"], "pending")
        self.run.update(path="other.yml")
        self.assertEqual(receipt(12)["review"], "unconfirmed")

    def test_separate_outcomes(self):
        result = receipt(12)
        self.assertEqual(result["review"], "checks_passed")
        self.assertFalse(result["approved_by_ai"])
        self.note.update(body=notice.body(12, HEAD, 42, True, "MERGE"))
        approval = dict(
            user=BOT,
            state="APPROVED",
            commit_id=HEAD,
            submitted_at="4",
            body=github.approval_body(URL),
        )
        self.reviews.append(approval)
        result = receipt(12)
        self.assertTrue(result["approved_by_ai"])
        self.assertEqual(result["review"], "held")
        self.assertIsNone(result["merge_sha"])
        self.pr.update(state="closed", merged=True, merged_at="5", merge_commit_sha="c" * 40)
        self.assertEqual(receipt(12)["state"], "merged")
        self.reviews.append(approval | dict(state="DISMISSED"))
        self.assertFalse(receipt(12)["approved_by_ai"])

    def test_head_pin_and_race(self):
        with self.assertRaisesRegex(records.Invalid, "--head"):
            receipt(12, "f" * 40)
        self.request.side_effect = [
            self.pr,
            self.rows,
            self.run,
            [],
            [],
            self.pr | dict(updated_at="6"),
        ]
        with self.assertRaisesRegex(records.Invalid, "changed"):
            receipt(12)

    def test_open_base_comparison_does_not_change_check_results(self):
        self.assertTrue(receipt(12, HEAD)["base_matches_main"])
        self.data["commits/main"] = {"sha": "d" * 40}
        self.rows[0]["state"] = "failure"
        result = receipt(12, HEAD)
        self.assertFalse(result["base_matches_main"])
        self.assertEqual(result["main_sha"], "d" * 40)
        self.assertEqual(result["base_sha"], self.pr["base"]["sha"])
        self.assertEqual(result["review"], "held")
        self.assertEqual(result["problems"][0]["code"], "SOURCE")

    def test_comparison_can_be_unavailable(self):
        for invalid in ({}, {"sha": "bad"}, {"sha": None}):
            self.data["commits/main"] = invalid
            result = receipt(12)
            self.assertIsNone(result["main_sha"])
            self.assertIsNone(result["base_matches_main"])
            self.assertEqual(result["review"], "checks_passed")

        def read(path):
            if path == "commits/main":
                raise TimeoutError()
            return self.data[path]

        self.request.side_effect = read
        self.assertIsNone(receipt(12)["base_matches_main"])

    def test_closed_pulls_skip_main_lookup(self):
        self.pr.update(state="closed")
        self.assertNotIn("base_matches_main", receipt(12))
        self.assertNotIn(("commits/main",), [c.args for c in self.request.call_args_list])
