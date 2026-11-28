import json
from pathlib import Path
import pytest
from app.config import settings
from app.niche.publisher_adapter import AdapterError, adapt_news_manifest
from app.youtube_publisher import publish_manifest_clip

def make_bundle(tmp_path: Path) -> Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    video = tmp_path / "news.mp4"
    video.write_bytes(b"test-video")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({
        "lane": "news", "produced": 1,
        "items": [{
            "check_passed": True,
            "renderer": "app.rendering.render_clips",
            "checks": {
                "cinematic_visuals": True, "captions_rendered": True,
                "caption_word_count": 58, "music_used": True,
            },
            "card": {"id": "story-a1", "source_url": "https://news.example/story"},
            "metadata": {"title": "GTA update #Shorts",
                         "description": "Source: https://news.example/story",
                         "tags": ["GTA", "Shorts"]},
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


def test_original_news_upload_dedupes_same_source_url_after_rebuild(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    from app import youtube_publisher as publisher

    monkeypatch.setattr(settings, "youtube_default_visibility", "unlisted")
    monkeypatch.setattr(settings, "youtube_upload_enabled", True)
    monkeypatch.setattr(settings, "youtube_expected_channel_id", "UC-GTA-NEXT")
    monkeypatch.setattr(settings, "youtube_daily_upload_limit", 5)
    reserved = set()

    def reserve(key, day, limit):
        if key in reserved:
            return False
        reserved.add(key)
        return True

    monkeypatch.setattr(publisher, "reserve_youtube_upload", reserve)
    monkeypatch.setattr(publisher, "complete_youtube_upload", lambda key, video_id: True)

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
    first_manifest = adapt_news_manifest(
        first_source, tmp_path / "first-publisher", quality_approved=True,
    )
    result = publish_manifest_clip(
        first_manifest, 1, service_factory=Service,
        media_upload_factory=lambda path: path,
    )
    assert result["status"] == "uploaded"
    uploaded_ledger = json.loads(Path("data/niche_uploaded_story_ids.json").read_text(encoding="utf-8"))
    assert len(uploaded_ledger["uploaded"]) == 1
    assert next(iter(uploaded_ledger["uploaded"].values()))["story_id"] == "story-a1"

    second_source = make_bundle(tmp_path / "second")
    source_data = json.loads(second_source.read_text(encoding="utf-8"))
    source_data["items"][0]["card"]["id"] = "story-renamed"
    source_data["items"][0]["video"] = str(tmp_path / "second" / "news.mp4")
    (tmp_path / "second" / "news.mp4").write_bytes(b"a different render")
    second_source.write_text(json.dumps(source_data), encoding="utf-8")
    second_manifest = adapt_news_manifest(
        second_source, tmp_path / "second-publisher", quality_approved=True,
    )
    with pytest.raises(ValueError, match="already reserved/uploaded"):
        publish_manifest_clip(
            second_manifest, 1, service_factory=Service,
            media_upload_factory=lambda path: path,
        )


def test_adapter_rejects_duplicate_topic_in_same_upload_manifest(tmp_path):
    source = make_bundle(tmp_path)
    data = json.loads(source.read_text(encoding="utf-8"))
    second = json.loads(json.dumps(data["items"][0]))
    second["card"]["id"] = "story-b2"
    second["card"]["source_url"] = "https://another.example/same-story"
    data["items"].append(second)
    data["produced"] = 2
    source.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(AdapterError, match="repeats a topic"):
        adapt_news_manifest(source, tmp_path / "publisher", quality_approved=True)


def test_adapter_rejects_legacy_text_card_render(tmp_path):
    source = make_bundle(tmp_path)
    data = json.loads(source.read_text(encoding="utf-8"))
    data["items"][0].pop("renderer")
    data["items"][0].pop("checks")
    source.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(AdapterError, match="shared-renderer cinematic Short"):
        adapt_news_manifest(source, tmp_path / "publisher", quality_approved=True)
