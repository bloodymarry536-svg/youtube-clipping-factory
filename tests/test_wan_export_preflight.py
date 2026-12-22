from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from app.niche.free_video_preflight import Hold
from app.niche.wan_export_preflight import (
    SOURCE_ARGUMENTS, check_argument_order, export_wan_review,
)


class WanContractTests(unittest.TestCase):
    def test_source_order_is_not_live_permission(self):
        result = check_argument_order(list(SOURCE_ARGUMENTS))
        self.assertTrue(result["source_order_matches"])
        self.assertFalse(result["live_verified"])
        self.assertFalse(result["submit_allowed"])

    def test_changed_or_unavailable_schema_holds(self):
        for bad in (None, [], SOURCE_ARGUMENTS[:-1], SOURCE_ARGUMENTS[::-1],
                    SOURCE_ARGUMENTS + ("api_key",)):
            with self.subTest(bad=bad), self.assertRaises(Hold):
                check_argument_order(bad)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
class WanExportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.source = Path(self.tmp.name) / "native.mp4"
        self.dest = Path(self.tmp.name) / "review.mp4"

    def fixture(self, pattern):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", pattern,
                        "-t", "4", "-c:v", "libx264", "-threads", "2", "-preset",
                        "ultrafast", "-pix_fmt", "yuv420p", str(self.source)],
                       check=True, timeout=20)

    def test_review_export_preserves_duration_and_hashes(self):
        self.fixture("testsrc2=size=480x832:rate=16")
        result = export_wan_review(self.source, self.dest)
        self.assertEqual((result["width"], result["height"], result["fps"]), (1080, 1920, 16))
        self.assertAlmostEqual(result["duration"], 4)
        self.assertEqual(result["crop"], [468,832,6,0])
        self.assertEqual(result["native_sha256"], sha256(self.source.read_bytes()).hexdigest())
        self.assertEqual(result["export_sha256"], sha256(self.dest.read_bytes()).hexdigest())
        self.assertFalse(result["publishable"])
        self.assertFalse(result["visual_match_verified"])

    def test_frozen_native_holds(self):
        self.fixture("color=black:size=480x832:rate=16")
        with self.assertRaises(Hold):
            export_wan_review(self.source, self.dest)
        self.assertFalse(self.dest.exists())

    def test_wrong_geometry_holds(self):
        self.fixture("testsrc2=size=576x1024:rate=16")
        with self.assertRaises(Hold):
            export_wan_review(self.source, self.dest)
        self.assertFalse(self.dest.exists())

    def test_missing_corrupt_and_existing_destination_hold(self):
        for data in (None, b"not a video"):
            if data is not None:
                self.source.write_bytes(data)
            with self.assertRaises(Hold):
                export_wan_review(self.source, self.dest)
            self.assertFalse(self.dest.exists())
        self.dest.write_bytes(b"existing")
        with self.assertRaises(Hold):
            export_wan_review(self.source, self.dest)
        self.assertEqual(self.dest.read_bytes(), b"existing")
