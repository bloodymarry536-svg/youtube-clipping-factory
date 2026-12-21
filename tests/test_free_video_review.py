"""Offline checks for anonymous, review-only missing-shot generation."""
import json
import shutil
import subprocess
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from app.niche import free_video_review as video


def gap(action="The mechanic lifts a tire.", **changes):
    row = dict(story_id="a"*24, beat=4, review_required=True,
               reason="selector_hold_unverified",
               prompt="Continuity only: a helicopter. Show this visible action: " +
                      action + " Keep subject in frame. Private details.")
    return dict(row, **changes)


def batch(root, *rows):
    (root/"review-wan-1.json").write_text(json.dumps({"version": 1, "requests": rows}))


def event(url):
    return ("event: heartbeat\n\nevent: complete\ndata: " +
            json.dumps([{"video": {"url": url}}, 101]) + "\n\n").encode()


class FreeVideoTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.day = date(2026, 12, 21)

    def test_only_fixed_action_text_is_external(self):
        prompt = video.direction(gap("private-key-123 tire in a garage"))
        self.assertIn("wheel", prompt)
        self.assertNotIn("private", prompt.lower())
        self.assertNotIn("helicopter", prompt.lower())
        self.assertIn("helicopter", video.direction(gap("A chopper rises.")))
        self.assertIn("landing circle", video.direction(gap("He finally parks.")))

    def test_receipt_payoff_has_a_distinct_camera_angle(self):
        chase = video.direction(gap("I spot a receipt hanging from the window."))
        payoff = video.direction(gap("The paper lists a repair credit."))
        self.assertIn("flutters", chase)
        self.assertIn("unfolding", payoff)
        self.assertNotEqual(chase, payoff)

    @patch.object(video, "submit")
    def test_no_unknown_or_unverified_requests(self, submit):
        batch(self.root, gap("Something else"), gap(beat=True), gap(beat=5), None,
              gap(story_id="../evil"), gap(reason="other"), gap(review_required=False))
        self.assertIn("no supported", video.stage(self.root))
        submit.assert_not_called()
        self.assertFalse((self.root/"ltx-attempt").exists())

    @patch.object(video, "request")
    def test_direct_public_api_only(self, request):
        url = video.SPACE + "/gradio_api/file=/tmp/gradio/a012/output_123.mp4"
        request.side_effect = [b'{"event_id":"123"}', event(url), b"movie"]
        self.assertEqual(video.submit("shot"), (b"movie", 101))
        self.assertEqual([call.args[0] for call in request.call_args_list],
                         [video.CALL, video.CALL + "/123", url])
        params = request.call_args_list[0].args[2]["data"]
        self.assertEqual(params[2:8], [None, None, 1024, 576, "text-to-video", 4.0])

    @patch.object(video, "request")
    def test_reject_remote_and_unexpected_media(self, request):
        for url in ("https://example.com/gradio_api/file=/tmp/gradio/a/file.mp4",
                    video.SPACE + "/other.mp4", "file:///tmp/c.mp4"):
            request.reset_mock()
            request.side_effect = [b'{"event_id":"123"}', event(url)]
            with self.assertRaises(ValueError):
                video.submit("shot")
            self.assertEqual(request.call_count, 2)

    @patch.object(video, "request", side_effect=[b'{"event_id":"123"}',
                                                b"event: error\ndata: null\n\n"])
    def test_quota_error_stops_for_day_even_if_batch_changes(self, request):
        batch(self.root, gap())
        self.assertIn("skipped", video.stage(self.root, self.day))
        batch(self.root, gap("A helicopter rises."))
        self.assertIn("already attempted", video.stage(self.root, self.day))
        self.assertEqual(request.call_count, 2)
        self.assertFalse((self.root/"ltx").exists())

    @patch.object(video, "generate", return_value={"filename": "test.mp4"})
    def test_rotation_deduplicates(self, generate):
        batch(self.root, gap(), gap(), gap("My engine dies.", beat=2))
        for offset in range(2):
            video.stage(self.root, self.day + timedelta(days=offset))
        self.assertEqual({c.args[0]["beat"] for c in generate.call_args_list}, {2, 4})

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
    @patch.object(video, "submit")
    def test_validate_motion_and_review_boundaries(self, submit):
        batch(self.root, gap())
        for i, pattern in enumerate(["color=black", "testsrc2"]):
            source = self.root/f"{i}.mp4"
            filters = (pattern + (":" if "=" in pattern else "=") + "size=576x1024:rate=12")
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", filters, "-t", "4",
                            "-c:v", "libx264", "-preset", "ultrafast", "-threads", "2",
                            "-pix_fmt", "yuv420p", str(source)], check=True, timeout=20)
            submit.return_value = (source.read_bytes(), 123)
            result = video.stage(self.root, self.day + timedelta(days=i))
            if i == 0:
                self.assertIn("skipped", result)
                self.assertEqual(list((self.root/"ltx").iterdir()), [])
        self.assertIn("staged", result)
        report = json.loads((self.root/"ltx"/"review.json").read_text())
        self.assertTrue((self.root/"ltx"/report["filename"]).is_file())
        self.assertTrue(report["review_required"])
        for flag in ("rights_approved", "visual_match_verified", "publishable"):
            self.assertFalse(report[flag])
