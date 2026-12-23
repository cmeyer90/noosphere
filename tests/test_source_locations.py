import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

import atlas
from tools import records, references
from tools.brief import brief


class Locations(unittest.TestCase):
    def setUp(self):
        self.data = records.load()
        self.sky = self.data["findings"]["timbuktu-seasons"]
        self.law = self.data["findings"]["timbuktu-commercial-verse"]

    def sources(self, finding, registrations=()):
        task = dict(
            number=42,
            user={"login": "cmeyer90"},
            state="open",
            labels=[{"name": "atlas-ready"}],
            comments=0,
            locked=False,
            assignees=[],
            body=f"### Question ID\n\n{finding['question']}\n\n### Finding ID\n\n{finding['id']}",
        )
        result = brief(self.data, [task], issue=42, registrations=registrations)
        return result["reading"]["starting_sources"]

    def test_recheck_starts_at_the_right_object_on_a_shared_page(self):
        self.assertEqual(self.sky["sources"][0]["url"], self.law["sources"][0]["url"])
        for first, other in ((self.sky, self.law), (self.law, self.sky)):
            with self.subTest(first["id"]):
                sources = self.sources(first)
                self.assertEqual(sources[0], first["sources"][0])
                self.assertIn(other["sources"][0], sources)

    def test_issue_and_guide_locations_survive_without_repeating_a_passage(self):
        ref = self.sky["sources"][0]
        issued = dict(ref, locator="A task-specific location")
        extra = dict(ref, locator="A reader guide location")
        self.data["guides"][self.sky["id"]]["sources"] = [extra, ref]
        registrations = [
            dict(task=42, source=issued),
            dict(task=43, source=dict(ref, locator="Other")),
        ]
        sources = self.sources(self.sky, registrations)
        self.assertEqual(sources[:3], [issued, ref, extra])
        self.assertEqual(sources.count(ref), 1)
        self.assertNotIn(registrations[1]["source"], sources)

    def test_search_each_locator_without_adding_registry_addresses(self):
        addresses, _, _ = references.library(self.data)
        locations = references.locations(self.data)
        self.assertEqual({x["url"].partition("#")[0] for x in locations}, set(addresses))
        for query in ("Structure of the Heavens", "Laws of Commerce in Verse"):
            output = StringIO()
            with patch("sys.argv", ["atlas.py", "sources", query]), redirect_stdout(output):
                atlas.main()
            self.assertIn(self.sky["sources"][0]["url"], output.getvalue())
            self.assertIn(query, output.getvalue())
