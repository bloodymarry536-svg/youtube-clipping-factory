import hashlib
import json

import pytest

from app.config import settings
from app.youtube_publisher import publish_manifest_clip


def write_review_bundle(tmp_path, *, quality_approved=True, public_approved=False):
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
            "public_publish_approved": public_approved,
        }],
    }), encoding="utf-8")
    return manifest_path


def test_dry_run_checks_manifest_and_never_calls_youtube(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "youtube_default_visibility", "private")
    monkeypatch.setattr(settings, "youtube_upload_enabled", False)
    manifest = write_review_bundle(tmp_path)
    result = publish_manifest_clip(
        manifest, 1, dry_run=True,
        service_factory=lambda: pytest.fail("dry run must not contact YouTube"),
    )
    assert result["status"] == "dry_run"
    assert result["request"]["visibility"] == "private"
    assert result["request"]["snippet"]["categoryId"] == "20"


def test_public_upload_requires_both_global_and_clip_approval(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "youtube_default_visibility", "public")
    monkeypatch.setattr(settings, "youtube_public_autopublish_enabled", False)
    manifest = write_review_bundle(tmp_path, public_approved=True)
    with pytest.raises(ValueError, match="YOUTUBE_PUBLIC_AUTOPUBLISH_ENABLED"):
        publish_manifest_clip(manifest, 1, dry_run=True)

    monkeypatch.setattr(settings, "youtube_public_autopublish_enabled", True)
    manifest = write_review_bundle(tmp_path, public_approved=False)
    with pytest.raises(ValueError, match="per-clip approval"):
        publish_manifest_clip(manifest, 1, dry_run=True)


def test_upload_requires_quality_approval(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "youtube_default_visibility", "private")
    manifest = write_review_bundle(tmp_path, quality_approved=False)
    with pytest.raises(ValueError, match="quality approval"):
        publish_manifest_clip(manifest, 1, dry_run=True)


def test_fake_upload_checks_channel_visibility_and_processing(monkeypatch, tmp_path):
    from app.db import init_db

    monkeypatch.setattr(settings, "database_path", str(tmp_path / "factory.sqlite3"))
    monkeypatch.setattr(settings, "youtube_default_visibility", "private")
    monkeypatch.setattr(settings, "youtube_upload_enabled", True)
    monkeypatch.setattr(settings, "youtube_expected_channel_id", "UC-GTA-NEXT")
    monkeypatch.setattr(settings, "youtube_daily_upload_limit", 5)
    init_db()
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
                        "status": {"privacyStatus": "private", "uploadStatus": "processed"},
                        "processingDetails": {"processingStatus": "succeeded"},
                    }]
                }
            })()

        def insert(self, **kwargs):
            assert kwargs["body"]["status"]["privacyStatus"] == "private"
            return Request()

    class Service:
        def channels(self):
            return Resource("channels")

        def videos(self):
            return Resource("videos")

    result = publish_manifest_clip(
        manifest, 1, service_factory=Service, media_upload_factory=lambda path: path
    )
    assert result == {
        "status": "uploaded",
        "video_id": "yt-video-123",
        "channel_id": "UC-GTA-NEXT",
        "visibility": "private",
        "upload_status": "processed",
        "processing_status": "succeeded",
        "url": "https://www.youtube.com/shorts/yt-video-123",
    }

    with pytest.raises(ValueError, match="already reserved/uploaded"):
        publish_manifest_clip(
            manifest, 1, service_factory=Service, media_upload_factory=lambda path: path
        )


def test_unlisted_visibility_is_accepted_for_dry_run(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "youtube_default_visibility", "unlisted")
    monkeypatch.setattr(settings, "youtube_upload_enabled", False)
    manifest = write_review_bundle(tmp_path)
    result = publish_manifest_clip(
        manifest, 1, dry_run=True,
        service_factory=lambda: pytest.fail("dry run must not contact YouTube"),
    )
    assert result["status"] == "dry_run"
    assert result["request"]["visibility"] == "unlisted"
    assert result["request"]["status"]["privacyStatus"] == "unlisted"
