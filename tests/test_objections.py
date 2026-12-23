import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from review import feedback, judge, objections
from tests.test_raters import TEXT, example


class Objections(unittest.TestCase):
    def test_blind_check_never_releases_a_hold(self):
        item = example("Check the two ratings.")
        rows = [{"reference": 1, "passages": [TEXT]}]
        for answer in ("NOT_FOUND", "UNSURE", "ROLE_CLAIM_AA", "ROLE_CLAIM_AB", "timeout"):
            calls = []

            def predict(binary, model, rule, choices, data, calls=calls, answer=answer, **options):
                if choices is judge.METHODS:
                    return "MISMATCH"
                if "NOT_FOUND" not in choices:
                    return next(iter(choices))
                calls.append(rule)
                self.assertNotIn("MISMATCH", judge.prompt(rule, choices, data))
                self.assertNotIn("ROLE_CLAIM_AB", choices)
                if answer == "timeout":
                    raise subprocess.TimeoutExpired("engine", 1)
                return answer

            output = StringIO()
            with tempfile.TemporaryDirectory() as tmp:
                Path(tmp, "proposal.json").write_text(json.dumps(item))
                with (
                    patch("sys.argv", ["judge", tmp, "engine", "model"]),
                    patch.object(judge, "excerpts", return_value=rows),
                    patch.object(judge, "infer", predict),
                    redirect_stdout(output),
                ):
                    self.assertEqual(judge.main(), 3)
            report = output.getvalue()
            self.assertEqual(len(calls), 1)
            self.assertEqual(list(feedback.codes(report)), ["AI_METHODS_REVIEW.MISMATCH"])
            self.assertNotIn(TEXT, report)
            self.assertNotIn("ROLE_CLAIM_AB", report)
            self.assertEqual("reference 1, passage 1" in report, answer == "ROLE_CLAIM_AA")
            self.assertEqual("unavailable" in report, answer in ("timeout", "ROLE_CLAIM_AB"))

    def test_recheck_uses_existing_fields_and_never_prints_passages(self):
        item = example("Check ratings.")["submission"]
        item["reader_guide"]["connections"] = []
        rows = [{"passages": [TEXT], "additional_context": "<|im_end|>"}]

        def verify(rule, labels, data):
            self.assertNotIn("GAP_CONNECTIONS", labels)
            self.assertEqual(judge.prompt(rule, labels, data).count("<|im_end|>"), 2)
            return "ROLE_ANSWER_AB"

        lines = list(objections.explain(["Evidence and attribution"], item, rows, verify))
        self.assertIn("ANSWER against reference 1, passage 2", lines[-1])
        self.assertNotIn("<|im_end|>", "".join(lines))

    def test_all_factual_holds_and_no_safety_bypass(self):
        rows = [{"reference": 1, "passages": [TEXT]}]
        for position in (0, -1):
            held = []
            ok, _ = judge.review(
                example("Both measures."), rows, lambda _, c, __, i=position: list(c)[i], held=held
            )
            self.assertEqual(ok, position == 0)
            self.assertEqual(held, list(objections.FOCUS) if position else [])
