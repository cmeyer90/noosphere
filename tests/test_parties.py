"""Role assignment checks use only the retrieved prose and the two conclusions."""

import unittest

from review import feedback, judge, parties, policy

SOURCE = "The catalogue explains how individuals loaning money are to be protected."
CLAIM = "The text concerns the protection of lenders."
ANSWER = "The passage describes how to protect people who lend money."


def review(claim=CLAIM, answer=ANSWER, source=SOURCE, extra="", kind="finding"):
    change = {
        "type": kind,
        "finding": {"claim": claim, "method": "Compare terms.", "limits": "One entry."},
        "reader_guide": {"answer": answer},
        "question": {"text": "Which party is protected?"},
        "field_standard": "Read the original.",
    }
    packet = {"submission": change, "references": [{}], "metadata": {}}
    rows = [{"reference": 1, "passages": [source], "additional_context": extra}]
    return judge.review(packet, rows, lambda p, labels, data: next(iter(labels)))


class Parties(unittest.TestCase):
    def test_check_both_texts_even_with_positive_model_labels(self):
        for kind in ("finding", "guide"):
            passed, report = review(kind=kind)
            self.assertTrue(passed)
            self.assertIn("Counterevidence", report)
            for claim, answer in [
                (CLAIM.replace("lenders", "borrowers"), ANSWER),
                (CLAIM, ANSWER.replace("lend", "borrow")),
                ("The law protects borrowers.", "Borrowers are protected."),
            ]:
                with self.assertRaises(policy.Hold) as error:
                    review(claim, answer, kind=kind)
                self.assertEqual(str(error.exception), parties.CONFLICT)

    def test_direction_and_relation(self):
        for claim, source in [
            ("The buyer is protected.", "The code protects a seller."),
            ("The debtor's rights matter.", "The rights of the creditor are listed."),
            ("Tenant duties include repairs.", "The landlord’s obligations are listed."),
            ("The rights of employees.", "The book discusses employers’ rights."),
            ("People who lend money are protected.", "The law protects borrowers."),
            ("Protection of a borrower matters.", "The rule protects a lender."),
            ("The duty of the seller applies.", "The buyer’s duty applies."),
        ]:
            for a, b in [(claim, source), (source, claim)]:
                with self.subTest(claim=a), self.assertRaises(policy.Hold):
                    review(a, "Read the passage.", "Background.", b)

    def test_ambiguous_or_unrelated_text_keeps_existing_review(self):
        for claim in [
            "The borrower is mentioned.",
            "The rights of borrowers are discussed.",
            "The protection of the borrower’s property matters.",
            "No borrower is protected.",
            "Does this rule protect a borrower?",
            "The borrower and lender are protected.",
            "The law protects borrowers and lenders.",
            "People borrowing books are protected.",
            "The pledge protects sellers.",
            "A nonborrower is protected.",
            "Non-borrowers are protected.",
            "The rule protects borrower data.",
            "The rule protects borrower applications.",
            "The rule protects borrower matters.",
            "The protection of a borrower’s property matters.",
            "The rule once protected borrowers.",
            "It is false that the rule protects borrowers.",
            "The borrower protection clause was rejected.",
        ]:
            with self.subTest(claim=claim):
                self.assertTrue(review(claim)[0])
        self.assertTrue(review(extra="The law protects borrowers.")[0])
        self.assertTrue(review(source="The law does not protect borrowers.")[0])

    def test_mention_is_not_a_relationship(self):
        for source in [
            "A tenant rights group met this morning.",
            "The author described the rights of tenant associations.",
            "The landlord and tenant have duties.",
            "The editor discusses possible obligations.",
        ]:
            self.assertTrue(review("The landlord’s rights apply.", "See text.", source)[0])

    def test_feedback_uses_only_the_fixed_message(self):
        report = "## Automated review incomplete\n\n" + parties.CONFLICT + "\n"
        self.assertEqual(list(feedback.codes(report)), ["PARTY"])
        self.assertFalse(list(feedback.codes("Untrusted " + parties.CONFLICT)))
        self.assertIn("guide.answer", feedback.problems("PARTY")[0]["action"])
