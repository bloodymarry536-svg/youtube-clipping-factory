import unittest
from unittest.mock import MagicMock
from app.niche.commons_review import eligible, insert, subject_matches
from app.niche.scheduled_readback import verify


class TestReview(unittest.TestCase):
    def test_only_action_sent(self):
        self.assertEqual(insert({"prompt": "tow truck. Show this visible action: chopper rises."}), "helicopter takeoff")
        self.assertIsNone(insert({"prompt": "tow truck"}))

    def test_wrong_aircraft(self):
        self.assertFalse(subject_matches("helicopter takeoff", {"title": "Drone training helicopter"}, {}))
        self.assertFalse(subject_matches("helicopter takeoff", {"title": "Mars helicopter takeoff"}, {}))
        self.assertTrue(subject_matches("helicopter takeoff", {"title": "Helicopter takes off"}, {}))

    def test_source(self):
        info = dict(mime="video/webm", size=4000, url="https://upload.wikimedia.org/wikipedia/commons/a",
                    extmetadata={"Artist": {"value": "Creator"}, "LicenseShortName": {"value": "CC0"}})
        self.assertTrue(eligible(info))
        self.assertFalse(eligible(dict(info, url="https://example.com/")))
        self.assertFalse(eligible(dict(info, size=50000001)))
        info["extmetadata"]["LicenseShortName"]["value"] = "Unknown"
        self.assertFalse(eligible(info))

    def test_readback(self):
        service = MagicMock()
        call = service.videos.return_value.list.return_value.execute
        video = "abcdefghijk"
        status = dict(uploadStatus="processed", privacyStatus="public")
        item = dict(id=video, snippet=dict(channelId="mine"), status=status)
        call.side_effect = [{"items": []}, {"items": [item]}]
        def check(channel="mine"):
            return verify(service, video, channel, lambda _: None)
        self.assertEqual(check(), "verified")
        call.side_effect = None
        call.return_value = {"items": [item]}
        self.assertEqual(check("other"), "identity mismatch")
        status["privacyStatus"] = "private"
        self.assertEqual(check(), "processing or nonpublic")
        status["uploadStatus"] = "rejected"
        self.assertEqual(check(), "upload failed")
        call.side_effect = OSError()
        self.assertEqual(check(), "readback unavailable")
