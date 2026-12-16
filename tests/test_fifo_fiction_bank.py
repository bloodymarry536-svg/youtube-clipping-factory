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
    with pytest.raises(RuntimeError, match="two writer attempts"):
        generate_fiction_cards(TODAY, [], history_path=journal, provider=lambda _: answer(title, script))
    assert not journal.exists()


def test_corrupt_memory_fails_closed(tmp_path):
    journal = tmp_path / "history.json"
    journal.write_text("{}")
    with pytest.raises(ValueError, match="Invalid fiction history"):
        generate_fiction_cards(TODAY, [], history_path=journal, provider=lambda _: None)



from app.niche.fiction import reserve_oldest, remember_render, refill_bank, previous_renders


def test_fifo_resumes_active_and_archives_used(tmp_path):
    journal = tmp_path / "history.json"
    first = generate_fiction_cards(TODAY, [], history_path=journal,
        provider=lambda _: answer("The invisible garage", FIRST))[0]
    second = generate_fiction_cards(TODAY, [], history_path=journal,
        provider=lambda _: answer("The missing elevator floor", SECOND))[0]
    assert [r["title"] for r in json.loads(journal.read_text())] == [second.title, first.title]
    assert reserve_oldest(TODAY, history_path=journal)[0].source_url == first.source_url
    assert reserve_oldest(TODAY, history_path=journal)[0].source_url == first.source_url
    remember_render(first, "digest", {"script_key": ["test"]}, history_path=journal)
    assert json.loads(journal.read_text())[-1]["status"] == "used"
    assert previous_renders(journal)[0]["status"] == "succeeded"
    assert reserve_oldest(TODAY, history_path=journal)[0].source_url == second.source_url
    remember_render(second, "digest2", {"script_key": ["other"]}, history_path=journal)
    assert reserve_oldest(TODAY, history_path=journal) == []
    assert len(json.loads(journal.read_text())) == 2
    with pytest.raises(RuntimeError):
        generate_fiction_cards(TODAY, [], history_path=journal,
            provider=lambda _: answer("Another garage title", FIRST))


def test_no_render_without_active_reservation(tmp_path):
    journal = tmp_path / "history.json"
    card = generate_fiction_cards(TODAY, [], history_path=journal,
        provider=lambda _: answer("The invisible garage", FIRST))[0]
    with pytest.raises(ValueError, match="active reserved"):
        remember_render(card, "digest", {}, history_path=journal)


def test_failed_refill_keeps_existing_story(tmp_path):
    journal = tmp_path / "history.json"
    card = generate_fiction_cards(TODAY, [], history_path=journal,
        provider=lambda _: answer("The invisible garage", FIRST))[0]
    def unavailable(_):
        raise RuntimeError("Free fiction writer unavailable")
    with pytest.raises(RuntimeError, match="unavailable"):
        refill_bank(TODAY, history_path=journal, provider=unavailable)
    assert reserve_oldest(TODAY, history_path=journal)[0].source_url == card.source_url


def test_empty_bank_does_not_recycle_fixtures(tmp_path):
    assert reserve_oldest(TODAY, history_path=tmp_path / "missing.json") == []


def test_used_fiction_is_protected_by_originality_gate(tmp_path):
    from app.niche.publication_originality import assert_script_originality, script_key, RepeatedPublication
    journal = tmp_path / "history.json"
    card = generate_fiction_cards(TODAY, [], history_path=journal,
        provider=lambda _: answer("The invisible garage", FIRST))[0]
    reserve_oldest(TODAY, history_path=journal)
    remember_render(card, "digest", {"script_key": script_key(FIRST)}, history_path=journal)
    with pytest.raises(RepeatedPublication):
        assert_script_originality({"entries": previous_renders(journal)}, FIRST)


def test_visual_retry_preserves_story_and_then_advances_fifo(tmp_path):
    from app.niche.fiction import remember_visual_rejection, rejected_drive_ids
    journal = tmp_path / "history.json"
    first = generate_fiction_cards(TODAY, [], history_path=journal,
        provider=lambda _: answer("The invisible garage", FIRST))[0]
    second = generate_fiction_cards(TODAY, [], history_path=journal,
        provider=lambda _: answer("The missing elevator floor", SECOND))[0]
    reserve_oldest(TODAY, history_path=journal)
    remember_visual_rejection(first, [{"drive_id": str(i)} for i in range(4)], history_path=journal)
    assert rejected_drive_ids(first, history_path=journal) == ["0", "1", "2", "3"]
    assert reserve_oldest(TODAY, history_path=journal)[0].id == first.id
    remember_visual_rejection(first, [{"drive_id": str(i)} for i in range(4, 8)], history_path=journal)
    assert reserve_oldest(TODAY, history_path=journal)[0].id == second.id
    assert json.loads(journal.read_text())[-1]["status"] == "visual_rejected"


