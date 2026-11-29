import io
import json
import urllib.error
import pytest
from app.niche.cards import Card
from app.niche.gemini_writer import _valid_script, gemini_script, deterministic_story_script, get_script_status

SOURCE = (
    "Rockstar confirmed 3 regions for GTA 6: Vice City, Leonida wetlands, and Grassrivers. "
    "The map includes three distinct playable areas, with coastal roads and different terrain."
)

HIDDEN_HOOK = (
    "This Vice City detail changes everything. "
    "But Rockstar confirmed 3 regions, including Vice City and Leonida wetlands, while Grassrivers adds a third distinct area. "
    "Therefore, players may face three very different worlds instead of one familiar city. "
    "Would you explore Vice City first, or choose Leonida's wetlands and Grassrivers?"
)

def test_fact_backed_hidden_detail_hook_passes_four_beat_gate():
    result = _valid_script(HIDDEN_HOOK, source_text=SOURCE)
    assert result is not None
    assert len(result) == 4
    assert result[1].startswith("But ")
    assert result[2].startswith("Therefore")
    assert result[3].endswith("?")

def test_direct_stakes_hook_passes_when_detail_is_source_backed():
    script = (
        "Your console isn't ready for Vice City's three regions. "
        "But Rockstar confirmed 3 regions, including Vice City and Leonida wetlands, while Grassrivers adds a third distinct area. "
        "Therefore, players may face three very different worlds instead of one familiar city. "
        "Would you explore Vice City first, or choose Leonida's wetlands and Grassrivers?"
    )
    assert _valid_script(script, source_text=SOURCE) is not None

def test_record_disbelief_hook_passes_with_exact_source_number():
    source = "Kai completed a GTA speedrun in 3 hours and set a verified world record."
    script = (
        "It took Kai 3 hours to set GTA's speedrun mark. "
        "But the verified GTA attempt lasted 3 hours, despite a final obstacle that nearly ended the run. "
        "Therefore, Kai's achievement reset expectations for the community and made that benchmark look beatable. "
        "Would you chase Kai's speedrun mark, or leave the challenge untouched?"
    )
    assert _valid_script(script, source_text=source) is not None

@pytest.mark.parametrize("opening", [
    "According to a new report, this Vice City detail changes everything.",
    "Reports say this Vice City detail changes everything.",
    "A new article says this Vice City detail changes everything.",
    "This GTA 6 update changes everything for players.",
])
def test_passive_or_boring_news_openings_fail(opening):
    script = HIDDEN_HOOK.replace("This Vice City detail changes everything.", opening)
    assert _valid_script(script, source_text=SOURCE) is None

def test_hook_without_concrete_source_detail_fails():
    script = HIDDEN_HOOK.replace("This Vice City detail changes everything.", "This secret changes everything.")
    assert _valid_script(script, source_text=SOURCE) is None

def test_missing_source_backed_number_fails():
    script = HIDDEN_HOOK.replace("3 regions", "many regions").replace("a third distinct area", "another distinct area").replace("three very different worlds", "many very different worlds")
    assert _valid_script(script, source_text=SOURCE) is None

def test_missing_but_therefore_or_either_or_loop_fails():
    assert _valid_script(HIDDEN_HOOK.replace("But Rockstar", "Rockstar"), source_text=SOURCE) is None
    assert _valid_script(HIDDEN_HOOK.replace("Therefore,", "So,"), source_text=SOURCE) is None
    assert _valid_script(HIDDEN_HOOK.replace("first, or choose", "first, then choose"), source_text=SOURCE) is None
    assert _valid_script(HIDDEN_HOOK.replace("Would you explore Vice City", "Would you explore Leonida"), source_text=SOURCE) is None

def test_prompt_requires_four_beat_viral_structure(monkeypatch):
    captured = {}
    class FakeResponse:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self, _limit):
            return json.dumps({"candidates": [{"content": {"parts": [{"text": "INSUFFICIENT_SOURCE"}]}}]}).encode()
    def fake_urlopen(request, timeout):
        captured["prompt"] = json.loads(request.data)["contents"][0]["parts"][0]["text"]
        return FakeResponse()

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    card = Card(
        "Grand Theft Auto VI map includes three regions",
        "https://stories.example/gta-map",
        "Newswire",
        "2026-11-29",
        summary=SOURCE,
    )
    result = gemini_script(card)
    assert result is not None and len(result) == 4
    assert 78 <= len(" ".join(result).split()) <= 98
    prompt = captured["prompt"]
    assert "78-98 spoken words" in prompt
    assert "exactly FOUR distinct sentences" in prompt
    assert "BEAT 1 HOOK" in prompt
    assert "BEAT 2 TWIST: start with the word 'But'" in prompt
    assert "BEAT 3 PAYOFF: start with 'Therefore'" in prompt
    assert "BEAT 4 DEBATE + LOOP" in prompt
    assert "Never open with 'In today's news'" in prompt
    assert "zero spoken CTAs" in prompt
    status = get_script_status()
    assert status["provider"] == "fallback"
    assert status["http_status"] == 200

