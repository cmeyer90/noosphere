"""Only the reviewed PMC version and content are eligible as evidence."""

import json
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
from unittest.mock import call, patch

from review import evidence, policy

URL = "https://pmc.ncbi.nlm.nih.gov/articles/PMC42/"
BASE = "https://pmc-oa-opendata.s3.amazonaws.com/PMC42.2/PMC42.2"
DATA = b"PMCID: PMC42\nArticle version: 2\nDOI: 10.1000/test\n" + b"Trial <label> & scope. " * 12
META = {
    "pmcid": "PMC42",
    "version": 2,
    "doi": "10.1000/test",
    "is_pmc_openaccess": True,
    "is_retracted": False,
    "is_manuscript": False,
    "license_code": "CC BY",
    "text_url": "https://example.org/other",
}


def response(item):
    return b"200 binary/octet-stream", json.dumps(item).encode()


class PinnedArticle(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "review").mkdir()
        (root / "review/access.json").write_text("{}")
        self.copies = root / "review/pmc.json"
        self.pin(DATA)
        patcher = patch.object(evidence, "ROOT", root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def pin(self, content):
        copy = {"doi": META["doi"], "version": 2, "sha256": sha256(content).hexdigest()}
        self.copies.write_text(json.dumps({"PMC42": copy}))

    @patch.object(evidence, "_read")
    def test_exact_registered_article_and_fixed_origin(self, read):
        for url in [URL, URL + "?extra=1", URL.replace(".gov", ".gov.example.org")]:
            with self.assertRaises(policy.Hold):
                evidence.fetch(url, set() if url == URL else {URL})
        read.assert_not_called()
        read.side_effect = [response(META), (b"200 binary/octet-stream", DATA)]
        raw = evidence.fetch(URL + "#results", {URL})
        self.assertIn("Trial <label> & scope.", evidence.readable(raw, {"url": URL}))
        self.assertEqual(
            read.call_args_list,
            [call(BASE + ".json", 256 * 1024), call(BASE + ".txt", evidence.LIMIT)],
        )

    @patch.object(evidence, "_read")
    def test_unknown_status_retraction_or_changed_identity_holds(self, read):
        for change in [
            {"version": 1},
            {"pmcid": "PMC422"},
            {"doi": "10.1000/other"},
            {"is_retracted": True},
            {"is_pmc_openaccess": False},
            {"license_code": "unknown"},
            {"is_manuscript": True},
        ]:
            for key in change:
                missing = {k: v for k, v in META.items() if k != key}
                for value in [META | change, missing]:
                    read.reset_mock()
                    read.return_value = response(value)
                    with self.assertRaises(policy.Hold):
                        evidence.fetch(URL, {URL})
                    read.assert_called_once()

    @patch.object(evidence, "_read")
    def test_redirect_drift_or_wrong_text_holds_without_fallback(self, read):
        for kind, data in [
            (b"302 text/plain", DATA),
            (b"200 text/html", DATA),
            (b"200 text/plain", DATA + b"changed"),
            (b"200 text/plain", DATA.replace(b"PMC42", b"PMC99")),
        ]:
            if b"PMC99" in data:
                self.pin(data)
            read.reset_mock()
            read.side_effect = [response(META), (kind, data)]
            with self.assertRaises(policy.Hold):
                evidence.fetch(URL, {URL})
            self.assertEqual(read.call_count, 2)
