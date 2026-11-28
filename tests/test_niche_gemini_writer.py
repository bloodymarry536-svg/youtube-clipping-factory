import json
from urllib.error import HTTPError
from app.niche.cards import Card
from app.niche.commentary import debate_question
from app.niche.gemini_writer import LIKE_CTA, SHARE_CTA, _valid_script, gemini_script

CARD=Card("GTA 6 reveals a hidden Leonida map mystery involving Lucia and Jason",
          "https://example.com/story","Newswire","2026-11-28",
          summary="A newly documented map detail may connect two locations. The source does not confirm a hidden mission.")
HOOK="DON'T SCROLL PAST THIS."

def good_script():
    return "\\n".join([
        HOOK+" A tiny Leonida detail could change how fans read the map.",
        "The source describes a possible connection between two locations, but it does not confirm a secret mission.",
        "Look closely at the route and the surrounding clues before treating speculation as fact.",
        LIKE_CTA,
        debate_question(CARD),
        SHARE_CTA,
        HOOK,
    ])

def test_gemini_validator_accepts_72_to_82_word_script_with_required_beats():
    result=_valid_script(good_script(),HOOK,debate_question(CARD))
    assert result and 72 <= len(" ".join(result).split()) <= 82

def test_gemini_validator_rejects_missing_share_or_loop():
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
