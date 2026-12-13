import copy
import json
from datetime import date

import pytest
from app.niche.fiction import generate_fiction_cards
from app.niche.screenplay import validate_screenplay


def example():
    return [
        [
            dict(text="In this fictional GTA mystery, a mechanic finds a car that refuses to start.", emotion="curious", direction="Begin with intrigued energy."),
            dict(text="But listen carefully to what happens next in that garage.", emotion="whisper", direction="Hushed confidential delivery."),
        ],
        [
            dict(text="Every time he turns the key, someone nearby forgets their own name.", emotion="suspenseful", direction="Build tension slowly."),
        ],
        [
            dict(text="Then his brother walks in. Who are you?", emotion="shocked", direction="Stunned disbelief.", sfx=dict(category="impacts", cue="deep cinematic hit", anchor="Who are you", placement="on")),
        ],
        [
            dict(text="He removes the key forever, choosing to remember his brother instead of driving again.", emotion="tender", direction="End softly and sincerely.", sfx=dict(category="emotional", cue="soft chime", anchor="remember his brother", placement="after")),
        ],
    ]


def test_screenplay_canonical_spoken_text():
    script, beats, directions = validate_screenplay(example())
    assert len(beats) == 4
    assert "Who are you?" in script
    assert "Stunned disbelief" not in script
    assert directions[2][0]["sfx"]["anchor"] == "Who are you"


def test_writer_one_request_and_persistent_directions(tmp_path):
    journal = tmp_path / "history.json"
    requests = []
    def provider(prompt):
        requests.append(prompt)
        return json.dumps(dict(title="The car that stole names", beats=example()))
    card = generate_fiction_cards(date(2026,12,12), [], history_path=journal,
                                 provider=provider, emotional_screenplay=True)[0]
    assert len(requests) == 1
    assert "optional sfx" in requests[0]
    assert "Exactly four declarative sentences" not in requests[0]
    saved = json.loads(journal.read_text())[0]
    assert saved["script"] == card.summary
    assert saved["screenplay"][2][0]["emotion"] == "shocked"
    assert saved["screenplay"][2][0]["sfx"]["category"] == "impacts"


@pytest.mark.parametrize("kind", ["anchor", "emotion", "category", "path", "markup", "duplicate_anchor"])
def test_reject_invalid_direction_contract(kind):
    beats = copy.deepcopy(example())
    segment = beats[2][0]
    if kind == "anchor":
        segment["sfx"]["anchor"] = "not spoken"
    elif kind == "emotion":
        segment["emotion"] = "unknown"
    elif kind == "category":
        segment["sfx"]["category"] = "unknown"
    elif kind == "path":
        segment["sfx"]["cue"] = "/tmp/file.wav"
    elif kind == "markup":
        segment["text"] += " [whisper]"
    else:
        segment["text"] += " Who are you?"
    with pytest.raises(ValueError):
        validate_screenplay(beats)


def test_reject_more_than_three_cues():
    beats = example()
    for index in (0,1):
        segment = beats[index][0]
        segment["sfx"] = dict(category="suspense", cue="soft riser", anchor=segment["text"], placement="before")
    with pytest.raises(ValueError, match="Maximum three"):
        validate_screenplay(beats)


def test_directed_writer_has_bounded_larger_response_budget(monkeypatch, tmp_path):
    from app.niche import provider_router
    seen = []
    def route(prompt, *, request_fn, timeout, openrouter_free_router):
        assert openrouter_free_router and timeout == 30
        seen.append(request_fn.keywords["max_tokens"])
        return provider_router.RouteResult("openrouter", "test:free",
            json.dumps(dict(title="The car that stole names", beats=example())), "OK")
    monkeypatch.setattr(provider_router, "generate_with_failover", route)
    cards = generate_fiction_cards(date(2026,12,12), [], history_path=tmp_path/"journal.json",
                                   emotional_screenplay=True)
    assert cards and seen == [900]


def test_directed_writer_surfaces_provider_failure_without_retry(monkeypatch, tmp_path, caplog):
    from app.niche import provider_router
    calls = []
    def route(prompt, *, request_fn, timeout, openrouter_free_router):
        assert openrouter_free_router and timeout == 30
        calls.append(prompt)
        return provider_router.RouteResult("local-rss", "deterministic", None,
                                           "FALLBACK", "openrouter:HTTP_429")
    monkeypatch.setattr(provider_router, "generate_with_failover", route)
    journal = tmp_path/"journal.json"
    with pytest.raises(RuntimeError, match="openrouter:HTTP_429"):
        generate_fiction_cards(date(2026,12,12), [], history_path=journal, emotional_screenplay=True)
    assert len(calls) == 1
    assert not journal.exists()
    assert "openrouter:HTTP_429" in caplog.text


