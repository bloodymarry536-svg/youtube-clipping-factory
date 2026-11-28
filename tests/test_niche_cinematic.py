import json
from datetime import date
from pathlib import Path

from app.niche.cards import Card
from app.niche.planner import plan_day, record, canonical_url
from app.niche.commentary import commentary
from app.niche.formats import build_script
from app.niche.compose import find_background_music

TODAY = date(2026, 11, 28)

def card(title, url, summary, published="2026-11-27"):
    return Card(title, url, "Test Desk", published, "news", summary)

def test_planner_rejects_same_story_url_even_when_title_changes():
    first = card("GTA 6 trailer details emerge", "https://news.example/story?utm=one", "A new trailer reveals a new vehicle.")
    second = card("Fresh details about GTA 6 trailer", "https://news.example/story#latest", "The same trailer reveals the same vehicle.")
    picked = plan_day([first, second], TODAY, {"used": {}}, count=2)
    assert len(picked) == 1
    assert canonical_url(picked[0].source_url) == "https://news.example/story"

def test_planner_rejects_same_topic_with_different_urls_in_one_batch():
    a = card("GTA 6 trailer reveals Vice City map", "https://one.example/a", "The new trailer reveals more Vice City map locations and districts.")
    b = card("More Vice City map locations shown in GTA 6", "https://two.example/b", "New map districts and Vice City locations appear in the trailer.")
    c = card("GTA Online winter event launches", "https://three.example/c", "A seasonal event brings new rewards to GTA Online.")
    picked = plan_day([a, b, c], TODAY, {"used": {}}, count=3)
    assert len(picked) == 2
    assert len({canonical_url(x.source_url) for x in picked}) == 2

def test_persisted_ledger_blocks_story_and_topic_across_runs():
    first = card("GTA 6 trailer reveals Vice City map", "https://one.example/a", "The trailer reveals Vice City map locations and districts.")
    ledger = record({"used": {}}, [first], TODAY)
    repeated_topic = card("New Vice City map district revealed", "https://two.example/b", "More GTA 6 trailer map locations and Vice City districts.")
    unrelated = card("GTA Online winter event launches", "https://three.example/c", "A seasonal event brings new rewards to GTA Online.")
    picked = plan_day([repeated_topic, unrelated], TODAY, ledger, count=2)
    assert [x.source_url for x in picked] == [unrelated.source_url]

def test_commentary_has_short_pg13_hook_and_uses_article_summary():
    item = card("Rockstar reveals new vehicle details", "https://news.example/a",
                "The report describes two new vehicle classes. It also explains handling changes.")
    spoken = commentary(item)
    assert len(spoken[0].split()) <= 6
    assert "vehicle classes" in " ".join(spoken)
    assert "handling changes" in " ".join(spoken)
    assert all(word not in " ".join(spoken).lower() for word in ("explicit", "vulgar"))

def test_script_splits_into_three_to_four_second_cinematic_beats():
    item = card("Rockstar reveals new vehicle details", "https://news.example/a",
                "The report describes two new vehicle classes. It also explains handling changes.")
    script = build_script(item, total=27.0)
    assert all(2.5 <= scene["duration"] <= 4.2 for scene in script["scenes"])
    assert abs(sum(scene["duration"] for scene in script["scenes"]) - 27.0) < 0.01

def test_music_requires_explicit_rights_marker(tmp_path: Path):
    bgm = tmp_path / "bgm"; bgm.mkdir()
    (bgm / "track.mp3").write_bytes(b"not-a-real-audio-file")
    assert find_background_music(bgm) is None
    (bgm / "RIGHTS_CONFIRMED.txt").write_text("I own or have commercial rights to this track.")
    assert find_background_music(bgm) == bgm / "track.mp3"
