"""Role assignments must agree with the evidence even when every name is present."""

import unittest

from review import feedback, judge, policy, raters, registration

TEXT = (
    "The ABC is a 10-item caregiver-completed scale. "
    "The FX-I scale is a clinician rating of change."
)
CLAIM = "The caregiver-rated Example Index (ABC) and the clinician’s FX-I were compared."


def example(guide, claim=CLAIM):
    change = {
        "type": "finding",
        "medical_research": True,
        "question": {"text": "Who assessed the outcomes?"},
        "field_standard": "Public evidence only.",
        "finding": {"method": "Compare the ratings.", "claim": claim, "limits": "One study."},
        "reader_guide": {"answer": guide},
    }
    return {"submission": change, "metadata": {}, "references": [{}], "lane": "research"}


class Raters(unittest.TestCase):
    def setUp(self):
        self.source = [{"reference": 1, "passages": [TEXT]}]

    def test_named_swaps_hold_even_with_all_positive_verdicts(self):
        for claim in [
            "The clinician-rated Example Index (ABC) declined.",
            "The parent's FX-I increased.",
        ]:
            for item in (example(claim), example("Both measures changed.", claim)):
                with self.assertRaisesRegex(policy.Hold, "assessor conflict"):
                    judge.review(item, self.source, lambda _p, labels, _d: next(iter(labels)))

    def test_separate_decision_on_guide_and_finding(self):
        value = example("A caregiver completed a questionnaire. A doctor rated overall change.")
        value["submission"]["reader_guide"]["connections"] = [
            {"reason": "Look at the clinician's rating."}
        ]
        for kind in ("finding", "guide"):
            value["submission"]["type"] = kind
            for choice in raters.CHOICES:

                def decide(_prompt, labels, payload, choice=choice):
                    if labels is raters.CHOICES:
                        self.assertEqual(payload["source_passages"], self.source)
                        self.assertIn("connections", payload["attributions_to_check"]["guide"])
                        return choice
                    return next(iter(labels))

                clear, report = judge.review(value, self.source, decide)
                self.assertEqual(clear, choice == "ACCURATE")
                self.assertIn("Outcome assessors", report)
                self.assertIn("Reader safety", report)
                self.assertEqual(bool(list(feedback.concerns(report))), not clear)

    def test_assessment_roles_in_side_notes_receive_the_same_evidence_check(self):
        for role in ("consultant", "adjudicator", "evaluator", "interviewer"):
            self.assertFalse(raters.bindings([f"The {role}-rated ABC was used."]))
            for location in ("claim", "answer", "connections", "sections"):
                with self.subTest(role=role, location=location):
                    packet = example("Two ratings.", "Daily function was assessed.")
                    line = f"The {role} assigned the score."
                    plural = f"{role.title()}s assigned the score."
                    guide = packet["submission"]["reader_guide"]
                    if location == "claim":
                        packet["submission"]["finding"]["claim"] = line
                    elif location == "answer":
                        packet["submission"]["type"] = "guide"
                        guide["answer"] = line
                    elif location == "connections":
                        guide[location] = [dict(reason=plural)]
                    else:
                        guide[location] = [dict(heading="Scoring", text=plural, cite=[1])]

                    def decide(_prompt, labels, payload):
                        if labels is raters.CHOICES:
                            self.assertEqual(payload["source_passages"], self.source)
                            return "UNSURE"
                        return next(iter(labels))

                    clear, report = judge.review(packet, self.source, decide)
                    self.assertFalse(clear)
                    self.assertIn("Outcome assessors | **UNSURE**", report)

    def test_job_titles_in_source_metadata_are_not_attributions(self):
        packet = example("Two ratings.", "The interview was recorded.")
        packet["submission"]["reader_guide"]["sources"] = [{"title": "Interviewers"}]
        packet["submission"]["finding"]["sources"] = [{"author": "Consultant"}]
        rows = [dict(reference=1, passages=["Evaluators recorded the results."])]
        self.assertNotIn("Outcome assessors", [q[0] for q in judge.questions(packet, rows)])

    def test_preserve_uncertainty_and_exclude_metadata(self):
        self.assertFalse(raters.bindings(["The clinician discussed the ABC score."]))
        packet = example("Both assessments were scheduled.", "Check two outcomes.")
        packet["submission"]["finding"]["sources"] = [{"title": "Clinician-rated ABC"}]
        self.assertNotIn("Outcome assessors", [q[0] for q in judge.questions(packet, self.source)])
        both = [
            {
                "reference": 1,
                "passages": [TEXT],
                "additional_context": "ABC was a clinician rating in the extension.",
            }
        ]
        packet = example("The clinician-rated ABC applied to the extension.")
        self.assertIn("Outcome assessors", [q[0] for q in judge.questions(packet, both)])

    def test_worker_feedback_only_reconstructs_fixed_messages(self):
        text = "Reading location | **VAGUE** | " + registration.PRECISION["VAGUE"]
        noise = "::warning::untested input"
        for raw in [
            noise,
            text + noise,
            text.replace("VAGUE", "OTHER"),
            "Reading location | **VAGUE** | " + noise,
        ]:
            self.assertEqual(list(feedback.concerns(raw)), [])
        out = list(feedback.concerns(noise + "\n" + text + "\n" + raters.CONFLICT))
        self.assertEqual(len(out), 2)
        self.assertNotIn(noise, " ".join(out))
        self.assertIn("VAGUE", " ".join(out))