@pytest.mark.parametrize("payload,code", [
    ({}, "MissingCompletion"),
    ({"choices": [{"message": {"content": None}}]}, "EmptyCompletion"),
    ({"choices": [{"message": {"content": "  "}}]}, "EmptyCompletion"),
    ({"choices": [{"finish_reason": "length", "message": {"content": "partial"}}]}, "TruncatedCompletion"),
    ({"choices": [{"finish_reason": "content_filter", "message": {"content": None}}]}, "RefusedCompletion"),
])
def test_chat_completion_missing_text_has_safe_diagnostic(payload, code):
    from app.niche.provider_router import _completion_text
    with pytest.raises(ValueError, match=code):
        _completion_text(payload)


def test_free_router_requests_json_and_returns_only_final_text(monkeypatch):
    from app.niche import provider_router
    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self, size):
            return json.dumps({"choices": [{"finish_reason": "stop", "message": {
                "content": '{"title":"example"}', "reasoning": "not narration"}}]}).encode()
    def urlopen(request, timeout):
        body = json.loads(request.data)
        assert body["model"] == "openrouter/free"
        assert body["max_tokens"] == 900
        assert body["response_format"] == {"type": "json_object"}
        assert body["provider"]["require_parameters"] is True
        assert body["reasoning"]["enabled"] is False
        return Response()
    monkeypatch.setattr(provider_router.urllib.request, "urlopen", urlopen)
    assert provider_router._request("openrouter", "openrouter/free", "Write JSON", 30, max_tokens=900) == '{"title":"example"}'


def test_directed_writer_retry_reports_safe_exact_gate(monkeypatch, tmp_path, caplog):
    calls = []
    bad = example()
    bad[2][0]["sfx"]["anchor"] = "missing spoken anchor"
    def provider(prompt):
        calls.append(prompt)
        beats = bad if len(calls) == 1 else example()
        return json.dumps(dict(title="The car that stole names", beats=beats))
    result = generate_fiction_cards(date(2026,12,12), [], history_path=tmp_path/"journal.json",
                                    provider=provider, emotional_screenplay=True)
    assert result and len(calls) == 2
    assert "Shape example" in calls[0]
    assert "SFX anchor must occur exactly once in its segment" in calls[1]
    assert "SFX anchor must occur exactly once in its segment" in caplog.text
    assert "missing spoken anchor" not in caplog.text


@pytest.mark.parametrize("too_long", [True, False])
def test_word_count_repair_keeps_draft_and_measured_counts(tmp_path, caplog, too_long):
    from app.niche.screenplay import ScreenplayWordCountError
    bad = example()
    if too_long:
        bad[0][0]["text"] += " The mysterious car rattles loudly whenever anyone approaches the abandoned garage. Every passing stranger hears the same strange noise echoing across the street."
    else:
        bad[0][1]["text"] = "Listen."
        bad[1][0]["text"] = "The key erases names."
        bad[3][0]["text"] = "He decides to remember his brother."
    with pytest.raises(ScreenplayWordCountError) as info:
        validate_screenplay(bad)
    measured = info.value.total
    calls = []
    def provider(prompt):
        calls.append(prompt)
        return json.dumps(dict(title="The car that stole names", beats=bad if len(calls) == 1 else example()))
    result = generate_fiction_cards(date(2026,12,12), [], history_path=tmp_path/"journal.json",
                                    provider=provider, emotional_screenplay=True)
    assert result and len(calls) == 2
    assert f"measured {measured} words" in calls[1]
    assert "Preserve the premise" in calls[1]
    assert ("Shorten" if too_long else "Expand") in calls[1]
    assert f"measured {measured} words" in caplog.text


def test_story_first_review_does_not_force_footage(tmp_path, monkeypatch):
    from app.niche import drive_fiction_preview
    def deny(*args, **kwargs):
        pytest.fail("Story review must not require footage selection")
    monkeypatch.setattr(drive_fiction_preview, "select_candidates", deny)
    calls = []
    def provider(prompt):
        calls.append(prompt)
        return json.dumps(dict(title="The car that stole names", beats=example()))
    cards = generate_fiction_cards(date(2026,12,12), [{"id":"unrelated", "name":"ocean.mp4"}],
                                   history_path=tmp_path/"journal.json", provider=provider,
                                   emotional_screenplay=True, story_first=True)
    assert cards and len(calls) == 1
    assert "STORY FIRST" in calls[0]
    assert "Every beat must follow causally" in calls[0]
    assert "Footage hints are optional inspiration" in calls[0]
    assert "Before writing, pick concrete subjects" not in calls[0]
    assert "Never invent a visual subject" not in calls[0]
