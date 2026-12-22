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


def test_story_first_rules_are_used_and_audited(tmp_path):
    from app.niche.fiction import load_writer_rules
    rules, version, digest = load_writer_rules()
    prompts = []
    def provider(prompt):
        prompts.append(prompt)
        return answer("The invisible garage", FIRST)
    journal = tmp_path / "history.json"
    generate_fiction_cards(TODAY, [], history_path=journal, provider=provider)
    assert len(prompts) == 1
    assert "Privately compare at least three distinct premises" in prompts[0]
    assert "specific and relatable" in prompts[0]
    assert "Story-first development" in prompts[0]
    assert "55-70 words" in prompts[0]
    assert rules in prompts[0]
    assert "https://youtube.com/shorts/gHBRuoHok6s" not in prompts[0]
    assert "## Editor, captions, thumbnail" not in prompts[0]
    row = json.loads(journal.read_text())[0]
    assert row["writer_rulebook_version"] == version
    assert row["writer_rulebook_sha256"] == digest
    assert len(digest) == 64


@pytest.mark.parametrize("document", [None, "bad rulebook", "Version: 2026-12-18.1\n## Active writer instructions\nOld rules"])
def test_writer_holds_if_rulebook_is_missing_or_malformed(tmp_path, monkeypatch, document):
    from app.niche import fiction
    rulebook = tmp_path / "rulebook.md"
    if document is not None:
        rulebook.write_text(document)
    monkeypatch.setattr(fiction, "WRITER_RULEBOOK", rulebook)
    journal = tmp_path / "history.json"
    journal.write_text("[]")
    def forbidden(_):
        pytest.fail("No provider call when approved writer rules are missing")
    with pytest.raises(RuntimeError, match="new writing held"):
        generate_fiction_cards(TODAY, [], history_path=journal, provider=forbidden)
    assert journal.read_text() == "[]"


def test_series_survive_publication_and_restart(tmp_path, monkeypatch):
    from app.niche import fiction
    monkeypatch.setattr(fiction, "DAILY_NEW_SCRIPTS", 1)
    journal = tmp_path / "history.json"
    prompts = []

    def writer(prompt):
        prompts.append(prompt)
        return json.dumps(dict(title="The NPC Who Deleted a Garage", script=FIRST,
                               genre="comedy", primary_emotion="amusement"))

    assert refill_bank(TODAY, history_path=journal, provider=writer) == 1
    first = json.loads(journal.read_text())
    assert first[0]["series"] == "funny_npc" and first[0]["series_sequence"] == 1
    assert "Editorial series for this draft: funny_npc" in prompts[0]
    assert refill_bank(TODAY, history_path=journal, provider=writer) == 0
    journal.rename(tmp_path / "fiction_published.json")
    from datetime import timedelta
    refill_bank(TODAY + timedelta(days=1), history_path=journal,
                provider=lambda _: answer("The lost station", SECOND))
    rows = json.loads(journal.read_text())
    assert rows[0]["series"] == "open"
    assert fiction.next_series(rows, first)[:2] == (3, "what_if")
    assert fiction.next_series(first, rows + [{"series_sequence": 3}])[:2] == (4, "trend")


def test_series_miss_advances_cycle_without_false_credit(tmp_path, monkeypatch, capsys):
    from app.niche import fiction
    monkeypatch.setattr(fiction, "DAILY_NEW_SCRIPTS", 1)
    journal = tmp_path / "history.json"
    prompts = []
    def writer(prompt):
        prompts.append(prompt)
        return answer("The lost station", SECOND)
    refill_bank(TODAY, history_path=journal, provider=writer)
    rows = json.loads(journal.read_text())
    assert len(prompts) == 2 and "missed the requested series" in prompts[-1]
    assert rows[0]["series"] == "standalone"
    assert rows[0]["requested_series"] == "funny_npc"
    assert fiction.next_series(rows, [])[:2] == (2, "open")
    assert fiction.next_series(rows, [{"series_sequence": 3}])[:2] == (4, "trend")
    assert "missed" in capsys.readouterr().out


def test_series_require_distinct_formats():
    from app.niche.fiction import series_matches
    plan = {"genre": "comedy", "primary_emotion": "amusement"}
    assert series_matches("what_if", "What If Cars Could Lie?", plan)
    assert not series_matches("what_if", "What If Cars Could Lie", plan)
    assert not series_matches("funny_npc", "What If NPCs Could Lie?", plan)
    assert not series_matches("funny_npc", "An NPC escapes", dict(plan, genre="crime"))
    assert not series_matches("open", "The NPC's Last Tip", plan)

def test_series_retains_valid_first_draft_when_retry_fails(tmp_path, monkeypatch):
    from app.niche import fiction
    monkeypatch.setattr(fiction, "DAILY_NEW_SCRIPTS", 1)
    journal = tmp_path / "history.json"
    answers = iter([answer("The lost station", SECOND), "invalid JSON"])
    refill_bank(TODAY, history_path=journal, provider=lambda _: next(answers))
    row = json.loads(journal.read_text())[0]
    assert row["script"] == SECOND
    assert row["series"] == "standalone"
    assert row["requested_series"] == "funny_npc"
    assert fiction.next_series([row], [])[:2] == (2, "open")


def test_writer_retry_corrects_specific_failure_without_leaking_input(tmp_path):
    from app.niche import fiction
    prompts = []
    def writer(prompt):
        prompts.append(prompt)
        if len(prompts) == 1:
            return answer("Bad length", FIRST + " " + "privateword " * 30)
        return answer("The invisible garage", FIRST)
    journal = tmp_path / "history.json"
    generate_fiction_cards(TODAY, [], history_path=journal, provider=writer)
    assert len(prompts) == 2 and "aim for 62 words" in prompts[-1]
    assert "privateword" not in prompts[-1]
    assert "privateword" not in str(fiction.draft_feedback(ValueError("privateword")))
    assert fiction.draft_feedback(ValueError("Repeated story"))[0] == "duplicate"


def test_refill_reports_partial_success(tmp_path, monkeypatch, capsys):
    from app.niche import fiction
    monkeypatch.setattr(fiction, "DAILY_NEW_SCRIPTS", 2)
    journal = tmp_path / "history.json"
    drafts = iter([json.dumps(dict(title="The Invisible NPC Garage", script=FIRST,
                                   genre="comedy", primary_emotion="amusement")), "bad", "bad"])
    with pytest.raises(RuntimeError, match="No novel"):
        refill_bank(TODAY, history_path=journal, provider=lambda _: next(drafts))
    assert "1/2 accepted drafts" in capsys.readouterr().out
    assert len(json.loads(journal.read_text())) == 1
