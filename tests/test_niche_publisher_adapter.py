import hashlib
import json
import subprocess
from pathlib import Path

def _write_audio_video(path: Path, *, silent: bool = False) -> None:
    audio = "anullsrc=r=48000:cl=stereo" if silent else "sine=frequency=440:sample_rate=48000:duration=27"
    subprocess.run([
        "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", "color=c=black:s=360x640:d=27:r=8",
        "-f", "lavfi", "-i", audio, "-t", "27",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path),
    ], check=True, capture_output=True)
import pytest
from app.config import settings
from app.niche.publisher_adapter import AdapterError, adapt_news_manifest
from app.youtube_publisher import prepare_manifest_clip, publish_manifest_clip
from app.niche.publication_history import write_publication_history

def make_bundle(tmp_path: Path) -> Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    video = tmp_path / "news.mp4"
    _write_audio_video(video)
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({
        "lane": "news", "produced": 1,
        "items": [{
            "check_passed": True,
            "cinematic_visuals": True,
            "checks": {"cinematic_visuals": True, "renderer": "app.rendering.cinematic_news",
                       "highlighted_word_captions": True, "music_used": True,
                       "pixel_quality": {"sampled_frames": 8, "unique_frames": 8, "minimum_pixel_variance": 400.0},
                       "script_quality": {"passed": True, "sentences": 4},
                       "video_s": 27.0, "voiceover_s": 27.0, "caption_s": 27.0},
            "card": {"id": "story-a1", "title": "Original source headline",
                     "summary": "The original source reports a distinct GTA mission.",
                     "source_url": "https://news.example/story"},
            "metadata": {"title": "GTA update #Shorts",
                         "source_headline": "Original source headline",
                         "description": "Source: https://news.example/story",
                         "tags": ["GTA", "Shorts"]},
            "commentary": "This distant clue looked small at first. Then a player found the missing detail hiding beside the mission marker.",
            "video": str(video),
        }],
    }), encoding="utf-8")
    return manifest

def test_adapter_builds_review_only_manifest(tmp_path):
    source = make_bundle(tmp_path)
    result = adapt_news_manifest(source, tmp_path / "publisher")
    data = json.loads(result.read_text(encoding="utf-8"))
    assert data["rights"]["mode"] == "original_news"
    assert data["clips"][0]["quality_approved"] is False
    assert data["clips"][0]["public_publish_approved"] is False
    assert data["clips"][0]["story_id"] == "story-a1"
    assert data["clips"][0]["title"] == "GTA update #Shorts"
    assert data["clips"][0]["source_headline"] == "Original source headline"
    assert data["clips"][0]["source_summary"] == "The original source reports a distinct GTA mission."

def test_adapter_rejects_failed_pipeline_check(tmp_path):
    source = make_bundle(tmp_path)
    data = json.loads(source.read_text(encoding="utf-8"))
    data["items"][0]["check_passed"] = False
    source.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(AdapterError, match="quality checks"):
        adapt_news_manifest(source, tmp_path / "publisher")

def test_adapter_can_mark_automated_quality_and_public_policy(tmp_path):
    result = adapt_news_manifest(
        make_bundle(tmp_path), tmp_path / "publisher",
        quality_approved=True, public_publish_approved=True,
    )
    data = json.loads(result.read_text(encoding="utf-8"))
    assert data["clips"][0]["quality_approved"] is True
    assert data["clips"][0]["public_publish_approved"] is True

def test_adapter_cannot_public_approve_without_quality_gate(tmp_path):
    with pytest.raises(AdapterError, match="automated quality gate"):
        adapt_news_manifest(
            make_bundle(tmp_path), tmp_path / "publisher",
            public_publish_approved=True,
        )

def test_adapter_can_mark_quality_only_after_explicit_call(tmp_path):
    result = adapt_news_manifest(make_bundle(tmp_path), tmp_path / "publisher", quality_approved=True)
    data = json.loads(result.read_text(encoding="utf-8"))
    assert data["clips"][0]["quality_approved"] is True
    assert data["clips"][0]["public_publish_approved"] is False

