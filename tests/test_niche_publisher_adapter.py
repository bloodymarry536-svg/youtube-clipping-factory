import json
from pathlib import Path
import pytest
from app.config import settings
from app.niche.publisher_adapter import AdapterError, adapt_news_manifest
from app.youtube_publisher import publish_manifest_clip

def make_bundle(tmp_path: Path) -> Path:
    video = tmp_path / "news.mp4"
    video.write_bytes(b"test-video")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({
        "lane": "news", "produced": 1,
        "items": [{
            "check_passed": True,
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
