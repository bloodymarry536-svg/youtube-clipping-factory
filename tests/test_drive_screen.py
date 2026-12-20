"""Non-blind screening on ordered Drive samples. No production imports."""
import json
from pathlib import Path
import unittest

from app.niche.external_broll_review import screen_candidates


def run_screen():
    root = Path(__file__).parent
    data = json.loads((root / "drive_screen.json").read_text())
    stories = json.loads((root / "external_broll_pilot_fixture.json").read_text())["stories"]
    beats = [b for story in stories for b in story["beats"]]
    assert len(beats) == len(data["requirements"]) == 20
    results = []
    for i, beat in enumerate(beats):
        row = screen_candidates(beat, data["requirements"][i], data["observations"])
        if i < len(data["baseline"]):
            row["baseline_in_review"] = data["baseline"][i] in row["review"]
        results.append(row)
    return results


class DriveScreenTests(unittest.TestCase):
    def test_limo_unrelated_shots(self):
        rows = run_screen()[12:16]
        self.assertEqual(len(rows), 4)
        for row in rows:
            self.assertFalse(row["baseline_in_review"])
            self.assertEqual(row["status"], "hold")

    def test_reveal_and_missing_rescue(self):
        rows = run_screen()
        self.assertTrue(rows[3]["baseline_in_review"])
        self.assertEqual(rows[18]["status"], "hold")
        self.assertFalse(rows[2]["baseline_in_review"])

    def test_filename_is_insufficient(self):
        beat = dict(subject="car", action="races", setting="arena")
        row = screen_candidates(beat, ["car", "arena"], {"arena_car.mp4": ["car"]})
        self.assertEqual(row["keyword"], "arena_car.mp4")
        self.assertEqual(row["review"], [])
        with self.assertRaises(ValueError):
            screen_candidates(beat, [], {})


if __name__ == "__main__":
    unittest.main()