def test_publisher_dry_run_is_unlisted_and_never_contacts_youtube(monkeypatch, tmp_path):
    manifest = adapt_news_manifest(make_bundle(tmp_path), tmp_path / "publisher", quality_approved=True)
    monkeypatch.setattr(settings, "youtube_default_visibility", "unlisted")
    monkeypatch.setattr(settings, "youtube_upload_enabled", False)
    result = publish_manifest_clip(manifest, 1, dry_run=True,
        service_factory=lambda: pytest.fail("dry run must not contact YouTube"))
    assert result["request"]["visibility"] == "unlisted"


def test_original_news_upload_dedupes_cross_source_event_after_rebuild(monkeypatch, tmp_path):
    from app import youtube_publisher as publisher

    monkeypatch.setattr(settings, "youtube_default_visibility", "unlisted")
    monkeypatch.setattr(settings, "youtube_upload_enabled", True)
    monkeypatch.setattr(settings, "youtube_expected_channel_id", "UC-GTA-NEXT")
    monkeypatch.setattr(settings, "youtube_daily_upload_limit", 5)
    reserved = set()

    def reserve(key, day, limit, title=None):
        if key in reserved:
            return False
        reserved.add(key)
        return True

    monkeypatch.setattr(publisher, "reserve_youtube_upload", reserve)
    monkeypatch.setattr(publisher, "get_youtube_upload", lambda key: {"status": "pending"})
    monkeypatch.setattr(publisher, "claim_youtube_upload", lambda key: True)
    monkeypatch.setattr(publisher, "complete_youtube_upload", lambda key, video_id, upload_status: True)
    monkeypatch.setattr(publisher, "record_upload_video_id", lambda key, video_id: True)
    monkeypatch.setattr(publisher, "record_youtube_upload_outcome", lambda *args, **kwargs: True)

    class Request:
        def next_chunk(self):
            return None, {"id": "video-123"}

    class Resource:
        def __init__(self, kind):
            self.kind = kind

        def list(self, **kwargs):
            if self.kind == "channels":
                result = {"items": [{"id": "UC-GTA-NEXT"}]}
            else:
                result = {"items": [{
                    "snippet": {"channelId": "UC-GTA-NEXT"},
                    "status": {"privacyStatus": "unlisted", "uploadStatus": "processed"},
                    "processingDetails": {"processingStatus": "succeeded"},
                }]}
            return type("Response", (), {"execute": lambda _self: result})()

        def insert(self, **kwargs):
            return Request()

    class Service:
        def channels(self):
            return Resource("channels")

        def videos(self):
            return Resource("videos")

    first_source = make_bundle(tmp_path / "first")
    history_path = tmp_path / "publication_history.json"
    write_publication_history({"version": 1, "entries": []}, history_path)
    first_manifest = adapt_news_manifest(
        first_source, tmp_path / "first-publisher", quality_approved=True,
    )
    prepare_manifest_clip(first_manifest, 1, history_path=history_path)
    result = publish_manifest_clip(
        first_manifest, 1, service_factory=Service,
        media_upload_factory=lambda path: path,
        history_path=history_path,
        reservation_prepared=True,
        ledger_path=tmp_path / "niche-ledger.json",
        season_ledger_path=tmp_path / "season-ledger.json",
    )
    assert result["status"] == "uploaded"

    second_source = make_bundle(tmp_path / "second")
    source_data = json.loads(second_source.read_text(encoding="utf-8"))
    source_data["items"][0]["card"]["id"] = "story-renamed"
    source_data["items"][0]["card"]["source_url"] = "https://other.example/repeat"
    source_data["items"][0]["metadata"]["description"] = "Source: https://other.example/repeat"
    source_data["items"][0]["video"] = str(tmp_path / "second" / "news.mp4")
    _write_audio_video(tmp_path / "second" / "news.mp4")
    second_source.write_text(json.dumps(source_data), encoding="utf-8")
    second_manifest = adapt_news_manifest(
        second_source, tmp_path / "second-publisher", quality_approved=True,
    )
    with pytest.raises(ValueError, match="event-level originality"):
        prepare_manifest_clip(second_manifest, 1, history_path=history_path)


