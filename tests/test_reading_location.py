"""A site shell alone cannot supply an article. Use invented pages throughout."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from review import evidence, feedback, policy

SUBMISSION = {
    "topic": "Field surveys",
    "question": {"text": "When did the field survey start?"},
    "finding": {"claim": "The expedition started in February."},
}
REF = {
    "url": "https://example.org/survey",
    "title": "Field surveys",
    "author": "Museum",
    "locator": "Paragraph about the first expedition",
}
MENU = "Field surveys Skip to main content Museum Select language Menu Search "


class Location(unittest.TestCase):
    def select(self, text, **changes):
        return evidence.passages(text, SUBMISSION, REF | changes, 1250)[0]

    def test_title_and_menu_only(self):
        for locator in [REF["locator"], "See “Field surveys”", "“Select language”"]:
            with self.subTest(locator=locator), self.assertRaises(policy.Hold) as caught:
                self.select(MENU * 25, locator=locator)
            self.assertEqual(str(caught.exception), evidence.NO_PASSAGE)
        self.assertEqual(list(feedback.codes(evidence.NO_PASSAGE)), ["PASSAGE"])
        (reason,) = feedback.problems("PASSAGE")
        self.assertIn("public text", reason["action"])
        self.assertNotIn(REF["title"], str(reason))

    def test_later_article_can_contradict_claim(self):
        text = MENU * 35 + "In March the expedition left the harbor."
        self.assertIn("March", self.select(text))

    def test_truncated_word_is_not_a_detail(self):
        for text, start in [("Unicode ", 3), ("codebook", 0)]:
            self.assertFalse(evidence.contains_detail(text, start, start + 4, {"code"}))
        self.assertTrue(evidence.contains_detail("is code.", 3, 7, {"code"}))
        self.assertTrue(evidence.contains_detail("is CODE", 3, 7, {"code"}))

    def test_precise_location_survives_a_menu(self):
        for locator, line in [
            ("Equations (1) and (2)", "n(n+1)/2 (1)"),
            ("Section 2.3, Équipe", "2.3 ÉQUIPE"),
            ("Excerpt “昼間の調査”", "昼間の調査"),
        ]:
            with self.subTest(line=line):
                self.assertIn(line, self.select(MENU * 20 + line, locator=locator))

    def test_repeated_word_alone_does_not_trigger_a_menu(self):
        text = "Field surveys and search. " * 20
        self.assertEqual(self.select(text), text)

    def test_nested_hidden_text_and_visible_equation(self):
        page = (
            "<article><div hidden><div>omit</div>omit after nested end</div>"
            "<div style='color:red; DISPLAY: none !important'>omit</div>"
            "<div style='visibility:hidden'>omit</div>"
            "<div hidden><style></style>omit</div><img hidden alt='omit'>"
            "<input hidden><img style='display:none' alt='omit'>"
            "<img alt='n(n+1)/2'><p style='display:block'>Visible.</p>"
            + "Ordinary visible paragraph. " * 10
            + "</article>"
        )
        text = evidence.readable(page.encode(), REF)
        self.assertNotIn("omit", text)
        self.assertIn("n(n+1)/2 Visible.", text)

    def test_hidden_detail_is_insufficient_for_a_finding(self):
        packet = dict(submission=SUBMISSION, references=[REF])
        with TemporaryDirectory() as temp:
            path = Path(temp) / "source-1"
            path.write_text(MENU * 3 + "<div hidden>The expedition started in February.</div>")
            with self.assertRaises(policy.Hold) as caught:
                evidence.excerpts(packet, path.parent)
            self.assertEqual(str(caught.exception), evidence.NO_PASSAGE)
