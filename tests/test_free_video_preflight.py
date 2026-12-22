import concurrent.futures
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from app.niche.free_video_preflight import Hold, ReviewLedger, Shot, Snapshot, snapshot_period, wan_review_plan, verify_wan_native


class Preflight(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.path = Path(self.t.name)/"quota.db"
        self.ledger = ReviewLedger(self.path)
        self.now = datetime(2026,12,22,tzinfo=timezone.utc)
        self.shot = Shot("a"*24, 1, "wan")

    def snap(self, free=300, account="a"*64, period="p1", free_only=True, delta=0):
        start = datetime(2026,12,22,tzinfo=timezone.utc) + timedelta(days=(period=="p2"))
        return Snapshot(account, snapshot_period(start), free, self.now+timedelta(seconds=delta),
                        free_only, start, start+timedelta(days=1))

    def reserve(self, shot=None, snapshot=None):
        return self.ledger.reserve(shot or self.shot, snapshot or self.snap(), now=self.now)

    def test_unknown_stale_paid_and_insufficient(self):
        for snap in (self.snap(None), self.snap(delta=-61), self.snap(delta=1),
                     self.snap(free_only=False), self.snap(39), self.snap(301)):
            with self.subTest(snap=snap), self.assertRaises(Hold):
                self.reserve(snapshot=snap)

    def test_one_concurrent_reservation(self):
        def worker(i):
            ledger = ReviewLedger(self.path)
            try:
                return ledger.reserve(Shot("a"*24, i%4+1, "wan"), self.snap(), now=self.now)
            except Hold:
                return None
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
            results = list(executor.map(worker, range(16)))
        self.assertEqual(sum(x is not None for x in results), 1)

    def test_restart_and_uncertain_receipt_even_after_reset(self):
        key = self.reserve()
        self.ledger = ReviewLedger(self.path)
        with self.assertRaises(Hold):
            self.ledger.settle(key, charged_seconds=0, final_outcome="failed", verified_receipt=False)
        with self.assertRaises(Hold):
            self.reserve(snapshot=self.snap(period="p2"))

    def test_no_provider_swap_for_same_beat(self):
        key = self.reserve()
        self.ledger.settle(key, charged_seconds=40, final_outcome="failed", verified_receipt=True)
        with self.assertRaises(Hold):
            self.reserve(Shot("a"*24, 1, "ltx"))

    def test_aggregate_quota_and_account(self):
        key = self.reserve()
        self.ledger.settle(key, charged_seconds=270, final_outcome="completed", verified_receipt=True)
        with self.assertRaises(Hold):
            self.reserve(Shot("a"*24, 2, "wan"))
        with self.assertRaises(Hold):
            self.reserve(Shot("a"*24, 2, "wan"), self.snap(account="b"*64, period="p2"))

    def test_batch_cap_and_duplicate_settlement(self):
        for beat in (1, 2):
            key = self.reserve(Shot("a"*24, beat, "wan"))
            self.ledger.settle(key, charged_seconds=40, final_outcome="completed", verified_receipt=True)
            self.now += timedelta(seconds=1)
            with self.assertRaises(Hold):
                self.ledger.settle(key, charged_seconds=0, final_outcome="failed", verified_receipt=True)
        with self.assertRaises(Hold):
            self.reserve(Shot("a"*24, 3, "wan"))
        self.now = datetime(2026,12,23,tzinfo=timezone.utc)
        self.assertTrue(self.reserve(Shot("a"*24, 3, "wan"), self.snap(period="p2")))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
    def test_wan_reference_and_review_only(self):
        data = subprocess.check_output(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                   "testsrc2=size=480x832:rate=1", "-frames:v", "1", "-threads", "1",
                   "-c:v", "png", "-f", "image2pipe", "-"], timeout=10)
        args = dict(prompt="A fictional pilot sees the rooftop recede", reference_bytes=data,
                    reference_sha256=sha256(data).hexdigest(), rights_cleared=True,
                    external_processing_allowed=True)
        plan = wan_review_plan(self.shot, **args)
        for flag in ("publishable","rights_approved","visual_match_verified"):
            self.assertFalse(plan[flag])
        self.assertNotIn("reference_bytes", plan)
        self.assertEqual(plan["crop"], [468,832])
        for override in ({"rights_cleared":False},{"external_processing_allowed":False},
                         {"reference_sha256":"b"*64},{"reference_bytes":b""},
                         {"reference_bytes": b"not a png", "reference_sha256":sha256(b"not a png").hexdigest()}):
            with self.assertRaises(Hold):
                wan_review_plan(self.shot, **(args | override))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
    def test_native_motion_and_wrong_geometry(self):
        for name, filter_, valid in (
            ("moving","testsrc2=size=480x832:rate=16",True),
            ("frozen","color=black:size=480x832:rate=16",False),
            ("wrong","testsrc2=size=576x1024:rate=16",False)):
            path = Path(self.t.name)/(name+".mp4")
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",filter_,"-t","4",
                            "-c:v","libx264","-preset","ultrafast","-threads","2",
                            "-pix_fmt","yuv420p",str(path)],check=True,timeout=20)
            if valid:
                self.assertAlmostEqual(verify_wan_native(path),4)
            else:
                with self.assertRaises(Hold):
                    verify_wan_native(path)


if __name__ == "__main__":
    unittest.main()
