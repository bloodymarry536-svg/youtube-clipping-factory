import json
from app.niche.cards import Card
from app.niche.gemini_writer import _valid_script, gemini_script

CARD=Card("Grand Theft Auto VI draws rave reviews after trailer reveal",
          "https://example.com/story","Newswire","2026-11-28",
          summary="Rockstar confirms three playable regions including Vice City and the Leonida wetlands. The trailer lasts two minutes and thirty seconds. Fall 2027 remains the release window.")
SCRIPT=("Rockstar's latest Grand Theft Auto VI trailer confirms three playable regions, including Vice City, "
        "the Leonida wetlands, and Grassrivers, a rural wetland area. The footage runs for two minutes and "
        "thirty seconds, with coastal roads, new vehicle classes, and a fall 2027 release window. "
        "Which region deserves the next gameplay reveal?")

def test_validator_accepts_unique_source_backed_50_to_60_word_script():
    result=_valid_script(SCRIPT,source_text=CARD.title+" "+CARD.summary+" coastal roads vehicle classes Grassrivers")
    assert result and 50<=len(" ".join(result).split())<=60

def test_validator_strips_spoken_cta_and_rejects_duplicate_opening_hook():
    result=_valid_script(SCRIPT+" Hit like and subscribe now.",source_text=CARD.title+" "+CARD.summary)
    assert result and "subscribe" not in " ".join(result).lower()
    repeated=SCRIPT.replace("Which region deserves the next gameplay reveal?","Rockstar's latest Grand Theft Auto VI trailer confirms three playable regions?")
    assert _valid_script(repeated,source_text=CARD.title+" "+CARD.summary) is None

def test_missing_gemini_key_fails_soft(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY",raising=False)
    assert gemini_script(CARD,source_text=CARD.summary) is None

def test_prompt_receives_article_body_and_strict_timing(monkeypatch):
    import app.niche.gemini_writer as writer
    monkeypatch.setenv("GEMINI_API_KEY","test-key")
    captured={}
    class Response:
        def __enter__(self): return self
        def __exit__(self,*args): return None
        def read(self,size): return json.dumps({"candidates":[{"content":{"parts":[{"text":SCRIPT}]}}]}).encode()
    def fake(req,timeout):
        captured["prompt"]=json.loads(req.data)["contents"][0]["parts"][0]["text"]
        return Response()
    monkeypatch.setattr(writer.urllib.request,"urlopen",fake)
    result=writer.gemini_script(CARD,source_text="ARTICLE BODY: three regions, a two minute trailer and fall 2027.")
    assert result
    assert "ARTICLE BODY: three regions" in captured["prompt"]
    assert "20-22 second" in captured["prompt"] and "50-60 spoken words" in captured["prompt"]
