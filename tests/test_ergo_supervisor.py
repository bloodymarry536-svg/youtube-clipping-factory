import io
import json
from urllib.error import HTTPError
import pytest
from scripts import ergo_supervisor as ergo


def test_dry_run_is_offline_even_with_key():
    class NoCalls:
        def open(self, *args, **kwargs):
            raise AssertionError("Dry run must not use network")
    result = ergo.diagnose("final_render", "missing_audio", 42,
                           environ={"AI_GATEWAY_API_KEY": "secret"}, opener=NoCalls())
    assert result["status"] == "dry_run"
    assert "secret" not in json.dumps(result)
    assert result["request"]["model"] == ergo.MODEL
    assert result["request"]["max_tokens"] == 1024


@pytest.mark.parametrize("stage,symptom,seconds", [
    ("unknown stage", "timeout", 1), ("final_render", "raw log", 1),
    ("final_render", "timeout", -1), ("final_render", "timeout", True),
])
def test_only_bounded_structured_input(stage, symptom, seconds):
    with pytest.raises(ValueError):
        ergo.payload(stage, symptom, seconds)


def test_live_requires_budget_confirmation():
    with pytest.raises(ValueError):
        ergo.diagnose("final_render", "timeout", 20, live=True,
                       environ={"AI_GATEWAY_API_KEY": "secret"})


def test_live_one_call_and_advice_only():
    class Fake:
        calls = 0
        def open(self, request, timeout):
            self.calls += 1
            assert request.full_url == ergo.URL
            assert request.get_header("Authorization") == "Bearer secret"
            assert b"secret" not in request.data
            assert timeout == 60
            return io.BytesIO(json.dumps({
                "choices": [{"message": {"content": "Inspect streams"}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 20},
            }).encode())
    fake = Fake()
    result = ergo.diagnose("final_render", "missing_audio", 20, live=True, opener=fake,
                           environ={"AI_GATEWAY_API_KEY": "secret", "ERGO_BUDGET_CONFIRMED": "1"})
    assert fake.calls == 1
    assert result["status"] == "advisory_only"
    assert result["advice"] == "Inspect streams"
    assert result["usage"]["completion_tokens"] == 20


def test_credit_exhausted_no_retry():
    class Fake:
        calls = 0
        def open(self, request, timeout):
            self.calls += 1
            raise HTTPError(ergo.URL, 402, "private response", {}, None)
    fake = Fake()
    result = ergo.diagnose("quality_gate", "quality_rejected", 10, live=True, opener=fake,
                           environ={"AI_GATEWAY_API_KEY": "secret", "ERGO_BUDGET_CONFIRMED": "1"})
    assert fake.calls == 1
    assert result == {"status": "unavailable", "http_status": 402}
