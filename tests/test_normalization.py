import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from review import evidence, judge, policy
from tests.test_review import META, raw
from tools import records

CHECK = dict(
    operation="unicode-normalization",
    input="U+0043 U+0327",
    result=dict(NFC="U+00C7", NFD="U+0043 U+0327"),
)
RAW = b"""# NormalizationTest-18.0.0.txt
# source; NFC; NFD; NFKC; NFKD
00C7;00C7;0043 0327;00C7;0043 0327;
# Example test vectors for Unicode normalization.
"""


class Normalization(unittest.TestCase):
    def test_recompute(self):
        for text in ["U+0041", "U+110000", "U+D800", "U+000C7", "U+0000", "x", None]:
            with self.assertRaises(records.Invalid):
                records.calculation(CHECK | dict(input=text))
        with self.assertRaises(records.Invalid):
            records.calculation(CHECK | dict(result=dict(NFC="U+0043 U+0327", NFD="U+00C7")))
        self.assertIn("NFC gives U+00C7", records.calculation(CHECK))

    def test_line(self):
        for body, locator in [
            (RAW, "line 4"),
            (RAW.replace(b"00C7;", b"0041;", 1), "line 3"),
            (RAW, "no line"),
            (RAW.replace(b"18.0", b"17.0"), "line 3"),
            (RAW.replace(b"0043", b"0044"), "line 3"),
        ]:
            with self.assertRaises(policy.Hold):
                evidence.normalization_row(body, "18.0.0", locator, CHECK)

    def test_source_required(self):
        data = records.load()
        key = "cedilla-normalization"
        f = data["findings"].pop(key)
        g = data["guides"].pop(key)
        ref = next(r for r in f["sources"] if r["url"].endswith("NormalizationTest.txt"))
        f.update(
            check=CHECK, claim=records.normalization(CHECK), sources=[ref | dict(locator="line 3")]
        )
        files = {f"data/findings/{key}.json": raw(f), f"data/guides/{key}.json": raw(g)}
        meta = META | dict(description="Closes #4")
        with self.assertRaises(records.Invalid):
            policy.package(data, files, meta)
        files[f"data/guides/{key}.json"] = raw(g | dict(answer=f["claim"]))
        packet = policy.package(data, files, meta)
        with TemporaryDirectory() as root:
            Path(root, "source-1").write_bytes(RAW)
            rows = evidence.excerpts(packet, Path(root))
        checks = {title: data for title, _, _, data in judge.questions(packet, rows)}
        self.assertIn(
            "NFD gives U+0043 U+0327", checks["Counterevidence"]["independent_calculation"]
        )
        del rows[0]["normalization"]
        with self.assertRaises(policy.Hold):
            list(judge.questions(packet, rows))
