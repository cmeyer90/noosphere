"""The model must receive the complete UTF-8 file written by the serializer."""

import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from review import judge


class ModelInput(unittest.TestCase):
    def test_round_trip_multiline_json(self):
        data = {"sample": 'First line\nA "citation" and a literal \\n in café.'}

        def inspect(args, **kwargs):
            self.assertIn("--no-escape", args)
            filename = Path(args[args.index("--binary-file") + 1])
            raw = filename.read_bytes()
            self.assertTrue(raw.endswith(b"\n"))
            self.assertIn(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode(), raw)
            return SimpleNamespace(returncode=0, stdout=b"BOUNDED")

        with patch.object(judge.subprocess, "run", side_effect=inspect):
            result = judge.infer(
                Path("engine"), Path("weights"), judge.LIMITS, judge.PRECISION, data
            )
            self.assertEqual(result, "BOUNDED")
