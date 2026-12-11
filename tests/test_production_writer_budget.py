"""Regression tests for the production runs that produced nothing (niche-daily #132-#154)."""
import logging
import re
import shutil
from datetime import date
from pathlib import Path

import pytest

from app.niche import gemini_writer, run as runner
from app.niche.cards import Card
from app.niche.recovery_evidence import require_story_evidence
from tests.test_production_recovery_evidence import REPLAY_JOURNAL, RICH_STORIES, TODAY

CARD = RICH_STORIES[0]
EVIDENCE = require_story_evidence(CARD, CARD.summary)
GOOD = " ".join(next(iter(runner.local_story_angles(EVIDENCE))))  # grounded, 67 words
TOO_LONG = GOOD + " The captain can move the yacht between twelve mooring locations around Los Santos and Blaine County."


def _words(text):
    return len(re.findall(r"\b[\w'-]+\b", text))


def _providers(monkeypatch, replies):
    calls = []

    def groq(prompt, *args, **kwargs):
        calls.append(prompt)
        return replies[min(len(calls), len(replies)) - 1]

    monkeypatch.setattr(gemini_writer, "_groq_direct", groq)
    monkeypatch.setattr(gemini_writer, "_gemini_direct", lambda *a, **k: None)
    monkeypatch.setattr(gemini_writer, "_pollinations_text", lambda *a, **k: None)
    return calls


def test_fixture_matches_the_production_failure_shape():
    assert _words(TOO_LONG) > 70 and 55 <= _words(GOOD) <= 70


def test_script_that_misses_the_word_window_gets_one_corrected_retry(monkeypatch):
    calls = _providers(monkeypatch, [TOO_LONG, GOOD])
    beats = gemini_writer.gemini_script(CARD, source_text=CARD.summary, production_evidence=True)
    assert beats and 55 <= _words(" ".join(beats)) <= 70
    assert len(calls) == 2
    assert "CORRECTION" in calls[1] and str(_words(TOO_LONG)) in calls[1]


def test_a_second_length_miss_is_final_and_never_loops(monkeypatch):
    calls = _providers(monkeypatch, [TOO_LONG, TOO_LONG, TOO_LONG])
    assert gemini_writer.gemini_script(CARD, source_text=CARD.summary, production_evidence=True) is None
    assert len(calls) == 2


def test_valid_first_draft_costs_one_provider_call(monkeypatch):
    calls = _providers(monkeypatch, [GOOD])
    assert gemini_writer.gemini_script(CARD, source_text=CARD.summary, production_evidence=True)
    assert len(calls) == 1


def test_main_configures_logging_so_recovery_diagnostics_reach_the_job_log(monkeypatch):
    root = logging.getLogger()
    saved, level = root.handlers[:], root.level
    root.handlers.clear()
    try:
        monkeypatch.setattr(runner, "run", lambda *a, **k: {"produced": 0, "rejected": [], "candidate_rejections": {}})
        try:
            runner.main(["--out", "unused", "--count", "1"])
        except BaseException:
            pass  # only the logging side effect matters here
        assert root.handlers and root.level <= logging.INFO
    finally:
        root.handlers[:] = saved
        root.setLevel(level)


def test_remembered_rejections_give_their_slot_back_to_fresh_stories(tmp_path, monkeypatch):
    journal_path = tmp_path / "publication_history.json"
    shutil.copy(REPLAY_JOURNAL, journal_path)
    monkeypatch.setattr(runner, "DEFAULT_HISTORY_PATH", journal_path)
    monkeypatch.setattr(runner.settings, "database_path", str(tmp_path / "factory.sqlite3"))

    def headline_card(i):
        title = f"Unconfirmed GTA 6 rumour number {i} about the {['bank','harbour','airport','stadium','mall','prison','ranch','pier','tower','mine','dam','farm','canal'][i % 13]}"
        return Card(title, f"https://example.com/story-{i}", "Fixture", TODAY.isoformat(), summary=title + ".")

    held = [headline_card(i) for i in range(2)]
    fresh = [headline_card(i) for i in range(2, 13)]  # 11 fresh stories: one more than the 12-slot budget minus 2 retries
    pool = {"cards": held}
    monkeypatch.setattr(runner, "collect", lambda *a, **k: (pool["cards"], [{"ok": True}]))
    monkeypatch.setattr(runner, "fetch_article_text", lambda card, **kwargs: card.summary)
    monkeypatch.setattr(runner, "plan_day", lambda *a, **k: [] if k.get("relaxed") else pool["cards"])
    monkeypatch.setattr(runner, "refresh_learning", lambda *_: {})
    monkeypatch.setattr(runner, "refresh_consumer_learning", lambda *_: {})
    monkeypatch.setattr(runner, "save_weights", lambda *_: None)
    monkeypatch.setattr(runner, "render_cinematic", lambda *a, **k: pytest.fail("Render reached"))
    monkeypatch.setattr(runner, "gemini_script", lambda *a, **k: pytest.fail("Hosted writer reached"))

    class StopBeforeRender:
        name = "offline-probe"

        def synth(self, text, path):
            raise runner.VoiceError("Offline test stops before synthesis")

    first = runner.run(tmp_path / "s", tmp_path / "o", tmp_path / "l.json", TODAY, count=1,
                       voice=StopBeforeRender(), publication=True)
    assert first["candidate_rejections"]["insufficient_evidence"] == 2

    pool["cards"] = held + fresh
    second = runner.run(tmp_path / "s", tmp_path / "o", tmp_path / "l.json", TODAY, count=1,
                        voice=StopBeforeRender(), publication=True)
    reasons = second["candidate_rejections"]
    assert reasons["unchanged_rejection"] == 2
    assert reasons["insufficient_evidence"] == 11, reasons  # all fresh stories reached, not 10


UNSUPPORTED = GOOD.replace("six missions", "nine missions")


def test_unsupported_claim_is_logged_and_gets_one_targeted_retry(monkeypatch, caplog):
    assert UNSUPPORTED != GOOD
    calls = _providers(monkeypatch, [UNSUPPORTED, GOOD])
    with caplog.at_level(logging.WARNING, logger="app.niche.gemini_writer"):
        beats = gemini_writer.gemini_script(CARD, source_text=CARD.summary, production_evidence=True)
    assert beats and " ".join(beats).count("six missions") == 1
    assert len(calls) == 2 and "not in SOURCE" in calls[1] and "9" in calls[1]
    assert any("Script grounding failed (retry_used=False)" in r.message and "number" in r.message for r in caplog.records)


def test_second_grounding_failure_is_final_after_exactly_two_calls(monkeypatch, caplog):
    calls = _providers(monkeypatch, [UNSUPPORTED, UNSUPPORTED, UNSUPPORTED])
    with caplog.at_level(logging.WARNING, logger="app.niche.gemini_writer"):
        assert gemini_writer.gemini_script(CARD, source_text=CARD.summary, production_evidence=True) is None
    assert len(calls) == 2
    assert gemini_writer.get_script_status()["error_reason"] == "Provider script failed source grounding"
    assert any("failed after retry" in r.message for r in caplog.records)


def test_retry_never_weakens_the_gate_a_still_unsupported_draft_is_not_accepted(monkeypatch):
    invented = GOOD.replace("six missions", "14 missions")
    _providers(monkeypatch, [UNSUPPORTED, invented])
    assert gemini_writer.gemini_script(CARD, source_text=CARD.summary, production_evidence=True) is None