def test_unsupported_99_percent_hook_statistic_is_rejected():
    script = HIDDEN_HOOK.replace(
        "This Vice City detail changes everything.",
        "99% of GTA fans missed Leonida's wetlands.",
    )
    assert _valid_script(script, source_text=SOURCE) is None

def test_gta_6_entity_in_stakes_hook_is_not_mistaken_for_an_unsupported_stat():
    script = HIDDEN_HOOK.replace(
        "This Vice City detail changes everything.",
        "Your console isn't ready for GTA 6's Vice City map.",
    ).replace(
        "Would you explore Vice City first, or choose Leonida's wetlands and Grassrivers?",
        "Would you explore Vice City first, or choose Leonida's wetlands and Grassrivers?",
    )
    assert _valid_script(script, source_text=SOURCE) is not None

def test_gemini_404_falls_back_from_restricted_legacy_model(monkeypatch):
    calls = []
    class FakeResponse:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self, _limit):
            return json.dumps({"candidates": [{"content": {"parts": [{"text": HIDDEN_HOOK}]}}]}).encode()

    def fake_urlopen(request, timeout):
        calls.append(request.full_url)
        if "gemini-2.5-flash" in request.full_url:
            raise urllib.error.HTTPError(request.full_url, 404, "Not Found", {}, io.BytesIO(b'{"error":{"status":"NOT_FOUND"}}'))
        return FakeResponse()

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    card = Card("Grand Theft Auto VI map includes three regions",
                "https://stories.example/gta-map", "Newswire", "2026-11-29",
                summary=SOURCE)
    result = gemini_script(card)
    assert result is not None
    assert len(calls) == 2
    assert "gemini-2.5-flash" in calls[0]
    assert "gemini-2.0-flash" in calls[1]


def test_deterministic_fallback_produces_story_first_78_to_98_word_script():
    card = Card("GTA 6 Vice City map details", "https://stories.example/map", "Newswire", "2026-11-29", summary=SOURCE)
    result = deterministic_story_script(card, source_text=SOURCE)
    assert result is not None
    assert len(result) == 4
    assert 78 <= len(" ".join(result).split()) <= 98
    assert result[0].startswith("This hidden")
    assert result[1].startswith("But ")
    assert result[2].startswith("Therefore")
    assert result[3].endswith("?")
    assert len({line.casefold() for line in result}) == 4
    script = " ".join(result).casefold()
    assert "unverified" not in script
    assert "documented detail from assumptions" not in script
    from app.niche.story_quality import hook_explanation_overlap
    assert hook_explanation_overlap(result[0], result[1]) < 0.20

def test_all_free_providers_capped_uses_deterministic_story(monkeypatch):
    for key in ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY",
                "FREE_LLM_API_KEY", "FREE_LLM_ROUTER_URL"):
        monkeypatch.delenv(key, raising=False)
    card = Card("GTA 6 Vice City map includes three regions",
                "https://stories.example/gta-map", "Newswire", "2026-11-29",
                summary=SOURCE)
    result = gemini_script(card, source_text=SOURCE)
    assert result is not None
    assert 78 <= len(" ".join(result).split()) <= 98


@pytest.mark.parametrize("failure_detail", ["gemini:HTTP_429", "gemini:HTTP_503", "gemini:TimeoutError"])
def test_provider_outage_uses_four_beat_deterministic_fallback(monkeypatch, failure_detail):
    from app.niche.provider_router import RouteResult
    monkeypatch.setattr(
        "app.niche.provider_router.generate_with_failover",
        lambda *_args, **_kwargs: RouteResult("local-rss", "deterministic", None, "FALLBACK", failure_detail),
    )
    card = Card(
        "GTA 6 Vice City map includes three regions",
        "https://stories.example/gta-map",
        "Newswire",
        "2026-11-29",
        summary=SOURCE,
    )
    result = gemini_script(card, source_text=SOURCE)
    assert result is not None and len(result) == 4
    assert result[1].startswith("But ")
    assert result[2].startswith("Therefore")
    assert result[3].endswith("?")
    assert 78 <= len(" ".join(result).split()) <= 98
