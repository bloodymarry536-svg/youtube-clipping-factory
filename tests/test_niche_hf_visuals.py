import json
from pathlib import Path
from urllib.error import HTTPError

from app.niche.cards import Card
from app.niche import cinematic


def _card():
    return Card("GTA 6 waterfront district revealed", "https://news.example/story",
                "Test Desk", "2026-11-27", "news",
                "The report describes a new waterfront district in Leonida.")


class _Response:
    def __init__(self, body):
        self.body = body
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return None
    def read(self, size=-1):
        return self.body[:size]


def _png():
    return b"\x89PNG\r\n\x1a\n" + b"x" * 9000


def test_flux_generator_returns_four_vertical_story_matched_frames(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_TOKEN", "hf-test-token")
    calls = []
    def fake_urlopen(request, timeout):
        calls.append(request)
        payload = json.loads(request.data)
        assert "waterfront district" in payload["inputs"]
        assert "ARRI Alexa" in payload["inputs"]
        assert "85mm f/1.4" in payload["inputs"]
        assert "9:16" in payload["inputs"]
        assert payload["parameters"] == {"width": 576, "height": 1024}
        assert request.get_header("Authorization") == "Bearer hf-test-token"
        return _Response(_png())
    monkeypatch.setattr(cinematic.urllib.request, "urlopen", fake_urlopen)
    frames = cinematic.generate_story_visuals(_card(), tmp_path)
    assert len(calls) == 4
    assert len(frames) == 4
    assert all(path.is_file() and path.read_bytes().startswith(b"\x89PNG") for path in frames)
    assert len({json.loads(call.data)["inputs"] for call in calls}) == 4


def test_flux_missing_token_uses_fallback_chain_without_network(tmp_path, monkeypatch):
    monkeypatch.delenv("HF_TOKEN", raising=False)
    monkeypatch.setattr(cinematic.urllib.request, "urlopen",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("network called")))
    assert cinematic.generate_story_visuals(_card(), tmp_path) is None
    broll = tmp_path / "broll"
    broll.mkdir()
    (broll / "RIGHTS_CONFIRMED.txt").write_text("Rights cleared")
    (broll / "scene.mp4").write_bytes(b"clip")
    article = tmp_path / "article.jpg"
    article.write_bytes(b"article")
    assert cinematic.choose_visual_fallback(None, broll, article)[0] == "rights_cleared_broll"
    (broll / "scene.mp4").unlink()
    assert cinematic.choose_visual_fallback(None, broll, article) == ("article_social_preview", [article])
    assert cinematic.choose_visual_fallback(None, broll, None) == ("generated_vice_city_skyline", [])


def test_flux_http_rate_limit_cleans_partial_frames_and_falls_back(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_TOKEN", "hf-test-token")
    calls = 0
    def fake_urlopen(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 3:
            raise HTTPError("https://router.huggingface.co", 429, "rate limited", {}, None)
        return _Response(_png())
    monkeypatch.setattr(cinematic.urllib.request, "urlopen", fake_urlopen)
    assert cinematic.generate_story_visuals(_card(), tmp_path) is None
    assert calls == 3
    assert list(tmp_path.glob("flux-story-*")) == []


def test_flux_invalid_payload_falls_back_without_leaving_partial_files(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_TOKEN", "hf-test-token")
    monkeypatch.setattr(cinematic.urllib.request, "urlopen", lambda *a, **k: _Response(b"not-an-image"))
    assert cinematic.generate_story_visuals(_card(), tmp_path) is None
    assert list(tmp_path.glob("flux-story-*")) == []


def test_flux_frames_keep_a_consistent_recurring_visual_profile():
    prompt = cinematic._hf_story_prompt(_card(), "wide establishing shot")
    assert "shoulder-length dark wavy hair" in prompt
    assert "short dark hair" in prompt
    assert "Preserve their wardrobe" in prompt
    assert "same neon coastal Vice City-inspired skyline" in prompt

def test_flux_http_402_payment_or_free_tier_limit_cleans_partial_frames(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_TOKEN", "hf-test-token")
    calls = 0
    def fake_urlopen(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise HTTPError("https://router.huggingface.co", 402, "Free Tier limit exceeded", {}, None)
        return _Response(_png())
    monkeypatch.setattr(cinematic.urllib.request, "urlopen", fake_urlopen)
    assert cinematic.generate_story_visuals(_card(), tmp_path) is None
    assert calls == 2
    assert list(tmp_path.glob("flux-story-*")) == []
