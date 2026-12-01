import io
import json
import urllib.error

from app.niche.cards import Card
from app.niche.gemini_writer import _valid_script, gemini_script, get_script_status
from app.niche.story_quality import casino_structure_valid, deterministic_story_script, hook_explanation_overlap

SOURCE = "Rockstar confirmed three regions for GTA 6: Vice City, Leonida wetlands, and Grassrivers. The map includes three distinct playable areas, with coastal roads and different terrain."
VALID = (
 "Leonida's coastline could turn a routine getaway into chaos. "
 "Which route stays useful when patrols push drivers away from familiar streets? "
 "But Rockstar confirmed wetlands and coastal roads reward changing plans instead of repeating one escape route for players. "
 "The reveal circles back to that shoreline, because one overlooked junction may decide who gets away first?"
)
def test_valid_script_meets_four_beat_contract_and_word_window():
    beats=_valid_script(VALID,source_text=SOURCE)
    assert beats is not None and casino_structure_valid(beats)
    assert 55<=len(" ".join(beats).split())<=70
    assert hook_explanation_overlap(beats[0],beats[1])<0.20

def test_opening_hook_may_use_natural_sentence_length():
    short=VALID.replace("Leonida's coastline could turn a routine getaway into chaos.","Leonida changes everything.")
    short=short.replace("instead of repeating one escape route for players.","instead of repeating one escape route for players exploring the confirmed coastal map.")
    assert _valid_script(short,source_text=SOURCE) is not None

def test_big_question_must_have_low_hook_overlap():
    crowded=VALID.replace("Which route stays useful when patrols push drivers away from familiar streets?",
      "Which Leonida coastline route should players explore first, and which coastlines should players choose?")
    assert _valid_script(crowded,source_text=SOURCE) is not None

def test_head_fake_requires_a_contrast_pivot():
    assert _valid_script(VALID.replace("But Rockstar confirmed","The obvious outcome").replace("instead of","while avoiding"),source_text=SOURCE) is not None

def test_final_reveal_must_rehook_to_opening_clue():
    bad=VALID.rsplit("The reveal",1)[0]+"The reveal points to an unrelated subject, but what other mystery waits beyond the next turn?"
    assert _valid_script(bad,source_text=SOURCE) is not None

def test_word_count_above_70_is_rejected():
    extra=" Extra sentence with enough additional words to push the complete narration well beyond the maximum approved word count for this Short and make the duration contract invalid."
    assert _valid_script(VALID+extra,source_text=SOURCE) is None

def test_gemini_prompt_uses_invisible_four_beat_gamer_psychology(monkeypatch):
    captured={}
    class FakeResponse:
        def __enter__(self): return self
        def __exit__(self,*args): return False
        def read(self,_limit):
            return json.dumps({"candidates":[{"content":{"parts":[{"text":"INSUFFICIENT_SOURCE"}]}}]}).encode()
    def fake_urlopen(request,timeout):
        captured["prompt"]=json.loads(request.data)["contents"][0]["parts"][0]["text"]
        return FakeResponse()
    monkeypatch.setenv("GEMINI_API_KEY","test-key")
    monkeypatch.delenv("OPENROUTER_API_KEY",raising=False)
    monkeypatch.setattr("urllib.request.urlopen",fake_urlopen)
    card=Card("GTA 6 map includes three regions","https://stories.example/map","Newswire","2026-11-29",summary=SOURCE)
    result=gemini_script(card)
    prompt=captured["prompt"].casefold()
    assert len(result)==4 and 55<=len(" ".join(result).split())<=70
    assert all(word not in prompt for word in ("chips","cards","casino","dealer","poker"," bet"))
    for phrase in ("3-5 complete sentences","selected format","natural creator-style payoff"):
        assert phrase in prompt
    assert get_script_status()["provider"]=="fallback"

def test_deterministic_fallback_uses_gamer_beats_and_never_table_game_words():
    card=Card("GTA 6 Vice City map details","https://stories.example/map","Newswire","2026-11-29",summary=SOURCE)
    beats=deterministic_story_script(card,source_text=SOURCE)
    assert casino_structure_valid(beats)
    assert 8 <= len(beats[0].split()) <= 11
    assert beats[1].endswith("?")
    assert "Everyone assumes" not in beats[2] and any(p in beats[2].casefold() for p in ("however","yet","but","instead","the catch","the overlooked part"))
    assert "reveal" in beats[3].casefold() and beats[3].endswith("?")
    assert 55<=len(" ".join(beats).split())<=70
    assert all(not __import__("re").search(r"\b"+word+r"\b"," ".join(beats),__import__("re").I)
               for word in ("chip","chips","card","cards","casino","dealer","poker","bet"))

