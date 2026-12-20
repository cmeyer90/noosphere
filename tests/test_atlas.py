import json
import shutil
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import atlas
from tools import changes, github, records


def sample():
    return {
        "id": "test-fixture-hundred",
        "issue": 1,
        "question": "triangular-numbers/hundred",
        "kind": "calculation",
        "claim": "The rows from one through one hundred contain 5,050 dots.",
        "method": "Sum each row, then compare with the number of pairs times 101.",
        "limits": "One finite instance cannot establish the general formula.",
        "sources": [
            {
                "author": "Wolfram MathWorld",
                "title": "Triangular Number",
                "url": "https://mathworld.wolfram.com/TriangularNumber.html",
                "locator": "Equations (1) and (2)",
            }
        ],
        "check": {"operation": "sum-range", "start": 1, "end": 100, "result": 5050},
    }


class Content(unittest.TestCase):
    def setUp(self):
        self.base = records.load()
        self.data = deepcopy(self.base)
        self.addition = sample()
        self.data["findings"]["test-fixture-hundred"] = self.addition
        self.paths = {"data/findings/test-fixture-hundred.json": "A"}

    def check(self):
        records.validate(self.data)
        return changes.policy(self.paths, self.base, self.data)

    def test_valid(self):
        self.assertIn("issue #1", self.check())

    def test_wrong_result(self):
        self.addition["check"]["result"] = 5000
        with self.assertRaisesRegex(records.Invalid, "calculation"):
            self.check()

    def test_correct_result_for_wrong_question(self):
        self.addition["check"].update(end=10, result=55)
        with self.assertRaisesRegex(records.Invalid, "inputs"):
            self.check()

    def test_invalid_calculation(self):
        for val in (None, "5050", 5050.0, True):
            with self.subTest(val=val), self.assertRaises(records.Invalid):
                self.addition["check"]["result"] = val
                self.check()

    def test_missing_evidence(self):
        self.addition["sources"] = []
        with self.assertRaisesRegex(records.Invalid, "sources"):
            self.check()

    def test_missing_issue(self):
        del self.addition["issue"]
        with self.assertRaisesRegex(records.Invalid, "issue"):
            self.check()

    def test_incomplete_reference(self):
        self.addition["sources"][0]["locator"] = "TODO"
        with self.assertRaisesRegex(records.Invalid, "placeholder"):
            self.check()

    def test_no_embedded_credentials_or_untrusted_protocols(self):
        for url in (
            "javascript:alert(1)",
            "https://abc:xyz@abc.org",
            "https://127.0.0.1/",
            "file:///tmp/input",
            "https://x.org\ny",
            "https://localhost/a",
        ):
            with self.subTest(url=url), self.assertRaises(records.Invalid):
                self.addition["sources"][0]["url"] = url
                self.check()

    def test_duplicate_finding(self):
        self.addition["claim"] = self.data["findings"]["ten-rows"]["claim"].upper()
        with self.assertRaisesRegex(records.Invalid, "duplicate"):
            self.check()

    def test_unknown_question(self):
        self.addition["question"] = "orbits/new"
        with self.assertRaisesRegex(records.Invalid, "unknown question"):
            self.check()

    def test_invalid_link(self):
        self.data["topics"]["aps"]["links"][0]["topic"] = "not-a-topic"
        with self.assertRaisesRegex(records.Invalid, "bad link"):
            self.check()

    def test_challenge_must_reference_this_question(self):
        self.addition.update(kind="correction", responds_to="ten-rows")
        with self.assertRaisesRegex(records.Invalid, "different finding"):
            self.check()

    def test_duplicate_json_key(self):
        with self.assertRaisesRegex(records.Invalid, "duplicate key"):
            records.parse(b'{"same":1,"same":2}')

    def test_overwrite(self):
        for action in ("D", "M"):
            with self.subTest(action=action), self.assertRaises(records.Invalid):
                changes.policy({"data/findings/ten-rows.json": action}, self.base, self.base)

    def test_mixed_change(self):
        self.paths["tools/records.py"] = "M"
        with self.assertRaisesRegex(records.Invalid, "separate"):
            self.check()

    def test_new_question_allowed_as_expansion(self):
        self.data["topics"]["aps"]["aliases"].append("APS classification")
        self.assertIn(
            "expansion", changes.policy({"data/topics/aps.json": "M"}, self.base, self.data)
        )

    def test_topic_history(self):
        self.data["topics"]["aps"]["questions"].pop()
        with self.assertRaisesRegex(records.Invalid, "append-only"):
            changes.policy({"data/topics/aps.json": "M"}, self.base, self.data)

    def test_subject_matching(self):
        for query, topic in (
            ("Hughes syndrome", "aps"),
            ("Nyaya", "perception"),
            ("P!=NP", "p-vs-np"),
            ("仁", "ren"),
        ):
            self.assertTrue(
                any(i.startswith(topic + "/") for i, _ in atlas.questions(self.data, query))
            )


