"""Offline contract tests: no API, storage, rendering or publishing."""
import json
import unittest

from app.niche.v3_story_profile import (
    DISCLOSURE, PROFILE, build_prompt, parse_draft, review_timing,
)


def draft():
    # Synthetic fixture text tests the contract only, not story quality.
    return {
        "title": "The Lost Delivery Ticket", "genre": "mystery",
        "premise": "An NPC finds a delivery ticket that belongs to someone else.",
        "protagonist": "A courier", "goal": "Return the ticket before closing",
        "beats": [
            f"Beat {i}: The courier checks a new location and notices a different clue. "
            "A choice changes the delivery, and the courier asks for help from a friend. "
            "The clue has a consequence for the next decision."
            for i in range(1, 8)
        ],
    }


class V3StoryProfileTests(unittest.TestCase):
    def test_flexible_prompt_and_disclosure(self):
        prompt = build_prompt()
        self.assertIn("120–165-second", prompt)
        self.assertIn("flexible guidance", prompt)
        self.assertNotIn("Exactly four declarative", prompt)
        item = parse_draft(json.dumps(draft()))
        self.assertEqual(len(item.beats), 7)
        report = item.review_report()
        self.assertEqual(report["profile"], PROFILE)
        self.assertEqual(report["disclosure"], DISCLOSURE)
        self.assertEqual(report["packaging_title"], "GTA Fiction: The Lost Delivery Ticket")
        self.assertEqual(report["editorial_review"], "pending")
        self.assertEqual(report["originality_review"], "pending")
        self.assertFalse(report["publication_eligible"])

    def test_word_and_beat_targets_advisory(self):
        data = draft()
        data["beats"] = data["beats"][:5]
        report = parse_draft(json.dumps(data)).review_report()
        self.assertFalse(report["beat_count_guidance_met"])
        self.assertFalse(report["word_count_guidance_met"])

    def test_legacy_opening_rejected(self):
        data = draft()
        data["beats"][0] = "In this fictional GTA story, " + data["beats"][0]
        with self.assertRaises(ValueError):
            parse_draft(json.dumps(data))

    def test_micro_story_and_duplicates_rejected(self):
        data = draft()
        data["beats"] = ["A clue.", "A chase.", "An ending."]
        with self.assertRaises(ValueError):
            parse_draft(json.dumps(data))
        data = draft()
        data["beats"][1] = data["beats"][0]
        with self.assertRaises(ValueError):
            parse_draft(json.dumps(data))

    def test_untrusted_extra_fields_and_invalid_shape_rejected(self):
        for extra in ("publish", "score", "footage_verified"):
            data = draft()
            data[extra] = True
            with self.assertRaises(ValueError):
                parse_draft(json.dumps(data))
        with self.assertRaises(ValueError):
            parse_draft('{"title":"A title","title":"Another title"}')
        with self.assertRaises(ValueError):
            parse_draft("not JSON")

    def test_actual_narration_plus_full_cta(self):
        self.assertEqual(review_timing(117, 3)["status"], "within_target")
        self.assertEqual(review_timing(162, 3)["status"], "within_target")
        self.assertEqual(review_timing(116.9, 3)["status"], "revise_short")
        too_long = review_timing(163, 3)
        self.assertEqual(too_long["status"], "revise_long")
        self.assertFalse(too_long["retime_allowed"])
        self.assertFalse(too_long["publication_eligible"])
        self.assertEqual(too_long["total_seconds"], 166)

    def test_invalid_durations_hold(self):
        for narration, cta in [(float("nan"), 3), (120, 0), (120, 9), (True, 3), (-1, 3)]:
            with self.assertRaises(ValueError):
                review_timing(narration, cta)
