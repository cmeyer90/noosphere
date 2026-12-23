import json
import unittest
from contextlib import redirect_stdout
from io import BytesIO, StringIO
from unittest.mock import patch
from zipfile import ZipFile

import atlas
from tools import changes, github, records, references


class SourceValidation(unittest.TestCase):
    def setUp(self):
        self.data = records.load()
        self.path = "sources/series-law.json"
        self.paths = {self.path: "A"}
        self.issue = dict(
            state="open",
            user=dict(login=github.OWNER),
            labels=[dict(name="atlas-ready")],
            body="### Question ID\n\ntriangular-numbers/hundred",
        )
        self.source = dict(
            author="Example", title="A series", url="https://example.org/series", locator="Page 12"
        )
        archive = BytesIO()
        with ZipFile(archive, "w") as files:
            for path in (records.ROOT / "sources").glob("*.json"):
                files.write(path, "sources/" + path.name)
            files.write(records.ROOT / "review/access.json", "review/access.json")
        self.archive = archive.getvalue()

    def preview(self, online=True, head=None, mode="100644"):
        raw = json.dumps(dict(task=41, source=self.source)).encode()

        def git(command, *args):
            if command == "archive":
                self.assertIn("FETCH_HEAD", args)
                return self.archive
            if command == "ls-tree":
                self.assertIn(head, args)
                return f"{mode} blob 123 {len(raw)}\t{self.path}\n".encode()
            self.assertEqual((command, *args), ("cat-file", "blob", "123"))
            return raw

        with (
            patch.object(changes, "diff", return_value=self.paths),
            patch.object(changes, "tree", return_value=self.data),
            patch.object(changes, "revision", side_effect=lambda ref, root: ref),
            patch.object(changes, "git", side_effect=git),
            patch.object(github, "request", return_value=self.issue) as request,
            patch.object(atlas, "ROOT") as root,
            redirect_stdout(StringIO()) as output,
        ):
            self.request = request
            path = root.__truediv__.return_value
            path.is_symlink.return_value = path.parent.is_symlink.return_value = False
            path.stat.return_value.st_mode = 0o100600
            path.stat.return_value.st_size = len(raw)
            path.read_bytes.return_value = raw
            atlas.preflight(None if head else self.data, "FETCH_HEAD", head, online)
            if head:
                path.read_bytes.assert_not_called()
            return output.getvalue()

    def test_new_source_and_task(self):
        self.assertIn("--github", self.preview(online=False))
        self.request.assert_not_called()
        for head in (None, "HEAD"):
            output = self.preview(head=head)
            self.assertIn("Matched #41 to triangular-numbers/hundred", output)
            self.assertIn("Use Refs #41", output)
            self.assertNotIn("Maintenance change", output)
            self.request.assert_called_once_with("issues/41")

    def test_rejects_unavailable_issue_or_unknown_question(self):
        for change in [dict(state="closed"), dict(body=""), dict(user=dict(login="other"))]:
            row = self.issue
            self.issue = row | change
            with self.assertRaises(records.Invalid):
                self.preview()
            self.issue = row

    def test_every_part_of_base_registry_counts(self):
        _, registrations, copies = references.library(self.data)
        for url in [
            self.data["findings"]["ten-rows"]["sources"][0]["url"],
            registrations[0]["source"]["url"],
            next(iter(copies.values())),
        ]:
            self.source["url"] = url.partition("#")[0] + "#page=2"
            with self.assertRaisesRegex(records.Invalid, "already registered"):
                self.preview()
            self.request.assert_not_called()

    def test_file_and_url_rules_precede_online_lookup(self):
        with self.assertRaisesRegex(ValueError, "executable"):
            self.preview(head="HEAD", mode="100755")
        self.source["url"] += "?utm_source=campaign"
        with self.assertRaisesRegex(ValueError, "Unregistered reference"):
            self.preview()
        self.request.assert_not_called()