class GitHubTests(unittest.TestCase):
    def test_issue_form_variants(self):
        for text in (
            "### Question ID\n\ntriangular-numbers/hundred\n\n",
            "### Question ID\r\n\r\n\x60triangular-numbers/hundred\x60\r\n",
        ):
            self.assertEqual(github.question_id(text), "triangular-numbers/hundred")

    def test_issue_pairing(self):
        fixture = {
            "user": {"login": github.OWNER},
            "state": "open",
            "labels": [{"name": "atlas-ready"}],
            "body": "### Question ID\n\naps/purpose",
        }
        with patch("tools.github.request", return_value=fixture):
            with self.assertRaisesRegex(records.Invalid, "Question ID"):
                github.check_issue(sample())
            fixture["body"] = "### Question ID\n\ntriangular-numbers/hundred"
            self.assertIn("Matched", github.check_issue(sample()))
            fixture["body"] += "\n\n### Finding ID\n\n_No response_\n\n"
            self.assertIn("Matched", github.check_issue(sample()))

    def test_issue_follow_up_pairing(self):
        fixture = {
            "user": {"login": github.OWNER},
            "state": "open",
            "labels": [{"name": "atlas-ready"}],
            "body": "### Question ID\r\n\r\ntriangular-numbers/ten\r\n\r\n### Finding ID\r\n\r\n\x60ten-rows\x60\r\n",
        }
        response = sample() | {"question": "triangular-numbers/ten"}
        with patch("tools.github.request", return_value=fixture):
            with self.assertRaisesRegex(records.Invalid, "ten-rows"):
                github.check_issue(response)
            response["responds_to"] = "ten-rows"
            self.assertIn("Matched", github.check_issue(response))

    def test_independent_approval_on_latest_revision(self):
        pr = {"user": {"login": "author"}, "head": {"sha": "new"}, "merged_at": "2026-10-15"}
        review = {
            "user": {"login": "reader", "type": "User"},
            "commit_id": "new",
            "state": "APPROVED",
            "submitted_at": "2026-10-14",
        }
        self.assertEqual(github.approved([review], pr), ["reader"])
        for change in [
            {"user": {"login": "author", "type": "User"}},
            {"commit_id": "old"},
            {"user": {"login": "robot", "type": "Bot"}},
            {"submitted_at": "2026-11-01"},
        ]:
            self.assertEqual(github.approved([review | change], pr), [])
        self.assertEqual(github.approved([review, review | {"state": "DISMISSED"}], pr), [])


class GitObjects(unittest.TestCase):
    def test_untrusted_tree(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)

            def git(*args):
                return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

            git("init", "-q")
            git("config", "user.name", "Local test")
            git("config", "user.email", "test@example.org")
            git("config", "commit.gpgsign", "false")
            shutil.copytree(records.ROOT / "data", root / "data")
            git("add", "data")
            git("commit", "-qm", "base")
            new = root / "data/findings/test-fixture-hundred.json"
            new.write_text(json.dumps(sample()))
            self.assertEqual(
                changes.diff("HEAD", root=root), {"data/findings/test-fixture-hundred.json": "A"}
            )
            git("add", "data")
            git("commit", "-qm", "valid")
            self.assertIn("issue #1", changes.check_change("HEAD^", "HEAD", root=root))
            new.unlink()
            new.symlink_to("ten-rows.json")
            git("add", "data")
            git("commit", "-qm", "symlink")
            with self.assertRaisesRegex(records.Invalid, "mode"):
                changes.tree("HEAD", root=root)
