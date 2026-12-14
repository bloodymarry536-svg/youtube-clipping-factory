import urllib.error
from datetime import datetime, timezone
from pathlib import Path

from app.niche import provider_router as router


NOW = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)


def _http_error(code):
    return urllib.error.HTTPError("https://provider.invalid", code, "limited", {}, None)


def test_http_429_locks_provider_and_switches_to_next_free_provider(tmp_path, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini")
    monkeypatch.setenv("GROQ_API_KEY", "test-groq")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    calls = []

    def fake(provider, model, prompt, timeout):
        calls.append((provider, model))
        if provider == "gemini":
            raise _http_error(429)
        return "But a deterministic test response."

    result = router.generate_with_failover("prompt", ledger_path=tmp_path / "quota.sqlite3",
                                           request_fn=fake, now=NOW)
    assert result.provider == "groq"
    assert result.text == "But a deterministic test response."
    assert calls[0][0] == "gemini"
    assert calls[1][0] == "groq"
    state = router.provider_state("gemini", tmp_path / "quota.sqlite3", NOW)
    assert state["last_status"] == "EXHAUSTED"
    assert state["exhausted_until"] is not None


def test_http_402_locks_provider_until_daily_reset(tmp_path, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    calls = []

    def fake(provider, model, prompt, timeout):
        calls.append(provider)
        raise _http_error(402)

    ledger = tmp_path / "quota.sqlite3"
    first = router.generate_with_failover("prompt", ledger_path=ledger,
                                          request_fn=fake, now=NOW)
    second = router.generate_with_failover("prompt", ledger_path=ledger,
                                           request_fn=fake, now=NOW)
    assert first.status == "FALLBACK"
    assert second.status == "FALLBACK"
    assert calls == ["gemini"]
    assert router.provider_state("gemini", ledger, NOW)["last_status"] == "EXHAUSTED"


def test_daily_cap_exhausts_provider_and_uses_local_rss_fallback(tmp_path, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini")
    monkeypatch.setenv("FREE_GEMINI_DAILY_CAP", "1")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    ledger = tmp_path / "quota.sqlite3"
    result = router.generate_with_failover(
        "prompt", ledger_path=ledger,
        request_fn=lambda *_: "first response", now=NOW)
    assert result.status == "OK"
    fallback = router.generate_with_failover(
        "prompt", ledger_path=ledger,
        request_fn=lambda *_: (_ for _ in ()).throw(AssertionError("must not call provider")),
        now=NOW)
    assert fallback.provider == "local-rss"
    assert fallback.status == "FALLBACK"


def test_kaggle_gpu_weekly_budget_stops_at_1500_minutes(tmp_path):
    ledger = tmp_path / "quota.sqlite3"
    first = router.record_kaggle_minutes(1490, ledger, now=NOW)
    second = router.record_kaggle_minutes(11, ledger, now=NOW)
    assert first["allowed"] is True
    assert first["used_minutes"] == 1490
    assert second["allowed"] is False
    assert second["used_minutes"] == 1490


def test_attached_free_llm_router_is_first_route_when_enabled(tmp_path, monkeypatch):
    monkeypatch.setenv("FREE_LLM_API_KEY", "local-router-key")
    monkeypatch.setenv("FREE_LLM_ROUTER_URL", "http://127.0.0.1:4000/v1")
    monkeypatch.setenv("GEMINI_API_KEY", "direct-gemini")
    calls = []

    def fake(provider, model, prompt, timeout):
        calls.append((provider, model))
        if provider == "free-llm-router":
            return "Upstream router selected a free model."
        raise AssertionError("direct provider should not be needed")

    result = router.generate_with_failover("prompt", ledger_path=tmp_path / "quota.sqlite3",
                                           request_fn=fake, now=NOW)
    assert result.provider == "free-llm-router"
    assert result.text == "Upstream router selected a free model."
    assert calls == [("free-llm-router", "auto:spread")]


def test_scorecard_includes_persisted_free_llm_provider_counters_and_cooldowns(tmp_path):
    state_path = tmp_path / "free-llm-state.json"
    state_path.write_text(__import__("json").dumps({
        "days": {NOW.date().isoformat(): {"by_provider": {
            "groq-cloud": {"requests": 4, "ok": 2, "fail": 2}
        }}},
        "targets": {"groq-cloud|model|key": {
            "cooldown_until": int(NOW.timestamp() * 1000) + 60000
        }}
    }))
    scorecard = router.quota_scorecard(
        tmp_path / "quota.sqlite3", now=NOW, free_llm_state_path=state_path)
    assert "| Free-LLM/groq-cloud | 4 tracked | COOLDOWN | upstream state.json |" in scorecard
    assert "$0.00 Cost Scorecard" in scorecard


def test_openrouter_free_request_has_zero_price_ceiling(monkeypatch):
    import json
    import io
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    def fake(request, timeout):
        body = json.loads(request.data)
        assert body["model"] == "openrouter/free"
        assert body["provider"]["max_price"] == {"prompt": 0, "completion": 0}
        return io.BytesIO(b'{"choices":[{"message":{"content":"original story"}}]}')
    monkeypatch.setattr(router.urllib.request, "urlopen", fake)
    assert router.DEFAULT_MODELS["openrouter"] == ("openrouter/free",)
    assert router._request("openrouter", "openrouter/free", "prompt", 12) == "original story"


def test_free_fiction_route_does_not_fall_back_to_other_providers(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_API_KEY", "not-for-fiction")
    monkeypatch.setenv("GROQ_API_KEY", "not-for-fiction")
    calls = []
    def unavailable(provider, model, prompt, timeout):
        calls.append((provider, model))
        raise urllib.error.HTTPError("https://provider.invalid", 404, "unavailable", {}, __import__("io").BytesIO(b""))
    result = router.generate_with_failover("prompt", ledger_path=tmp_path / "quota.sqlite3",
        request_fn=unavailable, now=NOW, allowed_providers=("openrouter",))
    assert calls == [("openrouter", "openrouter/free")]
    assert result.text is None
    assert result.detail == "openrouter:HTTP_404"


def test_free_router_handles_structured_content(monkeypatch):
    import io
    monkeypatch.setattr(router.urllib.request, "urlopen", lambda *_a, **_k: io.BytesIO(
        b'{"choices":[{"message":{"content":[{"type":"text","text":"story"}]}}]}'))
    assert router._request("openrouter", "openrouter/free", "prompt", 12) == "story"


def test_free_router_null_content_reports_finish_reason(tmp_path, monkeypatch):
    import io
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(router.urllib.request, "urlopen", lambda *_a, **_k: io.BytesIO(
        b'{"choices":[{"finish_reason":"length","message":{"content":null}}]}'))
    result = router.generate_with_failover("prompt", ledger_path=tmp_path / "quota.sqlite3",
        now=NOW, allowed_providers=("openrouter",))
    assert result.text is None
    assert result.detail == "openrouter:ValueError:length"