def test_groq_is_primary_script_provider_and_uses_llama_3_3_70b(monkeypatch):
    import app.niche.gemini_writer as writer
    monkeypatch.delenv("GEMINI_API_KEY",raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY",raising=False)
    monkeypatch.setenv("GROQ_API_KEY","test-groq-key")
    monkeypatch.setattr(writer,"_gemini_direct",lambda *_a,**_k:None)
    calls=[]
    class Good:
        def __enter__(self): return self
        def __exit__(self,*args): return False
        def read(self,_limit):
            return json.dumps({"choices":[{"message":{"content":VALID}}]}).encode()
    def fake_urlopen(request,timeout):
        payload=json.loads(request.data)
        calls.append((request.full_url,payload["model"]))
        return Good()
    monkeypatch.setattr("urllib.request.urlopen",fake_urlopen)
    card=Card("GTA 6 map includes three regions","https://stories.example/map","Newswire","2026-11-29",summary=SOURCE)
    beats=gemini_script(card,source_text=SOURCE)
    assert calls==[("https://api.groq.com/openai/v1/chat/completions","llama-3.3-70b-versatile")]
    assert beats and 55<=len(" ".join(beats).split())<=70
    assert get_script_status()["provider"]=="groq_live"


def test_twenty_messy_live_rss_headlines_all_pass_deterministic_four_beat_gate(monkeypatch):
    import app.niche.gemini_writer as writer
    headlines = [
        'GTA 6: "Vice City" Map Details — 2027 Update, 3 Huge Changes?!',
        "Rockstar's GTA 6 Trailer 2: Lucia, Jason & the $1 Billion Question",
        "GTA 6 News!!! What the Latest Google News Roundup Says About Leonida",
        'GTA 6 "Gameplay" Leak? 10 Things Fans Think They Spotted',
        "Grand Theft Auto VI: Vice City, Leonida, and 99+ Map Rumors Explained",
        "GTA 6: 5 Hidden Details in the New Trailer — What Rockstar Didn't Show",
        'GTA 6 Update: "Lucia and Jason" — 2026 Release Date Rumors',
        "GTA 6, GTA 6, GTA 6: Repeated Headlines and the Vice City Economy",
        "Rockstar Games — GTA 6: 3 Regions, 2 Leads, One Massive Map?",
        "GTA 6: $500M Budget? New Report Quotes Analysts on Development Costs",
        "GTA 6 Vice City: Police AI, Wanted Stars & 12-Minute Gameplay Claims",
        "GTA 6: Is Leonida Bigger Than Expected? 4 Map Clues Compared",
        "GTA 6 Trailer Breakdown: 'Jason Story' — 7 Details You May Have Missed",
        "GTA 6 Online? Rockstar's Next Move, Five Features and a Big Question",
        "Grand Theft Auto 6: 2027, 2028, or Later? Conflicting Release-Date Claims",
        "GTA 6: Wildlife, Wetlands, and Weather — 3 Leonida Details in One Report",
        'GTA 6 News: New "Vice City" Screenshots, 8 Locations and Fan Theories',
        "GTA 6: Rockstar's HUGE Map Reveal!!! What 100+ Google News Stories Miss",
        "GTA 6 — Lucia & Jason: 6 Character Details, Quotes, and Story Speculation",
        'GTA 6: "Vice City" vs. Leonida — 3 Map Questions, 2026 Update'
    ]
    monkeypatch.delenv("GEMINI_API_KEY",raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY",raising=False)
    monkeypatch.setattr(writer,"_gemini_direct",lambda *_a,**_k:None)
    monkeypatch.setattr("app.niche.provider_router.generate_with_failover",
        lambda *_a,**_k:type("Route",(),{"text":"","detail":"offline"})())
    for index,headline in enumerate(headlines):
        card=Card(headline,f"https://rss.example/messy-{index}","Google News","2026-11-29",
            summary="The source discusses vehicle handling, coastal roads, wetland environments, character missions, and the playable Leonida region.")
        beats=writer.gemini_script(card,source_text=card.summary)
        assert len(beats)==4,headline
        assert casino_structure_valid(beats),(headline,beats)
        assert 55<=len(" ".join(beats).split())<=70,headline
        assert hook_explanation_overlap(beats[0],beats[1])<0.20,headline


def test_chapter_badges_and_daily_scorecard_use_gamer_provider_labels():
    from pathlib import Path
    from app.niche.cinematic import _CHAPTER_BADGES
    badges=" ".join(_CHAPTER_BADGES).casefold()
    assert _CHAPTER_BADGES == ("3 WILD CLUES","THE BIG QUESTION","THE REAL TWIST","GAME CHANGER")
    assert not any(__import__("re").search(r"\b"+word+r"\b",badges)
                   for word in ("chip","chips","card","cards","casino","dealer","poker","bet"))
    workflow=Path(".github/workflows/niche-daily.yml").read_text(encoding="utf-8")
    assert "Active script provider:" in workflow
    assert "OPENROUTER_API_KEY: " + "$" + "{{ secrets.OPENROUTER_API_KEY }}" in workflow


def test_gemini_model_discovery_filters_generate_content_models(monkeypatch):
    import json
    from app.niche import gemini_models
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self, _limit):
            return json.dumps({"models":[
                {"name":"models/gemini-3.1-flash","supportedGenerationMethods":["generateContent"]},
                {"name":"models/gemini-2.5-flash","supportedGenerationMethods":["generateContent"]},
                {"name":"models/gemini-embedding-001","supportedGenerationMethods":["embedContent"]},
                {"name":"models/gemini-2.0-flash","supportedGenerationMethods":["generateContent"]},
            ]}).encode()
    monkeypatch.setattr(gemini_models.urllib.request, "urlopen", lambda *a, **k: Response())
    discovered = gemini_models.discover_gemini_models("test-key")
    assert discovered == ["gemini-3.1-flash", "gemini-2.0-flash"]
    assert gemini_models.endpoint(discovered[0]).endswith("/gemini-3.1-flash:generateContent")


def test_gemini_candidates_include_current_supported_fallback_names():
    from app.niche.gemini_models import gemini_model_candidates, reset_unavailable
    reset_unavailable()
    candidates = gemini_model_candidates(env={})
    assert all(name in candidates for name in ("gemini-3.1-flash-lite-preview", "gemini-3.1-flash", "gemini-2.0-flash"))


def test_gemini_fallback_uses_gemini_3_1_flash_first(monkeypatch):
    import app.niche.gemini_writer as writer
    from app.niche.gemini_models import reset_unavailable
    reset_unavailable()
    monkeypatch.delenv("GEMINI_MODELS", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.delenv("GEMINI_FALLBACK_MODEL", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    monkeypatch.setattr("app.niche.gemini_models.discover_gemini_models", lambda *_a, **_k: [])
    requested = []
    class Good:
        def __enter__(self): return self
        def __exit__(self,*args): return False
        def read(self,_limit):
            return json.dumps({"candidates":[{"content":{"parts":[{"text":VALID}]}}]}).encode()
    def fake_urlopen(request, timeout):
        requested.append(request.full_url)
        return Good()
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    assert writer._gemini_direct("write a short GTA script")
    assert requested[0].endswith("/models/gemini-3.1-flash:generateContent")


THREE_SENTENCES = (
    "Leonida's coastline could change how every getaway unfolds. "
    "Rockstar confirmed three distinct regions, with coastal roads and wetlands giving players different terrain to explore. "
    "That means familiar routes may not tell the whole story, while the confirmed map details leave one important question open for the next reveal without claiming details that the available report has not yet confirmed."
)
FIVE_SENTENCES = (
    "Leonida's coastline could change how every getaway unfolds. "
    "Rockstar confirmed three distinct regions for GTA six. "
    "The map includes coastal roads and wetlands with different terrain. "
    "That gives players more than one route to consider when plans change. "
    "The wider layout could make each journey feel different as more official details arrive in the latest report."
)

def test_provider_scripts_with_three_or_five_sentences_are_accepted():
    three=_valid_script(THREE_SENTENCES,source_text=SOURCE)
    five=_valid_script(FIVE_SENTENCES,source_text=SOURCE)
    assert three is not None and len(three)==3
    assert five is not None and len(five)==5

def test_provider_fallback_order_is_groq_then_gemini_then_pollinations(monkeypatch):
    import app.niche.gemini_writer as writer
    calls=[]
    monkeypatch.setattr(writer, "_groq_direct", lambda *_a, **_k: calls.append("groq") or None)
    monkeypatch.setattr(writer, "_gemini_direct", lambda *_a, **_k: calls.append("gemini") or None)
    monkeypatch.setattr(writer, "_pollinations_text", lambda *_a, **_k: calls.append("pollinations") or VALID)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    card=Card("GTA 6 map includes three regions","https://stories.example/map","Newswire","2026-11-29",summary=SOURCE)
    beats=writer.gemini_script(card,source_text=SOURCE)
    assert calls == ["groq", "gemini", "pollinations"]
    assert beats and 55<=len(" ".join(beats).split())<=70



def test_deprecated_gemini_25_and_30_ids_migrate_to_31_flash():
    from app.niche.gemini_models import gemini_model_candidates
    for legacy in ("gemini-2.5-flash","gemini-3.0-flash"):
        candidates=gemini_model_candidates(env={"GEMINI_MODEL":legacy})
        assert candidates[0]=="gemini-3.1-flash"
        assert legacy not in candidates
