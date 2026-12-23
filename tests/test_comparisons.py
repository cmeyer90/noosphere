"""One citation can explicitly require two separate passages from the same source."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from review import evidence, feedback, policy
from tests.test_reading_location import MENU, REF, SUBMISSION

LOCATOR = "Compare “First expedition” on page 3 with “Return journey” on page 4."
FIRST = "First expedition. The field survey started in February."
SECOND = "Return journey. The expedition came back in March."
GAP = "Notes about the weather. " * 140


def spans(text, locator=LOCATOR, budget=3250):
    return evidence.passages(text, SUBMISSION, REF | {"locator": locator}, budget)


class Comparisons(unittest.TestCase):
    def test_preserve_top_match_and_add_only_the_second_source_location(self):
        for text in [FIRST + GAP + SECOND, SECOND + GAP + FIRST]:
            for locator in [LOCATOR, 'Compare "return journey" with "First expedition".']:
                with self.subTest(locator=locator, beginning=text[:10]):
                    prior = spans(text, locator.replace("Compare", "See"))
                    self.assertEqual(len(prior), 1)
                    for budget in [1625, 2166, 3250, 6500]:
                        found = spans(text, locator, budget)
                        self.assertEqual(found[:1], prior)
                        self.assertEqual(len(found), 2)
                        self.assertLessEqual(sum(map(len, found)), budget)
                        self.assertTrue(all(part in text for part in found))
                        self.assertIn("February", " ".join(found))
                        self.assertIn("March", " ".join(found))

    def test_one_window_needs_no_extra_text(self):
        text = FIRST + " " + SECOND
        self.assertEqual(spans(text, budget=1083), [text])
        with self.assertRaisesRegex(policy.Hold, "evidence budget"):
            spans(FIRST + GAP + SECOND, budget=1250)

    def test_complete_and_unambiguous_matches(self):
        for text, locator in [
            (FIRST + GAP + SECOND, 'Compare "First expedition"'),
            (FIRST + GAP + SECOND, LOCATOR + " See “Notes”."),
            (FIRST + GAP + SECOND, 'Compare "First expedition" with "expedition".'),
            (FIRST + GAP + SECOND, "Compare “First expedition” with “First expedition”."),
            (FIRST + GAP + SECOND.replace("journey", "journeys"), LOCATOR),
            (FIRST + GAP + SECOND + " " + SECOND, LOCATOR),
            (FIRST + " Echo echo echo.", 'Compare "First expedition" with "Echo echo".'),
            (FIRST + GAP, LOCATOR),
            (MENU + FIRST, 'Compare "First expedition" with "Select language".'),
        ]:
            with self.subTest(locator=locator), self.assertRaises(policy.Hold) as caught:
                spans(text, locator)
            self.assertEqual(list(feedback.codes(str(caught.exception))), ["COMPARISON"])
            msg = list(feedback.concerns(str(caught.exception)))[0]
            self.assertIn("two short", msg)
            self.assertNotIn(locator, msg)

    def test_unicode_offsets_before_an_anchor_are_source_offsets(self):
        text = "Straße " * 500 + "Éclair du matin. " + GAP + FIRST
        result = spans(text, 'Compare "First expedition" with "éclair du matin".', 1625)
        self.assertIn("Éclair du matin.", " ".join(result))
        self.assertTrue(all(piece in text for piece in result))

    def test_excerpts_exclude_hidden_words_and_keep_independent_objections(self):
        packet = dict(
            submission=SUBMISSION | {"reader_guide": {"answer": "A field survey."}},
            references=[REF | {"locator": LOCATOR}],
        )
        with TemporaryDirectory() as temp:
            path = Path(temp) / "source-1"
            doc = FIRST + GAP + "However, field survey dates are uncertain." + GAP
            path.write_text(doc + "<span hidden>" + SECOND + "</span>")
            with self.assertRaisesRegex(policy.Hold, "comparison passages"):
                evidence.excerpts(packet, path.parent)
            path.write_text(doc + SECOND)
            (row,) = evidence.excerpts(packet, path.parent)
            self.assertEqual(len(row["passages"]), 2)
            self.assertIn("uncertain", row["additional_context"])
