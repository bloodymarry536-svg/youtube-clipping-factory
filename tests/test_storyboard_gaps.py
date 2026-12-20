import json
import unittest
from pathlib import Path

from app.niche.external_broll_review import storyboard_gaps


class StoryboardTests(unittest.TestCase):
    def setUp(self):
        fixture = Path(__file__).with_name("external_broll_pilot_fixture.json")
        self.stories = json.loads(fixture.read_text(encoding="utf-8"))["stories"]
        self.story = self.stories[0]

    def test_unknown_coverage_cannot_trigger_search(self):
        for story in self.stories:
            gaps, pending = storyboard_gaps(story)
            self.assertFalse(gaps)
            self.assertTrue(pending)

    def test_expanded_beats_and_incomplete_inventory(self):
        beat = self.story["beats"][0]
        self.story["beats"] = [dict(beat, index=i, status="missing", critical=i != 2,
                                    seconds_measured=3.2) for i in range(1, 9)]
        self.assertFalse(storyboard_gaps(self.story)[0])
        gaps, pending = storyboard_gaps(self.story, inventory_complete=True)
        self.assertFalse(pending)
        self.assertEqual(len(gaps), 7)
        self.assertEqual(gaps[-1].key, self.story["id"] + ":8")
        self.assertEqual(gaps[-1].seconds, 3.2)

    def test_bad_evidence(self):
        beat = self.story["beats"][0]
        beat.update(status="missing", seconds_measured=float("nan"))
        self.assertFalse(storyboard_gaps(self.story, inventory_complete=True)[0])
        beat.update(status="covered", seconds_measured=3)
        self.assertIn(self.story["id"] + ":1", storyboard_gaps(self.story)[1])
        beat.update(index=2)
        with self.assertRaises(ValueError):
            storyboard_gaps(self.story)
