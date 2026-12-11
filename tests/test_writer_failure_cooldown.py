"""niche-daily #154-#157: the same rejected stories were retried every run and used up the 4 provider tries."""
import shutil
from dataclasses import replace
from datetime import timedelta

import pytest

from app.niche import run as runner
from tests.test_production_recovery_evidence import REPLAY_JOURNAL, RICH_STORIES, TODAY


class StopBeforeRender:
    name = "offline-probe"

    def synth(self, text, path):
        raise runner.VoiceError("Offline test stops before synthesis")


def _setup(tmp_path, monkeypatch, status_reason):
    journal = tmp_path / "publication_history.json"
    shutil.copy(REPLAY_JOURNAL, journal)
    monkeypatch.setattr(runner, "DEFAULT_HISTORY_PATH", journal)
    monkeypatch.setattr(runner.settings, "database_path", str(tmp_path / "factory.sqlite3"))
    pool = {"cards": []}
    asked = []
    monkeypatch.setattr(runner, "collect", lambda *a, **k: (pool["cards"], [{"ok": True}]))
    monkeypatch.setattr(runner, "fetch_article_text", lambda card, **kw: card.summary)
    monkeypatch.setattr(runner, "plan_day", lambda *a, **k: [] if k.get("relaxed") else pool["cards"])
    monkeypatch.setattr(runner, "refresh_learning", lambda *_: {})
    monkeypatch.setattr(runner, "refresh_consumer_learning", lambda *_: {})
    monkeypatch.setattr(runner, "save_weights", lambda *_: None)
    monkeypatch.setattr(runner, "render_cinematic", lambda *a, **k: pytest.fail("Render reached"))

    def writer(card, *a, **k):
        asked.append(card.title)
        return None

    monkeypatch.setattr(runner, "gemini_script", writer)
    monkeypatch.setattr(runner, "get_script_status",
                        lambda: {"provider": "fallback", "error_reason": status_reason})
    return pool, asked


def _go(tmp_path, day):
    return runner.run(tmp_path / "s", tmp_path / "o", tmp_path / "l.json", day, count=1,
                      voice=StopBeforeRender(), publication=True)


def test_story_whose_script_was_rejected_rests_for_the_day_and_frees_provider_tries(tmp_path, monkeypatch):
    pool, asked = _setup(tmp_path, monkeypatch, "Provider script failed source grounding")
    # RICH_STORIES[0] shares its URL (hence id) with the built-in evergreen story, so give it its own.
    first = replace(RICH_STORIES[0], title="GTA Online Superyacht mission overview",
                    source_url="https://www.rockstargames.com/gta-online/superyacht-missions-overview")
    second = RICH_STORIES[1]
    third = replace(first, title="GTA Online Eclipse Towers apartment overview",
                    source_url="https://www.rockstargames.com/gta-online/eclipse-towers-apartments",
                    summary=first.summary.replace("Galaxy Super Yacht", "Eclipse Towers penthouse"))
    pool["cards"] = [first, second]
    _go(tmp_path, TODAY)
    assert {first.title, second.title} <= set(asked)

    asked.clear()
    pool["cards"] = [first, second, third]
    report = _go(tmp_path, TODAY)
    assert asked.count(third.title) >= 1
    assert first.title not in asked and second.title not in asked, asked
    assert report["candidate_rejections"].get("writer_cooldown") == 2

    asked.clear()
    _go(tmp_path, TODAY + timedelta(days=1))   # a new day gives them another chance
    assert first.title in asked and second.title in asked


def test_provider_outage_is_not_cooled_down(tmp_path, monkeypatch):
    pool, asked = _setup(tmp_path, monkeypatch, "Gemini direct REST provider error: status=503")
    first = replace(RICH_STORIES[0], source_url="https://www.rockstargames.com/gta-online/superyacht-missions-overview")
    pool["cards"] = [first]
    _go(tmp_path, TODAY)
    asked.clear()
    report = _go(tmp_path, TODAY)
    assert first.title in asked
    assert "writer_cooldown" not in report["candidate_rejections"]


def test_recovery_order_puts_cooling_stories_behind_fresh_ones_only_on_the_same_day():
    from app.niche.cards import Card
    a, b = (Card(f"Story {x}", f"https://example.com/{x}", "S", TODAY.isoformat(), summary="x") for x in "ab")
    state = {a.id: {"status": "writer_failed", "day": TODAY.isoformat()}}
    pairs = [(a, None), (b, None)]
    assert [p[0] for p in runner._recovery_order(pairs, state, 12, TODAY)] == [b, a]
    assert [p[0] for p in runner._recovery_order(pairs, state, 12, TODAY + timedelta(days=1))] == [a, b]


def _manifest(reasons):
    return {"date": "2026-12-11", "requested": 1, "produced": 0, "candidate_attempted": len(reasons),
            "render_attempted": 0, "provider_candidates_attempted": 0, "candidate_rejections": {},
            "selection": {}, "sources": [{"ok": True}], "rejected": [{"reason": r} for r in reasons]}


@pytest.mark.parametrize("reasons", [["writer_cooldown"], ["writer_unavailable", "writer_cooldown", "insufficient_evidence"]])
def test_a_run_that_only_rests_stories_is_a_clean_no_candidate_run_not_a_failure(monkeypatch, reasons):
    monkeypatch.setattr(runner, "run", lambda *a, **k: _manifest(reasons))
    assert runner.main(["--out", "unused", "--count", "1", "--publication"]) == 3


def test_an_unknown_rejection_reason_still_fails_the_run(monkeypatch):
    monkeypatch.setattr(runner, "run", lambda *a, **k: _manifest(["writer_cooldown", "something_unexpected"]))
    assert runner.main(["--out", "unused", "--count", "1", "--publication"]) == 2


def test_every_non_technical_rejection_reason_is_in_the_shared_allow_list():
    import re
    from pathlib import Path
    source = Path(runner.__file__).read_text()
    used = set(re.findall(r'reason="([a-z_]+)"', source))
    expected = {"writer_cooldown", "writer_unavailable", "unchanged_rejection", "insufficient_evidence"}
    assert expected <= used and expected <= runner.NO_CANDIDATE_REASONS
