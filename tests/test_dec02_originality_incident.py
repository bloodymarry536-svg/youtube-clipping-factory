"""Offline reproduction of the Dec 2 legacy-history shape; no network or media."""
import json

import pytest

from app.niche.publication_history import load_publication_history
from app.niche.publication_originality import RepeatedPublication, assert_render_originality
from app.youtube_publisher import _assert_publication_originality

HEADLINE = "Is Asmongold in GTA 6? Freeway Flasher billboard prompts Easter Egg theories"
URL = "https://example.test/original-billboard"


@pytest.fixture
def history(tmp_path):
    # Historical journal shape: one event, several distinct uploads, no
    # perceptual or narration fingerprint. Synthetic hashes, not recovered media.
    path = tmp_path / "history.json"
    path.write_text(json.dumps({"version": 1, "entries": [{
        "clip_key": "news-url:historic", "status": "succeeded",
        "quota_day": "2026-12-02", "source_url": URL, "title": HEADLINE,
        "source_headline": HEADLINE, "summary": HEADLINE, "visibility": "public",
        "video_id": "historical-video", "upload_status": "public_oembed_verified",
        "uploads": [{"clip_sha256": char * 64} for char in "abcdef"],
    }]}))
    return load_publication_history(path)


def test_legacy_readback_remains_protected(history):
    assert history["entries"][0]["status"] == "uncertain"


@pytest.mark.parametrize("url", [URL, URL + "?utm_source=rss", "https://example.test/reposted"])
def test_same_event_blocks_even_with_new_render_and_legacy_history(history, url):
    candidate = {"source_url": url, "source_headline": HEADLINE,
                 "title": "GTA 6: Freeway Flasher theory", "source_summary": HEADLINE}
    with pytest.raises(RepeatedPublication, match="event-level originality"):
        _assert_publication_originality(history, candidate)


@pytest.mark.parametrize("char", list("abcdef"))
def test_every_legacy_upload_hash_remains_protected(history, char):
    with pytest.raises(RepeatedPublication, match="identical rendered file"):
        assert_render_originality(history, char * 64, {"script_key": ["new"], "timeline_key": []})