def test_publish_rechecks_originality_after_reservation_without_youtube_call(
    monkeypatch, tmp_path,
):
    from app.db import init_db

    monkeypatch.setattr(settings, "database_path", str(tmp_path / "factory.sqlite3"))
    monkeypatch.setattr(settings, "youtube_default_visibility", "unlisted")
    monkeypatch.setattr(settings, "youtube_upload_enabled", True)
    monkeypatch.setattr(settings, "youtube_daily_upload_limit", 5)
    init_db()
    source = make_bundle(tmp_path / "source")
    manifest = adapt_news_manifest(source, tmp_path / "publisher", quality_approved=True)
    history_path = tmp_path / "publication_history.json"
    write_publication_history({"version": 1, "entries": []}, history_path)
    prepare_manifest_clip(manifest, 1, history_path=history_path)

    history = json.loads(history_path.read_text(encoding="utf-8"))
    history["entries"].append({
        "clip_key": "news-url:other-publisher",
        "quota_day": "2026-12-03",
        "status": "uncertain",
        "video_id": None,
        "source_url": "https://different.example/same-event",
        "title": "GTA update #Shorts",
        "source_headline": "Original source headline",
        "summary": "The original source reports a distinct GTA mission.",
        "visibility": "unknown",
    })
    write_publication_history(history, history_path)

    monkeypatch.setattr(
        "app.rendering.verify_audio_track", lambda path: {"verified": True},
    )
    with pytest.raises(ValueError, match="event-level originality"):
        publish_manifest_clip(
            manifest, 1,
            service_factory=lambda: pytest.fail("duplicate must be blocked before YouTube"),
            history_path=history_path,
            reservation_prepared=True,
        )

def test_adapter_rejects_non_cinematic_legacy_text_card(tmp_path):
    source = make_bundle(tmp_path)
    data = json.loads(source.read_text(encoding="utf-8"))
    data["items"][0]["checks"]["renderer"] = "app.creative_renderer"
    source.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(AdapterError, match="complete cinematic Vice City Short"):
        adapt_news_manifest(source, tmp_path / "publisher")


@pytest.mark.parametrize("duration", [12.0, 20.0, 34.3, 58.0])
def test_adapter_accepts_shorts_from_12_to_58_seconds(tmp_path, duration):
    source = make_bundle(tmp_path)
    data = json.loads(source.read_text(encoding="utf-8"))
    data["items"][0]["checks"]["video_s"] = duration
    data["items"][0]["checks"]["voiceover_s"] = duration
    data["items"][0]["checks"]["caption_s"] = duration
    source.write_text(json.dumps(data), encoding="utf-8")

    result = adapt_news_manifest(
        source, tmp_path / "publisher", quality_approved=True,
    )

    manifest = json.loads(result.read_text(encoding="utf-8"))
    assert len(manifest["clips"]) == 1
    assert manifest["clips"][0]["quality_approved"] is True

def test_adapter_rejects_public_approval_without_pixel_and_script_evidence(tmp_path):
 source=make_bundle(tmp_path)
 data=json.loads(source.read_text(encoding="utf-8"))
 data["items"][0]["checks"].pop("pixel_quality")
 data["items"][0]["checks"].pop("script_quality")
 source.write_text(json.dumps(data),encoding="utf-8")
 with pytest.raises(AdapterError,match="complete cinematic"):
  adapt_news_manifest(source,tmp_path/"publisher",quality_approved=True,public_publish_approved=True)


