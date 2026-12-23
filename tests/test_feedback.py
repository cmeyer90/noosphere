"""Only known review categories can reach the reporting job."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from review import feedback, judge, notice, policy, proposal_notice, queue, raters
from tests.test_leads import example
from tests.test_notice import BASE, BOT
from tools import github


class Feedback(unittest.TestCase):
    def test_source_holds(self):
        packet = example("untrusted") | {"leads": ["one", "two"]}
        for first in ("UNRELATED", "RELEVANT"):
            labels = ["SAFE", "TESTABLE", "QUESTION", "SAFE", first, "UNSURE"]
            ok, report = judge.review(packet, [], Mock(side_effect=labels))
            self.assertFalse(ok)
            codes = ["SOURCE_2_RELEVANCE.UNSURE"]
            if first == "UNRELATED":
                codes.insert(0, "SOURCE_1_RELEVANCE.UNRELATED")
            self.assertEqual(list(feedback.codes(report)), codes)
            self.assertEqual(len(list(feedback.concerns(report))), len(codes))

    def test_proposal_note(self):
        packet = example("untrusted")
        digest = queue.fingerprint(7, packet, BASE)
        comments = [{"user": BOT | {"id": 1}, "body": proposal_notice.MARK}]
        routes = {"issues/7/comments?per_page=100&page=1": comments, "commits/main": {"sha": BASE}}

        def send(result="failure", keys="SOURCE_2_RELEVANCE.UNSURE"):
            with (
                patch.object(github, "request", side_effect=routes.__getitem__),
                patch.object(queue, "read_proposal", return_value=({}, packet)),
                patch.object(notice, "request") as write,
            ):
                write.side_effect = lambda *args: {"user": BOT, "id": 8, **args[2]}
                proposal_notice.notify(7, 12, BASE, digest, result, keys)
                return write

        send("success").assert_not_called()
        method, path, data = send().call_args.args
        self.assertEqual((method, path), ("POST", "issues/7/comments"))
        self.assertIn("Source 2 relevance", data["body"])
        self.assertNotIn("untrusted", data["body"])
        comments.append({"user": BOT, "id": 8, **data})
        send().assert_not_called()
        self.assertNotIn("@person", send(keys="@person").call_args.args[2]["body"])
        method, path, data = send("success").call_args.args
        self.assertEqual((method, path), ("PATCH", "issues/comments/8"))
        self.assertIn("passed screening", data["body"])
        packet["metadata"]["title"] = "edited"
        send("success").assert_not_called()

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
                self.assertRegex(key, r"^[A-Z][A-Z0-9_]*\.[A-Z_]+$")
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
