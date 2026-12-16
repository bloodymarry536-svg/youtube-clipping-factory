import hashlib
import json
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from app.niche.fiction_publication import (
    adapt_fiction_manifest, enforce_daily_fiction_limit,
    verify_fiction_clip, verify_fiction_rights,
)
from app.youtube_publisher import _publication_clip_key, _new_publication_entry

SCRIPT = ("In this fictional GTA story, a street racer bets his customized ride on a midnight paintball match. "
          "A rival gang hijacks the game, leaving him with a single splattered tire and a trail of neon ink. "
          "He pursues the culprits through alleyways, only to discover the paint was actually a GPS tracer. "
          "The final burst reveals his own crew set the trap to claim the bounty.")
ID = hashlib.sha256(SCRIPT.encode()).hexdigest()[:24]
RIGHTS = {"mode": "original_fiction", "drive_root_id": "owner-folder",
          "evidence_reference": "Test fixture: confirmed commercial rights",
          "permissions": dict.fromkeys(("drive_commercial_use", "embedded_audio_cleared",
                                       "music_cleared", "other_assets_cleared"), True)}


def test_rights_fail_closed():
    for permission in RIGHTS["permissions"]:
        bad = {**RIGHTS, "permissions": {**RIGHTS["permissions"], permission: False}}
        with pytest.raises(ValueError, match="Missing commercial rights"):
            verify_fiction_rights(bad)
    verify_fiction_rights(RIGHTS)


def test_fiction_identity_stable_across_renders():
    clip = {"source_url": "fiction://original/" + ID, "sha256": "a" * 64,
            "title": "GTA Fiction: Test", "source_summary": SCRIPT,
            "commentary": SCRIPT, "description": "Original fictional story", "content_lane": "fiction"}
    verify_fiction_clip(clip)
    manifest = {"rights": RIGHTS, "source_sha256": "b" * 64}
    key = _publication_clip_key(manifest, clip)
    assert key == "fiction:" + ID
    assert _publication_clip_key(manifest, {**clip, "sha256": "c" * 64}) == key
    assert _new_publication_entry(manifest, clip, key, "2026-12-14", "public")["fiction_reserved_at"]
    with pytest.raises(ValueError):
        verify_fiction_clip({**clip, "source_url": "https://example.com/news"})


def test_three_reservations_per_indian_day():
    now = datetime(2026, 12, 14, 22, 30, tzinfo=ZoneInfo("Asia/Kolkata"))
    entries = [{"clip_key": f"fiction:{i}", "fiction_reserved_at": now.isoformat(),
                "status": "uncertain"} for i in range(3)]
    enforce_daily_fiction_limit({"entries": entries[:2]}, now)
    with pytest.raises(ValueError, match="limit reached"):
        enforce_daily_fiction_limit({"entries": entries}, now)
    with pytest.raises(ValueError, match="Missing fiction reservation timestamp"):
        enforce_daily_fiction_limit({"entries": [{"clip_key": "fiction:old"}]}, now)


def test_adapter_binds_render_and_drive_evidence(tmp_path, monkeypatch):
    video = tmp_path / "render.mp4"
    video.write_bytes(b"test render")
    digest = hashlib.sha256(video.read_bytes()).hexdigest()
    media = [{"drive_id": str(i), "drive_root_id": "owner-folder",
              "sha256": hashlib.sha256(str(i).encode()).hexdigest()} for i in range(4)]
    history = tmp_path / "history.json"
    history.write_text(json.dumps([{"id": ID, "title": "Test", "status": "used", "script": SCRIPT,
                                  "clip_sha256": digest, "drive_ids": [m["drive_id"] for m in media]}]))
    rights = tmp_path / "rights.json"
    rights.write_text(json.dumps(RIGHTS))
    item = {"card": {"id": "test", "title": "Test", "summary": SCRIPT,
                     "source_url": "fiction://original/" + ID},
            "metadata": {"title": "GTA Fiction: Test", "description": "Original fictional story",
                         "tags": ["fiction"]},
            "commentary": SCRIPT, "video": str(video), "drive_review_media": media,
            "check_passed": True, "checks": {"script_quality": {"passed": True},
            "highlighted_word_captions": True, "renderer": "app.rendering.cinematic_news",
            "cinematic_visuals": True, "music_used": True, "video_s": 25,
            "voiceover_s": 20, "caption_s": 20, "pixel_quality": {
                "sampled_frames": 3, "unique_frames": 3, "minimum_pixel_variance": 150}}}
    source = tmp_path / "manifest.json"
    def save():
        source.write_text(json.dumps({"lane": "fiction_preview", "produced": 1,
                                     "visual_source": "drive_review_unverified", "items": [item]}))
    save()
    monkeypatch.setattr("app.niche.fiction_publication.verify_audio_track", lambda p: {"passed": True})
    kwargs = {"rights_path": rights, "history_path": history, "public_publish_approved": True}
    manifest = adapt_fiction_manifest(source, tmp_path / "publisher", **kwargs)
    assert json.loads(manifest.read_text())["clips"][0]["sha256"] == digest
    media[0]["drive_root_id"] = "other-folder"
    save()
    with pytest.raises(ValueError, match="outside owner-approved"):
        adapt_fiction_manifest(source, tmp_path / "publisher", **kwargs)
    with pytest.raises(ValueError, match="Explicit public"):
        adapt_fiction_manifest(source, tmp_path / "publisher", **{**kwargs, "public_publish_approved": False})


@pytest.mark.parametrize("title", ["FICTIONAL STORY: Test", "GTA 6 confirmed secret", "GTA Fiction: ", "GTA Fiction: " + "x" * 60])
def test_publication_rejects_missing_or_invalid_gta_fiction_title(title):
    clip = {"source_url": "fiction://original/" + ID, "title": title,
            "source_summary": SCRIPT, "commentary": SCRIPT,
            "description": "Original fictional story", "content_lane": "fiction"}
    with pytest.raises(ValueError, match="GTA fiction title"):
        verify_fiction_clip(clip)