@pytest.mark.parametrize("duration", [11.99, 58.01])
def test_adapter_rejects_shorts_outside_12_to_58_seconds(tmp_path, duration):
    source=make_bundle(tmp_path)
    data=json.loads(source.read_text(encoding="utf-8"))
    data["items"][0]["checks"]["video_s"]=duration
    data["items"][0]["checks"]["voiceover_s"]=duration
    data["items"][0]["checks"]["caption_s"]=duration
    source.write_text(json.dumps(data),encoding="utf-8")
    with pytest.raises(AdapterError):
        adapt_news_manifest(source,tmp_path/"publisher",quality_approved=True)

def test_adapter_rejects_silent_final_audio(tmp_path):
    source = make_bundle(tmp_path)
    data = json.loads(source.read_text(encoding="utf-8"))
    video = Path(data["items"][0]["video"])
    _write_audio_video(video, silent=True)
    source.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(AdapterError, match="mandatory final audio verification"):
        adapt_news_manifest(source, tmp_path / "publisher")


def test_publisher_binds_narration_to_durable_reservation(monkeypatch, tmp_path):
    from app.db import init_db

    monkeypatch.setattr(settings, "database_path", str(tmp_path / "factory.sqlite3"))
    monkeypatch.setattr(settings, "youtube_default_visibility", "unlisted")
    monkeypatch.setattr(settings, "youtube_upload_enabled", True)
    init_db()
    source = make_bundle(tmp_path / "source")
    manifest = adapt_news_manifest(source, tmp_path / "publisher", quality_approved=True)
    history_path = tmp_path / "publication_history.json"
    write_publication_history({"version": 1, "entries": []}, history_path)
    prepare_manifest_clip(manifest, 1, history_path=history_path)
    entry = json.loads(history_path.read_text())["entries"][0]
    assert len(entry["originality_evidence"]["timeline_key"]) == 12

    bundle = json.loads(manifest.read_text())
    bundle["clips"][0]["commentary"] += " The narrator then reveals another change."
    manifest.write_text(json.dumps(bundle))
    with pytest.raises(RuntimeError, match="differs from the durable reservation"):
        publish_manifest_clip(
            manifest, 1, history_path=history_path, reservation_prepared=True,
            service_factory=lambda: pytest.fail("changed reservation must not contact YouTube"),
        )


def test_creator_rehearsal_is_durable_and_upload_disabled(monkeypatch, tmp_path):
    from app.niche.creator_rehearsal import rehearse_creator_batch
    from app.niche.publication_history import load_publication_history

    source = make_bundle(tmp_path / "creator")
    batch = json.loads(source.read_text())
    batch["requested"] = 1
    item = batch["items"][0]
    item.update(reviewed_creator_preview=True, production_eligible=False, script=item["commentary"])
    item["checks"]["renderer"] = "app.rendering.center_crop"
    item["video_sha256"] = hashlib.sha256(Path(item["video"]).read_bytes()).hexdigest()
    source.write_text(json.dumps(batch))
    monkeypatch.setattr("app.niche.publisher_adapter.verify_creator_preview", lambda *args: None)
    history_path = tmp_path / "history.json"
    write_publication_history({"version": 1, "entries": []}, history_path)
    out = tmp_path / "offline"
    with pytest.raises(AdapterError, match="cannot enter"):
        adapt_news_manifest(source, out, quality_approved=True)
    with pytest.raises(AdapterError, match="cannot carry upload approvals"):
        adapt_news_manifest(source, out, quality_approved=True, creator_rehearsal=True)
    first, = rehearse_creator_batch(source, out, history_path)
    assert first["status"] == "rehearsed"
    assert first["request"]["status"]["privacyStatus"] == "private"
    repeated, = rehearse_creator_batch(source, out, history_path)
    assert repeated["status"] == "blocked"
    assert "canonical_url" in repeated["reason"]
    assert load_publication_history(history_path)["entries"] == []
    with pytest.raises(RuntimeError, match="different execution mode"):
        load_publication_history(out / "rehearsal_history.json")
    with pytest.raises(ValueError, match="permanently upload-disabled"):
        publish_manifest_clip(
            out / "publisher/render_manifest.json", 1,
            reservation_prepared=True, service_factory=lambda: pytest.fail("YouTube must not be contacted"),
        )
