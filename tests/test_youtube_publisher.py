import hashlib
import json

import pytest

from app.config import settings
from app.youtube_publisher import publish_manifest_clip


def write_review_bundle(tmp_path, *, quality_approved=True):
    clip_path = tmp_path / "clip-01.mp4"
    clip_path.write_bytes(b"synthetic rendered clip bytes")
    manifest_path = tmp_path / "render_manifest.json"
    manifest_path.write_text(json.dumps({
        "status": "ready_for_review",
        "source_sha256": "a" * 64,
        "rights": {
            "evidence_reference": "creator-evidence-001",
            "game_publisher_evidence": "publisher-evidence-001",
            "third_party_assets_evidence": "no third-party assets",
            "permissions": {
                "download": True,
                "edit": True,
                "reupload": True,
                "monetize": True,
                "game_publisher_commercial": True,
                "third_party_assets_cleared": True,
            },
        },
        "clips": [{
            "path": str(clip_path),
            "sha256": hashlib.sha256(clip_path.read_bytes()).hexdigest(),
            "title": "Reviewed GTA short",
            "description": "Original edit from cleared footage.",
            "tags": ["gta", "shorts"],
            "quality_approved": quality_approved,
        }],
    }), encoding="utf-8")
    return manifest_path


def test_dry_run_checks_manifest_and_never_calls_youtube(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "youtube_default_visibility", "public")
    monkeypatch.setattr(settings, "youtube_upload_enabled", False)
    manifest = write_review_bundle(tmp_path)
    result = publish_manifest_clip(
        manifest, 1, dry_run=True,
        service_factory=lambda: pytest.fail("dry run must not contact YouTube"),
    )
    assert result["status"] == "dry_run"
    assert result["request"]["visibility"] == "public"
    assert result["request"]["snippet"]["categoryId"] == "20"


def test_public_is_default_and_does_not_require_separate_public_approval(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "youtube_default_visibility", "public")
    manifest = write_review_bundle(tmp_path)
    result = publish_manifest_clip(manifest, 1, dry_run=True)
    assert result["request"]["visibility"] == "public"
    assert result["request"]["status"]["privacyStatus"] == "public"


def test_upload_requires_quality_approval(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "youtube_default_visibility", "public")
    manifest = write_review_bundle(tmp_path, quality_approved=False)
    with pytest.raises(ValueError, match="quality approval"):
        publish_manifest_clip(manifest, 1, dry_run=True)


def test_fake_upload_checks_channel_visibility_and_processing(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "youtube_default_visibility", "public")
    monkeypatch.setattr(settings, "youtube_upload_enabled", True)
    monkeypatch.setattr(settings, "youtube_expected_channel_id", "UC-GTA-NEXT")
    monkeypatch.setattr(settings, "youtube_daily_upload_limit", 5)
    monkeypatch.setattr(settings, "cloudflare_d1_account_id", "account")
    monkeypatch.setattr(settings, "cloudflare_d1_database_id", "database")
    monkeypatch.setattr(settings, "cloudflare_d1_api_token", "test-token")
    class FakeLedger:
        def __init__(self):
            self.reservations = set()
        def reserve_upload(self, channel_id, clip_key, quota_day, daily_limit, attempted_at):
            assert channel_id == "UC-GTA-NEXT"
            assert daily_limit == 5
            if clip_key in self.reservations:
                return False
            self.reservations.add(clip_key)
            return True
        def complete_upload(self, channel_id, clip_key, video_id, completed_at):
            return channel_id == "UC-GTA-NEXT" and clip_key in self.reservations and video_id == "yt-video-123"
    fake_ledger = FakeLedger()
    manifest = write_review_bundle(tmp_path)

    class Request:
        def next_chunk(self):
            return None, {"id": "yt-video-123"}

    class Resource:
        def __init__(self, kind):
            self.kind = kind

        def list(self, **kwargs):
            if self.kind == "channels":
                return type("Response", (), {
                    "execute": lambda _self: {"items": [{"id": "UC-GTA-NEXT"}]}
                })()
            return type("Response", (), {
                "execute": lambda _self: {
                    "items": [{
                        "snippet": {"channelId": "UC-GTA-NEXT"},
                        "status": {"privacyStatus": "public", "uploadStatus": "processed"},
                        "processingDetails": {"processingStatus": "succeeded"},
                    }]
                }
            })()

        def insert(self, **kwargs):
            assert kwargs["body"]["status"]["privacyStatus"] == "public"
            return Request()

    class Service:
        def channels(self):
            return Resource("channels")

        def videos(self):
            return Resource("videos")

    result = publish_manifest_clip(
        manifest, 1, service_factory=Service, media_upload_factory=lambda path: path,
        ledger_factory=lambda: fake_ledger
    )
    assert result == {
        "status": "uploaded",
        "video_id": "yt-video-123",
        "channel_id": "UC-GTA-NEXT",
        "visibility": "public",
        "upload_status": "processed",
        "processing_status": "succeeded",
        "url": "https://www.youtube.com/shorts/yt-video-123",
    }

    with pytest.raises(ValueError, match="already reserved/uploaded"):
        publish_manifest_clip(
            manifest, 1, service_factory=Service, media_upload_factory=lambda path: path,
            ledger_factory=lambda: fake_ledger,
        )


def test_live_upload_fails_closed_without_shared_d1_ledger(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "youtube_upload_enabled", True)
    monkeypatch.setattr(settings, "youtube_default_visibility", "public")
    monkeypatch.setattr(settings, "youtube_expected_channel_id", "UC-GTA-NEXT")
    monkeypatch.setattr(settings, "cloudflare_d1_account_id", "")
    monkeypatch.setattr(settings, "cloudflare_d1_database_id", "")
    monkeypatch.setattr(settings, "cloudflare_d1_api_token", "")
    manifest = write_review_bundle(tmp_path)
    with pytest.raises(ValueError, match="shared Cloudflare D1 ledger"):
        publish_manifest_clip(manifest, 1, service_factory=lambda: pytest.fail("must fail before OAuth/network access"))
