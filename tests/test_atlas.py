import json
import shutil
import subprocess
import tempfile
import unittest
from argparse import Namespace
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import atlas
from tools import changes, github, knowledge, records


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


def guide_sample():
    return {
        "id": "test-fixture-hundred",
        "answer": "A triangle with 100 rows contains 5,050 dots.",
        "background": "Each new row in the triangle has one more dot than the row above it.",
        "why": "Pairing rows turns a long problem into a much smaller calculation.",
        "evidence": "The fifty pairs of rows have a total of one hundred and one dots each.",
        "connections": [
            {
                "topic": "graph-theory",
                "reason": "Pairing the edges of a graph also lets us check a result.",
            }
        ],
    }


def corpus():
    """Keep the sample question unanswered even when real contributions arrive."""
    base = records.load()
    for key, finding in list(base["findings"].items()):
        if finding["question"] == sample()["question"]:
            del base["findings"][key]
            base["guides"].pop(key, None)
    return base


class Content(unittest.TestCase):
    def setUp(self):
        self.base = corpus()
        self.data = deepcopy(self.base)
        self.addition = sample()
        self.data["findings"]["test-fixture-hundred"] = self.addition
        self.data["guides"]["test-fixture-hundred"] = guide_sample()
        self.paths = {
            "data/findings/test-fixture-hundred.json": "A",
            "data/guides/test-fixture-hundred.json": "A",
        }

    def check(self):
        records.validate(self.data)
        return changes.policy(self.paths, self.base, self.data)

    def test_work_introduces_the_subject_and_keeps_reading_order(self):
        output = StringIO()
        with redirect_stdout(output):
            atlas.work(self.base, "infinity", True)
        text = output.getvalue()
        self.assertLess(text.index("infinite collection"), text.index("infinity/fractions"))
        self.assertLess(text.index("infinity/fractions"), text.index("infinity/sizes"))
        task = dict(
            title="Read this example",
            state="open",
            user={"login": github.OWNER},
            locked=False,
            assignees=[],
            comments=0,
            labels=[dict(name="atlas-ready")],
        )
        child = dict(task, number=1, body="### Question ID\n\naps/comparison")
        parent = dict(task, number=2, body="### Question ID\n\naps/purpose")
        held = dict(child, number=3, labels=[*task["labels"], dict(name="Hold")])
        output = StringIO()
        with (
            patch("tools.github.pages", return_value=[child, held, parent]),
            redirect_stdout(output),
        ):
            atlas.work(self.base, "aps", False)
        text = output.getvalue()
        self.assertIn("Antiphospholipid syndrome", text)
        self.assertLess(text.index("#2 "), text.index("#1 "))
        self.assertNotIn("#3 ", text)
        self.assertIn("Builds on aps/purpose", text)
        self.assertIn("Specialist review required.", text)

    def test_valid(self):
        self.assertIn("issue #1", self.check())

    def test_guide_required_and_connections_checked(self):
        bad = {"data/findings/test-fixture-hundred.json": "A"}
        with self.assertRaisesRegex(records.Invalid, "reader guide"):
            changes.policy(bad, self.base, self.data)
        for name in ("triangular-numbers", "non-existent"):
            self.data["guides"]["test-fixture-hundred"]["connections"][0]["topic"] = name
            with self.assertRaisesRegex(records.Invalid, "connection"):
                self.check()

    def test_guide_citations_exist(self):
        self.data["guides"]["test-fixture-hundred"]["sections"] = [
            {
                "heading": "Further reading",
                "text": "The cited location should explain the numerical argument.",
                "cite": [2],
            }
        ]
        with self.assertRaisesRegex(records.Invalid, "source number"):
            self.check()

    def test_answer_states_do_not_infer_consensus(self):
        q = "triangular-numbers/hundred"
        self.assertEqual(knowledge.index(self.base)[q]["status"], "open")
        item = knowledge.index(self.data)[q]
        self.assertEqual(item["status"], "answered")
        self.assertEqual(item["answer"], guide_sample()["answer"])
        self.assertIsNone(knowledge.outcome([{"kind": "inconclusive"}])[1])
        for kind, state in (
            ("correction", "contested"),
            ("disagreement", "contested"),
            ("summary", "multiple"),
        ):
            self.assertEqual(knowledge.outcome([self.addition, {"kind": kind}]), (state, None))
        self.assertEqual(
            knowledge.outcome([self.addition, {"kind": "verification"}])[1], self.addition
        )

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
        with self.assertRaisesRegex(
            records.Invalid, r"data/findings/test-fixture-hundred\.json: sources"
        ):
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

    def test_verification_is_a_distinct_record_on_the_same_question(self):
        record = self.addition
        record.update(
            kind="verification",
            question="triangular-numbers/ten",
            claim="Ten rows comprise five pairs of eleven dots, summing to fifty-five dots.",
            check={"operation": "sum-range", "start": 1, "end": 10, "result": 55},
        )
        with self.assertRaisesRegex(records.Invalid, "responds_to"):
            self.check()
        record["responds_to"] = "ten-rows"
        self.assertIn("issue #1", self.check())
        self.assertEqual(self.base["findings"]["ten-rows"], self.data["findings"]["ten-rows"])
        record["responds_to"] = "aps-criteria-purpose"
        with self.assertRaisesRegex(records.Invalid, "different finding"):
            self.check()

    def test_draft_response_never_overwrites_a_record(self):
        with (
            tempfile.TemporaryDirectory() as temp,
            patch("atlas.ROOT", Path(temp)),
            redirect_stdout(StringIO()),
        ):
            directory = Path(temp) / "data/findings"
            directory.mkdir(parents=True)
            args = Namespace(
                id="test-answer", question="triangular-numbers/ten", issue=9, responds_to="ten-rows"
            )
            atlas.draft(self.base, args)
            record = json.loads((directory / "test-answer.json").read_text())
            self.assertEqual(record["kind"], "verification")
            self.assertEqual(record["responds_to"], "ten-rows")
            self.assertEqual(record["check"]["end"], 10)
            with self.assertRaises(FileExistsError):
                atlas.draft(self.base, args)
            self.assertTrue((Path(temp) / "data/guides/test-answer.json").exists())
            args.id = "another-answer"
            args.responds_to = "missing"
            with self.assertRaisesRegex(records.Invalid, "prior finding"):
                atlas.draft(self.base, args)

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
    def test_control_codes_are_removed_from_cli_output(self):
        self.assertEqual(atlas.printable("Title\x1b[31m\n\x00text"), "Title[31mtext")

    def test_outside_text_is_not_syndicated_even_with_a_label(self):
        items = [
            {"labels": [{"name": "atlas-ready"}], "user": {"login": "other"}, "number": 7},
            {"labels": [], "user": None, "pull_request": {}, "number": 8},
        ]
        with patch("tools.github.pages", return_value=items):
            self.assertEqual(list(github.open_work()), [])
            self.assertEqual(github.tasks(), [])

    def test_external_pr_numbers_only(self):
        row = dict(number=8, pull_request={}, state="open", updated_at="", body="Refs #7\ntext")
        with patch("tools.github.pages", return_value=[row]):
            (hint,) = github.open_work()
        self.assertEqual(hint["mentions"], [7])
        self.assertNotIn("body", hint)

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
            (root / "data/guides/test-fixture-hundred.json").write_text(json.dumps(guide_sample()))
            git("add", "data")
            git("commit", "-qm", "valid")
            self.assertIn("issue #1", changes.check_change("HEAD^", "HEAD", root=root))
            self.assertEqual(changes.tree("HEAD", root), records.load(root))
            new.write_text('{"id":"oops"')
            git("commit", "-qam", "malformed json")
            with self.assertRaisesRegex(records.Invalid, "test-fixture-hundred.json: invalid JSON"):
                changes.tree("HEAD", root)
            new.write_text(json.dumps(sample()))
            (root / "new-code.py").write_text("raise Exception('This file must never run')")
            git("add", ".")
            git("commit", "-qm", "mixed submission")
            with self.assertRaisesRegex(records.Invalid, "separate"):
                changes.check_change("HEAD~3", "HEAD", root=root)
            new.unlink()
            new.symlink_to("ten-rows.json")
            git("add", "data")
            git("commit", "-qm", "symlink")
            with self.assertRaisesRegex(records.Invalid, "mode"):
                changes.tree("HEAD", root=root)
