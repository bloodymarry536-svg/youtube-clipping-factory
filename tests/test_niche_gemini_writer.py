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
