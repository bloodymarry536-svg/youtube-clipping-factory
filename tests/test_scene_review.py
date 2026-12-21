"""Exercise the daily free batch and subject checks without a remote service."""
import hashlib
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from app.niche import free_video_review as video
from app.niche import scene_review as review


def row(beat, action):
    return dict(story_id="a"*24, beat=beat, review_required=True,
                reason="selector_hold_unverified", prompt="Show this visible action: " + action)


def similarities(hits):
    values = []
    for hit in hits:
        frame = [0.10]*len(review.LABELS)
        frame[0] = 0.29 if hit else 0.14
        frame[-1] = 0.20
        values.append(frame)
    return values


class BatchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.day = date(2026, 12, 21)
        self.batch("a tire", "the wheel", "a wrench", "a helicopter")

    def batch(self, *actions):
        rows = [row(i, action) for i, action in enumerate(actions, 1)]
        (self.root/"review-wan-1.json").write_text(json.dumps({"version": 1, "requests": rows}))

    @patch.object(video, "generate", return_value={"filename": "clip.mp4"})
    def test_two_distinct_prompts_once_across_slots(self, generate):
        for _ in range(3):
            video.stage(self.root, self.day, pair=True)
        self.assertEqual(generate.call_count, 2)
        first, second = generate.call_args_list
        self.assertNotEqual(video.direction(first.args[0]), video.direction(second.args[0]))
        self.assertEqual(second.args[1], first.args[1]/"second")

    @patch.object(video, "generate", return_value={"filename": "clip.mp4"})
    def test_same_description_never_submitted_twice(self, generate):
        self.batch("a tire", "a wheel")
        video.stage(self.root, self.day, pair=True)
        generate.assert_called_once()

    @patch.object(video, "submit", side_effect=RuntimeError("provider details"))
    def test_service_error_stops_batch(self, submit):
        msg = video.stage(self.root, self.day, pair=True)
        self.assertIn("skipped", msg)
        self.assertNotIn("provider details", msg)
        submit.assert_called_once()

    @patch.object(video, "verify", return_value=4.0)
    @patch.object(video, "submit", side_effect=[(b"first", 2), OSError("quota")])
    def test_second_failure_preserves_first_for_review(self, submit, verify):
        video.stage(self.root, self.day, pair=True)
        self.assertEqual(submit.call_count, 2)
        report = json.loads((self.root/"ltx"/"review.json").read_text())
        self.assertEqual((self.root/"ltx"/report["filename"]).read_bytes(), b"first")
        self.assertEqual(report["screening"]["status"], "hold_unchecked")
        self.assertFalse((self.root/"ltx"/"second"/"review.json").exists())


class SceneReviewTests(unittest.TestCase):
    subject = review.SUBJECTS["wheel|tire"]

    def test_every_available_shot_has_a_subject(self):
        self.assertEqual({pattern for pattern, _ in video.SHOTS}, set(review.SUBJECTS))

    def test_drop_at_end_overrides_good_coverage(self):
        result = review.assess(similarities([True]*10 + [False]*2), self.subject)
        self.assertEqual(result["status"], "hold_weak_ending")
        self.assertFalse(result["last_two_match"])

    def test_absent_and_ambiguous_subjects_stay_held(self):
        absent = similarities([False]*12)
        self.assertEqual(review.assess(absent, self.subject)["status"], "hold_no_match")
        ambiguous = similarities([True]*12)
        for frame in ambiguous:
            frame[-1] = 0.289
        self.assertEqual(review.assess(ambiguous, self.subject)["status"], "hold_no_match")
        scattered = similarities([False]*7 + [True]*5)
        self.assertEqual(review.assess(scattered, self.subject)["status"], "hold_inconsistent")

    def test_invalid_inputs_fail_closed(self):
        invalid = similarities([True]*12)
        invalid[0][-1] = float("nan")
        for data in (invalid, similarities([True]*4), [[0.4]]*12):
            with self.assertRaises(ValueError):
                review.assess(data, self.subject)

    @patch.object(review, "scores", return_value=similarities([True]*12))
    @patch.object(video, "submit", return_value=(b"sample", 7))
    @patch.object(review, "verify", return_value=4.0)
    @patch.object(video, "verify", return_value=4.0)
    def test_shortlist_never_grants_rights_and_rejects_changed_bytes(self, *mocks):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            video.generate(row(4, "a tire"), root)
            review.screen(root, root)
            report = json.loads((root/"review.json").read_text())
            self.assertEqual(report["screening"]["status"], "shortlist_for_review")
            self.assertTrue(report["review_required"])
            for flag in ("rights_approved", "visual_match_verified", "publishable"):
                self.assertFalse(report[flag])
            (root/report["filename"]).write_bytes(b"different")
            with self.assertRaisesRegex(ValueError, "draft changed"):
                review.screen(root, root)

    def test_model_bytes_are_verified_before_inference(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            with patch.dict(review.WEIGHTS, {"sample": hashlib.sha256(b"valid").hexdigest()}, clear=True):
                (path/"sample").write_bytes(b"wrong")
                with self.assertRaisesRegex(ValueError, "integrity"):
                    review.prepare(path)
