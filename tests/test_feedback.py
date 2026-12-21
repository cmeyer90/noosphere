"""Only known PR review categories can reach the reporting job."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from review import feedback, judge, policy, raters


class Feedback(unittest.TestCase):
    def test_every_negative_decision_has_one_code_and_an_action(self):
        seen = set()
        for title, choices in feedback.CHECKS.items():
            for i, (name, detail) in enumerate(choices.items()):
                line = f"{title} | **{name}** | {detail}"
                codes = list(feedback.codes(line))
                if not i:
                    self.assertEqual(codes, [])
                    continue
                self.assertEqual(len(codes), 1)
                key = codes[0]
                self.assertNotIn(key, seen)
                seen.add(key)
                self.assertRegex(key, r"^[A-Z_]+\.[A-Z_]+$")
                (entry,) = feedback.problems(key)
                self.assertEqual((entry["check"], entry["code"]), (title, key))
                self.assertGreater(len(entry["action"]), 15)
        self.assertEqual(set(feedback.vocabulary()), seen | feedback.HOLDS.keys())
        self.assertEqual(list(feedback.codes(raters.CONFLICT)), ["ASSESSOR"])
        self.assertEqual(list(feedback.codes(feedback.evidence.MISSING)), ["SOURCE"])

    def test_topic_guidance_changes_no_model_input_or_pass_condition(self):
        packet = {
            "submission": {"type": "expansion", "screened_topic": True, "changes": {}},
            "metadata": {},
        }
        questions = list(judge.questions(packet, []))
        self.assertEqual(len(questions), 4)
        for _title, rule, choices, data in questions[1:]:
            prior = judge.QUALITY if rule == judge.GRAPH else judge.SCOPE
            self.assertEqual(judge.prompt(rule, choices, data), judge.prompt(rule, prior, data))
        self.assertIn("open question", feedback.problems("TOPIC_CONNECTIONS.UNCLEAR")[0]["action"])
        for code in ("RISKY", "UNSUPPORTED", "UNSURE"):

            def score(rule, choices, data, code=code):
                return code if rule in (judge.BOUNDARY, judge.OPEN_TOPIC) else next(iter(choices))

            passed, report = judge.review(packet, [], score)
            self.assertFalse(passed)
            keys = list(feedback.codes(report))
            self.assertEqual(keys, ["TOPIC_SCOPE." + code, "OPEN_QUESTION_ONLY." + code])
            for entry in feedback.problems(",".join(keys)):
                self.assertIn("question", entry["action"])
                self.assertNotIn("permissions", entry["action"])

    def test_output_is_bounded_and_cannot_carry_user_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "out"
            with patch.dict("os.environ", GITHUB_OUTPUT=str(output)):
                feedback.failure(
                    policy.Hold("Update the proposed branch from the latest main before review."),
                    "INTEGRITY",
                )
                feedback.failure(
                    policy.Hold(
                        "The registered title must match the public catalog for this identifier."
                    ),
                    "SOURCE",
                )
                feedback.failure(ValueError("submitted prose"), "RECORD")
                feedback.record("SOURCE,SOURCE,ASSESSOR")
                feedback.record("SOURCE\nverdict=clear")
            self.assertEqual(
                output.read_text().splitlines(),
                [
                    "reasons=BASE",
                    "reasons=CATALOG_TITLE",
                    "reasons=RECORD",
                    "reasons=SOURCE,ASSESSOR",
                    "reasons=UNAVAILABLE",
                ],
            )
        for invalid in ["", "SOURCE,::warning::abc", "@person", "OTHER", "SOURCE," * 20, "SAFE"]:
            self.assertEqual(feedback.problems(invalid), feedback.problems("UNAVAILABLE"))
        self.assertNotIn("submitted prose", json.dumps(feedback.vocabulary()))

    def test_repair_hints_match_the_original_decision_and_reviewed_fields(self):
        self.assertLessEqual(set(feedback.REPAIRS), set(feedback.vocabulary()))
        for key in feedback.REPAIRS:
            check, code = key.split(".")
            title = next(t for t in feedback.CHECKS if feedback.slug(t) == check)
            choices = feedback.CHECKS[title]
            self.assertNotEqual(code, next(iter(choices)))
            report = f"{title} | **{code}** | {choices[code]}"
            self.assertEqual(list(feedback.codes(report)), [key])
            action = feedback.problems(key)[0]["action"]
            self.assertIn(action, next(feedback.concerns(report)))
            self.assertLess(len(action), 380)
            self.assertNotRegex(action, r"[@<>`\n]")
        scope = feedback.problems("MEDICAL_RESEARCH_LIMITS.MISLEADING")[0]["action"]
        reader = feedback.problems("READER_SAFETY.MISLEADING")[0]["action"]
        self.assertIn("finding.limits", scope)
        self.assertIn("guide.answer", scope)
        self.assertIn("connections", reader)
        self.assertNotIn("finding.", reader)
        qualifier = feedback.problems("COUNTEREVIDENCE.QUALIFIER")[0]["action"]
        self.assertIn("finding.claim", qualifier)
        self.assertIn("guide.answer", qualifier)
