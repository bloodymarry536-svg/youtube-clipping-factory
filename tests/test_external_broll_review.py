import unittest
from dataclasses import replace
from app.niche.external_broll_review import (
    Gap, Rights, Review, accept, https_allowed, metrics, search_one,
)

GAP = Gap("runaway-3", "two sports cars", "rival guides runaway car",
          "empty arena", "tension", "wide", "same two cars", 3)
RIGHTS = Rights("creator", "https://www.pexels.com/video/123/", "123",
                "mock only", True, True, True, True, True, "credit")
REVIEW = Review(GAP.key, "a"*64, 0, 4, 8, (0, 2, 4), True, True,
                True, True, True, True, True, True, True, "mock reviewer",
                "synthetic test only")


class PilotTests(unittest.TestCase):
    def test_mock_good(self):
        self.assertTrue(accept(GAP, RIGHTS, REVIEW, set()))

    def test_bridge_jump_wrong_action(self):
        self.assertFalse(accept(GAP, RIGHTS, replace(REVIEW, action=False), set()))

    def test_missing_ceiling_reveal(self):
        gap = replace(GAP, key="footprints-4", action="creature crouches on ceiling")
        self.assertFalse(accept(gap, RIGHTS, replace(REVIEW, gap_key=gap.key,
                                                    action=False), set()))

    def test_missing_neighbor_and_bad_timing(self):
        for r in (replace(REVIEW, neighbors_played=False),
                  replace(REVIEW, frames=(0, 4, 2)),
                  replace(REVIEW, end=2), replace(REVIEW, watermark_free=False)):
            self.assertFalse(accept(GAP, RIGHTS, r, set()))

    def test_rights_and_duplicates(self):
        self.assertFalse(accept(GAP, replace(RIGHTS, monetize=False), REVIEW, set()))
        self.assertFalse(accept(GAP, RIGHTS, REVIEW, {REVIEW.sha256}))
        self.assertFalse(https_allowed("https://www.pexels.com.evil.test/x",
                                      {"www.pexels.com"}))

    def test_no_approval_no_calls(self):
        generic = replace(GAP, gameplay=False)
        def fail(q):
            self.fail("unexpected search")
        self.assertEqual(search_one(generic, ["storm"], fail)[1], 0)
        self.assertEqual(search_one(GAP, ["storm"], fail, approved=True,
                                    free_calls=3)[1], 0)

    def test_bounds_and_dedupe(self):
        generic = replace(GAP, gameplay=False)
        calls = []
        def mocked(q):
            calls.append(q)
            return [{"id": "a"}, {"id": q}]
        rows, count, _ = search_one(generic, ["storm", "storm", "waves", "road"],
                                    mocked, approved=True, free_calls=3)
        self.assertEqual((len(rows), count), (3, 2))
        self.assertEqual(calls, ["storm", "waves"])

    def test_timeout_stops(self):
        def timeout(q):
            raise TimeoutError()
        self.assertEqual(search_one(replace(GAP, gameplay=False), ["a", "b"],
                         timeout, approved=True, free_calls=3)[1], 1)

    def test_no_fake_proof(self):
        self.assertFalse(metrics(20, 0, 0, 0, 0, False, 0)["advance"])
        self.assertIsNone(metrics(20, 0, 0, 0, 0, False, 0)["critical_wrong_rate"])
        self.assertTrue(metrics(20, 1, 1, 0, 0, True, 0)["advance"])




class PreviewTests(unittest.TestCase):
    def test_rejected_before_network(self):
        from app.niche.external_broll_review import inspect_preview
        for url in ("http://videos.pexels.com/a", "https://invalid.example/a"):
            with self.assertRaises(ValueError):
                inspect_preview(url, RIGHTS, {}, opener=lambda *a, **kw: self.fail())

    def test_bounded_media(self):
        import io
        import shutil
        import subprocess
        from app.niche.external_broll_review import inspect_preview
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            self.skipTest("FFmpeg required")
        sample = subprocess.check_output(["ffmpeg", "-v", "error", "-f", "lavfi",
            "-i", "testsrc2=size=540x960:rate=8,scroll=horizontal=0.05", "-t", "3", "-c:v", "mpeg4",
            "-movflags", "frag_keyframe+empty_moov", "-f", "mp4", "-"])
        url = "https://videos.pexels.com/mock.mp4"
        def fake(*args, **kwargs):
            return io.BytesIO(sample)
        prior = {}
        result = inspect_preview(url, RIGHTS, prior, opener=fake)
        self.assertEqual(result["bytes"], len(sample))
        with self.assertRaisesRegex(ValueError, "duplicate file"):
            inspect_preview(url, RIGHTS, prior, opener=fake)
        with self.assertRaisesRegex(ValueError, "visual duplicate"):
            inspect_preview(url, RIGHTS, {"other": next(iter(prior.values()))}, opener=fake)


if __name__ == "__main__":
    unittest.main()
