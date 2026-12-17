"""Gemini model selection, 1-Short-per-run alignment and clean fallback phrasing (Pro Retention follow-up)."""
import json
import re
import io
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from app.niche import gemini_models, gemini_writer
from app.niche.gemini_models import DEFAULT_MODELS, endpoint, gemini_model_candidates, mark_unavailable, reset_unavailable
from app.niche.lanes import NEWS
from app.niche.story_quality import deterministic_story_script, sanitize_headline

WORKFLOW = Path(".github/workflows/niche-daily.yml")


@pytest.fixture(autouse=True)
def _clean_dead_models():
    reset_unavailable()
    yield
    reset_unavailable()


def test_default_models_start_with_gemini_3_1_flash_then_lite():
    assert DEFAULT_MODELS[:2] == ("gemini-3.1-flash", "gemini-3.1-flash-lite")
    assert gemini_model_candidates({})[:2] == ["gemini-3.1-flash", "gemini-3.1-flash-lite"]
    assert endpoint("gemini-3.1-flash") == "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash:generateContent"


def test_env_override_dedupes_and_rejects_unsafe_names():
    got = gemini_model_candidates({"GEMINI_MODELS": "a-1, a-1 ,b.2,evil/../x"})
    assert got == ["a-1", "b.2"]
    assert gemini_model_candidates({"GEMINI_MODEL": "m1"})[0] == "m1"


def test_404_model_is_skipped_for_the_rest_of_the_process():
    mark_unavailable("gemini-3.1-flash")
    assert "gemini-3.1-flash" not in gemini_model_candidates({})
    for m in DEFAULT_MODELS: mark_unavailable(m)
    assert gemini_model_candidates({}) == list(DEFAULT_MODELS)   # all dead: try the full list again


def _http_404():
    return urllib.error.HTTPError("u", 404, "nf", {}, io.BytesIO(b'{"error":{"message":"gone"}}'))


class _Resp:
    def __init__(self, text): self.text = text
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def read(self, n): return json.dumps({"candidates": [{"content": {"parts": [{"text": self.text}]}}]}).encode()


def test_direct_gemini_falls_through_404_models_to_a_live_one(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.delenv("GEMINI_MODELS", raising=False); monkeypatch.delenv("GEMINI_MODEL", raising=False); monkeypatch.delenv("GEMINI_FALLBACK_MODEL", raising=False)
    seen = []
    def fake(request, timeout):
        seen.append(request.full_url.split("/models/")[1].split(":")[0])
        if seen[-1] != "gemini-3.8-flash": raise _http_404()
        return _Resp("Live human story.")
    import urllib.request as ur
    monkeypatch.setattr(ur, "urlopen", fake)
    assert gemini_writer._gemini_direct("prompt") == "Live human story."
    assert seen == ["gemini-3.1-flash", "gemini-3.1-flash-lite", "gemini-3.8-flash"]
    seen.clear()
    assert gemini_writer._gemini_direct("prompt") == "Live human story."
    assert seen == ["gemini-3.8-flash"]    # 404 models are not retried


def test_direct_gemini_sends_key_in_header_not_url(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "secret-key")
    captured = {}
    def fake(request, timeout):
        captured["url"] = request.full_url; captured["headers"] = dict(request.header_items())
        return _Resp("ok")
    import urllib.request as ur
    monkeypatch.setattr(ur, "urlopen", fake)
    gemini_writer._gemini_direct("p")
    assert "secret-key" not in captured["url"] and captured["headers"].get("X-goog-api-key") == "secret-key"


def test_one_short_per_run_three_windows_stays_under_the_five_upload_cap():
    wf = WORKFLOW.read_text(encoding="utf-8")
    crons = re.findall(r'^\s*- cron: "([^"]+)"', wf, re.M)
    assert crons == []
    assert "workflow_dispatch:" in wf
    runs_per_day = 3  # external cron-job.org schedule
    per_run = int(re.search(r'MAX_NICHE_UPLOADS_PER_RUN: "(\d+)"', wf).group(1))
    cap = int(re.search(r'YOUTUBE_DAILY_UPLOAD_LIMIT: "(\d+)"', wf).group(1))
    assert "--count 1" in wf and per_run == 1 and NEWS["daily_count"] == 1
    assert runs_per_day * per_run == 3 <= cap == 5
    assert 'min(1, int(os.environ.get("MAX_NICHE_UPLOADS_PER_RUN", "1")))' in wf


def test_sanitize_headline_never_cuts_mid_word():
    long = " ".join(["Rockstar"] * 40)
    out = sanitize_headline(long)
    assert len(out) <= 180 and all(w == "Rockstar" for w in out.split())


class _Card:
    def __init__(self, title, summary=""): self.title, self.summary = title, summary


def test_fallback_is_complete_sentences_without_robotic_filler():
    for title, summary in [("GTA 6 trailer map reveals marina district", "Trailer shows marina district and neon boulevards."),
                           ("GTA 6", ""), ("Rockstar update", "Report")]:
        beats = deterministic_story_script(_Card(title, summary), summary)
        text = " ".join(beats).casefold()
        assert len(beats) == 4
        for bad in ("the source's detail about", "reported material", "source detail", "  "):
            assert bad not in text
        assert all(b.rstrip()[-1] in ".?!" for b in beats) and not any(b.rstrip().endswith(("the", "of", "and", "a", "to")) for b in beats)


def test_niche_workflow_preinstalls_english_spacy_model_before_render():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    installer = Path("scripts/install_niche_runtime.sh").read_text(encoding="utf-8")
    smoke_workflow = Path(".github/workflows/niche-runtime-smoke.yml").read_text(encoding="utf-8")
    command = "bash scripts/install_niche_runtime.sh"
    assert command in workflow and command in smoke_workflow
    assert workflow.index(command) < workflow.index("Build quality-gated 1080p60 Shorts")
    assert "en_core_web_sm-3.8.0-py3-none-any.whl" in installer
    assert 'spacy.load("en_core_web_sm")' in installer
    assert 'torch_version="2.8.0"' in installer
    assert "torch.jit.script" in installer
    assert '--constraint "$constraint_file"' in installer


def test_deprecated_gemini_environment_models_are_migrated_to_3_1():
    assert gemini_model_candidates({
        "GEMINI_MODELS": "gemini-2.5-flash,gemini-2.5-flash-lite"
    }) == ["gemini-3.1-flash", "gemini-3.1-flash-lite"]
