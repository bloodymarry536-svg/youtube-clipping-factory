import json
from urllib.error import HTTPError
from app.niche.cards import Card
from app.niche.commentary import debate_question
from app.niche.gemini_writer import LIKE_CTA, SHARE_CTA, _valid_script, gemini_script

CARD=Card("GTA 6 reveals a hidden Leonida map mystery involving Lucia and Jason",
          "https://example.com/story","Newswire","2026-11-28",
          summary="A newly documented map detail may connect two locations. The source does not confirm a hidden mission.")
HOOK="GTA FANS, THIS DETAIL MATTERS."

def good_script():
    return "\n".join([
        HOOK+" A hidden Leonida clue may connect two map locations.",
        "The source hints at a route, not a confirmed secret mission.",
        "Check the clues carefully before treating fan theories as fact. Think twice.",
        LIKE_CTA,
        debate_question(CARD),
        SHARE_CTA,
        "And that detail is exactly why the next reveal matters.",
    ])

def test_gemini_validator_accepts_unique_62_to_82_word_script_with_required_beats():
    result=_valid_script(good_script(),HOOK,debate_question(CARD))
    assert result and 62 <= len(" ".join(result).split()) <= 82

def test_gemini_validator_rejects_missing_share_or_duplicate_hook():
    broken=good_script().replace(SHARE_CTA,"Send this to a friend.")
    assert _valid_script(broken,HOOK,debate_question(CARD)) is None

def test_missing_gemini_key_uses_fallback_without_network(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY",raising=False)
    assert gemini_script(CARD,HOOK) is None

def test_gemini_http_rate_limit_fails_soft(monkeypatch):
    import app.niche.gemini_writer as writer
    monkeypatch.setenv("GEMINI_API_KEY","test-key")
    def limited(*args,**kwargs):
        raise HTTPError("https://example.com",429,"rate limited",{},None)
    monkeypatch.setattr(writer.urllib.request,"urlopen",limited)
    assert gemini_script(CARD,HOOK) is None


def test_gemini_prompt_receives_season_arc_and_episode_beat(monkeypatch):
    import app.niche.gemini_writer as writer
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    captured = {}
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return None
        def read(self, size=-1):
            return json.dumps({"candidates": [{"content": {"parts": [{"text": good_script()}]}}]}).encode()
    def fake_urlopen(req, timeout):
        captured["body"] = json.loads(req.data)
        return Response()
    monkeypatch.setattr(writer.urllib.request, "urlopen", fake_urlopen)
    context = {"episode_label": "S1 Ep.3", "episode_beat": "First twist",
               "beat_instruction": "Reframe the clue", "story_arc": "The mystery began in Leonida.",
               "next_season_teaser": ""}
    result = writer.gemini_script(CARD, HOOK, season_context=context)
    prompt = captured["body"]["contents"][0]["parts"][0]["text"]
    assert result
    assert "S1 Ep.3" in prompt and "First twist" in prompt
    assert "The mystery began in Leonida." in prompt
