import json
from app.niche.cards import Card
from app.niche.gemini_writer import _valid_script, gemini_script, get_script_status
from app.niche.story_quality import casino_structure_valid, deterministic_story_script, hook_explanation_overlap

SOURCE = "Rockstar confirmed three regions for GTA 6: Vice City, Leonida wetlands, and Grassrivers. The map includes three distinct playable areas, with coastal roads and different terrain."
VALID = (
 "Three chips hit the table: the map, vehicle choices, and character loyalties—three distinct GTA 6 angles that could change what players notice first in Vice City. "
 "By the final card, which one actually changes how you read Leonida, and which clue matters more than everyone expects? "
 "Everyone assumes the map tells the whole story—until the source's three regions flips that expectation and changes what the opening clues mean. "
 "The reveal points back to the map; but is that opening chip the real game-changer, or is another clue waiting around the corner?"
)

def test_valid_script_meets_four_beat_contract_and_word_window():
    beats=_valid_script(VALID,source_text=SOURCE)
    assert beats is not None and casino_structure_valid(beats)
    assert 78<=len(" ".join(beats).split())<=98
    assert hook_explanation_overlap(beats[0],beats[1])<0.20

def test_three_distinct_opening_stakes_are_required():
    assert _valid_script(VALID.replace("the map, vehicle choices, and character loyalties","the map and vehicle choices"),source_text=SOURCE) is None

def test_big_question_must_have_low_hook_overlap():
    crowded=VALID.replace("By the final card, which one actually changes how you read Leonida, and which clue matters more than everyone expects?",
      "By the final card, which map, vehicle choices, character loyalties, and Vice City clues actually change the game?")
    assert _valid_script(crowded,source_text=SOURCE) is None

def test_head_fake_requires_obvious_assumption_and_contrast_pivot():
    assert _valid_script(VALID.replace("until the source's three regions flips","and the source's three regions confirms"),source_text=SOURCE) is None

def test_final_reveal_must_rehook_to_opening_chip():
    bad_rehook=VALID.rsplit("The reveal",1)[0]+"The reveal points back to an unrelated clue; but is that unrelated clue the real game-changer, or is another clue waiting around the corner?"
    assert _valid_script(bad_rehook,source_text=SOURCE) is None

def test_word_count_outside_78_to_98_is_rejected():
    assert _valid_script(VALID+" Extra sentence.",source_text=SOURCE) is None

def test_gemini_prompt_requires_all_four_casino_steps(monkeypatch):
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
    monkeypatch.setattr("urllib.request.urlopen",fake_urlopen)
    card=Card("GTA 6 map includes three regions","https://stories.example/map","Newswire","2026-11-29",summary=SOURCE)
    result=gemini_script(card)
    prompt=captured["prompt"]
    assert len(result)==4 and 78<=len(" ".join(result).split())<=98
    for phrase in ("STAKE THREE CHIPS","THE BIG QUESTION","HEAD-FAKE / CONTRAST","INSTANT RE-HOOK","under 20% meaningful word overlap","78-98 spoken words"):
        assert phrase in prompt
    assert get_script_status()["provider"]=="fallback"

def test_deterministic_fallback_follows_all_four_steps():
    card=Card("GTA 6 Vice City map details","https://stories.example/map","Newswire","2026-11-29",summary=SOURCE)
    beats=deterministic_story_script(card,source_text=SOURCE)
    assert casino_structure_valid(beats)
    assert beats[0].startswith("Three chips hit the table:")
    assert beats[1].startswith("By the final card") and beats[1].endswith("?")
    assert beats[2].startswith("Everyone assumes") and "until" in beats[2]
    assert "reveal" in beats[3].casefold() and beats[3].endswith("?")
    assert 78<=len(" ".join(beats).split())<=98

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
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(writer, "_gemini_direct", lambda *_a, **_k: None)
    monkeypatch.setattr("app.niche.provider_router.generate_with_failover",
        lambda *_a, **_k: type("Route", (), {"text": "", "detail": "offline"})())
    for index, headline in enumerate(headlines):
        card=Card(headline, f"https://rss.example/messy-{index}", "Google News", "2026-11-29",
            summary=("The report discusses announced vehicle handling, coastal roads, "
                     "wetland environments, character missions, and the playable Leonida region."))
        beats=writer.gemini_script(card, source_text=card.summary)
        assert len(beats)==4, headline
        assert casino_structure_valid(beats), (headline, beats)
        assert 78<=len(" ".join(beats).split())<=98, headline
        assert hook_explanation_overlap(beats[0],beats[1])<0.20, headline