def test_writer_rejects_unrelated_filename_inventory(tmp_path):
    footage = [{"id": str(i), "category": c, "name": "unrelated.mp4",
                "size": "100", "mimeType": "video/mp4"}
               for i, c in enumerate(("openers", "investigation", "suspense", "reveals"))]
    journal = tmp_path / "history.json"
    with pytest.raises(RuntimeError, match="two writer attempts"):
        generate_fiction_cards(TODAY, footage, history_path=journal,
                               provider=lambda _: answer("The invisible garage", FIRST))
    assert not journal.exists()


def test_render_memory_preserves_drive_identity_after_reservation(tmp_path):
    from app.niche.fiction import recent_drive_ids
    journal = tmp_path / "history.json"
    card = generate_fiction_cards(TODAY, [], history_path=journal,
        provider=lambda _: answer("The invisible garage", FIRST))[0]
    reserve_oldest(TODAY, history_path=journal)
    evidence = {"script_key": ["test"], "timeline_key": []}
    remember_render(card, "digest", evidence, [{"drive_id": "one"}], history_path=journal)
    assert previous_renders(journal)[0]["originality_evidence"] == evidence
    assert recent_drive_ids(journal) == ["one"]


def test_current_writer_consumes_reviewed_gemini_guidance(tmp_path):
    from app.niche.fiction import load_writer_rulebook
    version, digest, rules = load_writer_rulebook()
    prompts = []
    journal = tmp_path / "history.json"
    def provider(prompt):
        prompts.append(prompt)
        return answer("The invisible garage", FIRST)
    generate_fiction_cards(TODAY, [], history_path=journal, provider=provider)
    assert version in prompts[0]
    assert rules in prompts[0]
    assert "unusual NPC interactions" in prompts[0]
    assert "55-70 words" in prompts[0]
    assert "## Evidence and limits" not in prompts[0]
    assert "## Update protocol" not in prompts[0]
    row = json.loads(journal.read_text())[0]
    assert row["writer_rulebook_version"] == version
    assert row["writer_rulebook_sha256"] == digest


def test_future_reviewed_rulebook_update_is_loaded_without_writer_code_change(tmp_path, monkeypatch):
    from app.niche import fiction
    rulebook = tmp_path / "rules.md"
    journal = tmp_path / "history.json"
    monkeypatch.setattr(fiction, "WRITER_RULEBOOK_PATH", rulebook)
    def write(version, rule):
        rulebook.write_text(f"# Rules\nVersion: {version}\n\n## Active writer instructions\n{rule}\n\n## Evidence and limits\nExternal report data must not enter the prompt.\n")
    captured = []
    def first_provider(prompt):
        captured.append(prompt)
        return answer("The invisible garage", FIRST)
    def second_provider(prompt):
        captured.append(prompt)
        return answer("The missing elevator floor", SECOND)
    write("2026-12-16.1", "Explore fictional NPC behavior.")
    generate_fiction_cards(TODAY, [], history_path=journal, provider=first_provider)
    write("2026-12-17.1", "Explore fictional transport discoveries.")
    generate_fiction_cards(TODAY, [], history_path=journal, provider=second_provider)
    assert "Explore fictional NPC behavior." in captured[0]
    assert "Explore fictional NPC behavior." not in captured[1]
    assert "Explore fictional transport discoveries." in captured[1]
    assert all("External report data must not enter the prompt." not in p for p in captured)
    newer, older = json.loads(journal.read_text())
    assert newer["writer_rulebook_version"] == "2026-12-17.1"
    assert older["writer_rulebook_version"] == "2026-12-16.1"
    assert newer["writer_rulebook_sha256"] != older["writer_rulebook_sha256"]


@pytest.mark.parametrize("body", [None, "Version: invalid\n## Active writer instructions\nRules", "Version: 2026-12-16.1\n## Evidence and limits\nNo active rules", "Version: 2026-12-16.1\n## Active writer instructions\n\n## Evidence and limits\nNo rules"])
def test_missing_or_invalid_rulebook_holds_new_writes_without_mutating_history(tmp_path, monkeypatch, body):
    from app.niche import fiction
    journal = tmp_path / "history.json"
    generate_fiction_cards(TODAY, [], history_path=journal, provider=lambda _: answer("The invisible garage", FIRST))
    before = journal.read_bytes()
    rulebook = tmp_path / "rules.md"
    if body is not None:
        rulebook.write_text(body)
    monkeypatch.setattr(fiction, "WRITER_RULEBOOK_PATH", rulebook)
    with pytest.raises(RuntimeError, match="rulebook unavailable or invalid"):
        generate_fiction_cards(TODAY, [], history_path=journal, provider=lambda _: pytest.fail("provider must not be called"))
    assert journal.read_bytes() == before
    assert reserve_oldest(TODAY, history_path=journal)[0].title == "The invisible garage"
