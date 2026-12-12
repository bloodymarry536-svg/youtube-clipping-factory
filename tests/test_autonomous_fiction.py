import json
from datetime import date

import pytest
from app.niche.fiction import generate_fiction_cards, STORIES

TODAY = date(2026, 12, 12)
FIRST = ("In this fictional GTA story, every parked car turns invisible whenever its owner tells a lie. "
         "A mechanic discovers the rule after a customer denies owing money for repairs. "
         "The mechanic watches an entire parking garage disappear as frightened customers invent excuses. "
         "He finally restores every vehicle by announcing the truth over the garage speakers.")
SECOND = ("In this fictional GTA mystery, every elevator stops at a floor that does not exist on Sundays. "
          "A curious janitor steps inside and discovers a crowded station full of silent commuters. "
          "The departure board displays the names of people who missed their appointments during the week. "
          "The janitor escapes by deliberately arriving late for his own shift.")


def answer(title, script):
    return json.dumps({"title": title, "script": script})


def test_new_story_each_run(tmp_path):
    journal = tmp_path / "history.json"
    first = generate_fiction_cards(TODAY, [], history_path=journal, provider=lambda _: answer("The invisible garage", FIRST))[0]
    replies = iter([answer("Same premise again", FIRST), answer("The missing elevator floor", SECOND)])
    second = generate_fiction_cards(TODAY, [], history_path=journal, provider=lambda _: next(replies))[0]
    assert first.id != second.id
    assert len(json.loads(journal.read_text())) == 2


def test_legacy_story_cannot_be_recycled(tmp_path):
    _, title, script = STORIES[0]
    journal = tmp_path / "history.json"
    with pytest.raises(RuntimeError, match="three writer attempts"):
        generate_fiction_cards(TODAY, [], history_path=journal, provider=lambda _: answer(title, script))
    assert not journal.exists()


def test_corrupt_memory_fails_closed(tmp_path):
    journal = tmp_path / "history.json"
    journal.write_text("{}")
    with pytest.raises(ValueError, match="Invalid fiction history"):
        generate_fiction_cards(TODAY, [], history_path=journal, provider=lambda _: None)


def test_drive_requires_filename_matches(tmp_path):
    footage = [{"id": str(i), "category": c, "name": "unrelated.mp4", "size": "100", "mimeType": "video/mp4"}
               for i, c in enumerate(("openers", "investigation", "suspense", "reveals"))]
    with pytest.raises(RuntimeError, match="three writer attempts"):
        generate_fiction_cards(TODAY, footage, history_path=tmp_path / "history.json",
                               provider=lambda _: answer("The invisible garage", FIRST))


def test_render_memory_roundtrip(tmp_path):
    from app.niche.fiction import remember_render, previous_renders, recent_drive_ids
    journal = tmp_path / "history.json"
    card = generate_fiction_cards(TODAY, [], history_path=journal, provider=lambda _: answer("The invisible garage", FIRST))[0]
    evidence = {"script_key": ["test"], "timeline_key": []}
    remember_render(card, "digest", evidence, [{"drive_id": "one"}], history_path=journal)
    assert previous_renders(journal)[0]["originality_evidence"] == evidence
    assert recent_drive_ids(journal) == ["one"]


def test_recent_footage_rotates():
    from app.niche.drive_fiction_preview import select_candidates
    entries = [{"id": str(i), "category": c, "name": "dark_city.mp4", "size": "100", "mimeType": "video/mp4"}
               for i, c in enumerate(("openers", "investigation", "suspense", "reveals") * 2)]
    beats = ["dark city"] * 4
    first = [e["id"] for e, _ in select_candidates(entries, beats, "first")]
    second = [e["id"] for e, _ in select_candidates(entries, beats, "second", first)]
    assert not set(first) & set(second)
