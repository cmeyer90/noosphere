import json
import sys
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from unittest.mock import patch

import atlas
from review.queue import ticket
from tests.reading_examples import before_expansion
from tools import changes, github


class ExpansionValidation(unittest.TestCase):
    def setUp(self):
        self.before = before_expansion()
        self.after = deepcopy(self.before)
        self.path = "data/topics/graph-theory.json"
        self.paths = {self.path: "M"}
        task = dict(
            kind="expansion",
            id="graph-theory/ends",
            field="mathematics",
            question="Which pairs of endpoints are possible for an open walk?",
            builds_on="graph-theory/open-walk",
        )
        topic = self.after["topics"]["graph-theory"]
        topic["questions"].append(
            dict(id=task["id"], text=task["question"], builds_on=task["builds_on"])
        )
        self.raw = json.dumps(topic).encode()
        packet = dict(submission=dict(task=task, specialist_review_required=False))
        row = ticket(18, packet, "1" * 40, 1)
        self.row = row | dict(
            user=dict(login="github-actions[bot]", id=41898282, type="Bot"),
            labels=[dict(name=x) for x in row["labels"]],
            state="open",
        )
        self.args = ("--base", "FETCH_HEAD", "--github", "--issue", "34")

    def preview(self, *args):
        tree = {"FETCH_HEAD": self.before, "HEAD": self.after}
        with (
            patch.object(sys, "argv", ["atlas.py", "validate", *args]),
            patch.object(atlas, "load", return_value=self.after),
            patch.object(atlas, "ROOT") as root,
            patch.object(changes, "revision", side_effect=lambda ref, root: ref),
            patch.object(changes, "diff", return_value=self.paths),
            patch.object(changes, "tree", side_effect=lambda ref, *a: tree[ref]),
            patch.object(changes, "git", return_value=self.raw) as git,
            patch.object(github, "request", return_value=self.row) as request,
            redirect_stdout(StringIO()) as output,
        ):
            self.request = request
            self.git = git
            self.read = root.__truediv__.return_value.read_bytes
            self.read.return_value = self.raw
            atlas.main()
            return output.getvalue()

    def test_matches_screened_question_before_commit(self):
        text = self.preview(*self.args)
        self.assertIn("Matched the screened question, field and parent.", text)
        self.assertIn("Validation passed", text)
        self.read.assert_called_once_with()
        self.request.assert_called_once_with("issues/34")

    def test_explicit_head_reads_committed_blob(self):
        self.assertIn("expansion #34", self.preview(*self.args, "--head", "HEAD"))
        self.git.assert_called_once_with("cat-file", "blob", "HEAD:" + self.path)
        self.read.assert_not_called()

    def test_no_implicit_scope_check(self):
        text = self.preview("--base", "FETCH_HEAD", "--github")
        self.assertIn("structure only", text)
        self.assertIn("--issue NUMBER", text)
        self.request.assert_not_called()

    def test_accepted_owner_scope_reports_only_the_paths(self):
        self.row.update(user=dict(login=github.OWNER), body=self.path)
        result = self.preview(*self.args)
        self.assertIn("approved file list", result)
        self.assertNotIn("screened question", result)
        self.row["labels"].append(dict(name="Hold"))
        with self.assertRaisesRegex(ValueError, "on hold"):
            self.preview(*self.args)

    def test_respects_the_exact_task(self):
        original = self.row["body"]
        for old, new, reason in [
            ("open walk?", "short walk?", "screened question"),
            ("mathematics", "philosophy", "screened question"),
            ("graph-theory/open-walk", "graph-theory/bridges", "screened question"),
            (self.path, "data/topics/another.json", "exact file list"),
        ]:
            self.row["body"] = original.replace(old, new)
            with self.subTest(change=old), self.assertRaisesRegex(ValueError, reason):
                self.preview(*self.args)
        self.row.update(body=original, state="closed")
        with self.assertRaisesRegex(ValueError, "open expansion"):
            self.preview(*self.args)

    def test_invalid_flags_and_unrelated_changes_fail_locally(self):
        for args in [
            ("--issue", "3"),
            ("--base", "HEAD", "--issue", "34"),
            (*self.args[:-1], "0"),
            (*self.args[:-1], "1000000000"),
        ]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.preview(*args)
            self.request.assert_not_called()
        self.paths = {"data/findings/example.json": "A"}
        with self.assertRaisesRegex(ValueError, "separate topic or field"):
            self.preview(*self.args)
        self.request.assert_not_called()
