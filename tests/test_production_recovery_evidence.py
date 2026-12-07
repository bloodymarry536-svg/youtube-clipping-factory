import json
from datetime import date
from pathlib import Path

import pytest

from app.niche import run as runner
from app.niche.cards import Card
from app.niche.evergreen_recovery import candidate_state, eligible_evergreen
from app.niche.publication_history import load_publication_history
from app.niche.publication_originality import assert_script_originality
from app.niche.recovery_evidence import InsufficientStoryEvidence, require_story_evidence

TODAY = date(2026, 12, 5)
ROOT = Path(__file__).resolve().parents[1]
# Real journal at ff5a571 before the first evergreen production attempt.
REPLAY_JOURNAL = Path(__file__).with_name("fixtures") / "publication_history_before_evergreen.json"
HEADLINES = [
    "FIFA, IPL, GTA 6 and MrBeast Dominate YouTube India’s 2026 Trends",
    "Family-Friendly Fortnite Streamer Makes Viral Heel Turn in GTA 6",
    "GTA 6 Refunded by Twitch Streamer Over Game’s Mature Content",
    "Hololive’s Sakura Miko becomes the most-watched GTA VI female streamer in the world",
]
# Offline fixture prose paraphrases facts from Rockstar's public game guides.
RICH_STORIES = [
    Card("GTA Online Superyacht Life overview", "https://www.rockstargames.com/gta-online/contact-missions/superyacht-life",
         "Rockstar Games", TODAY.isoformat(), summary=(
             "In GTA Online, the Galaxy Super Yacht doubles as a home and a base for missions at sea. "
             "Owners can call Captain Brendan Darcy on their phone or start one of his six missions from the bridge. "
             "Rockstar says players can tackle those jobs alone or bring others along as backup. "
             "The captain can move the yacht between twelve mooring locations around Los Santos and Blaine County."
         )),
    Card("GTA VI Jason Duval character overview", "https://www.rockstargames.com/VI/only-in-leonida/leonida-keys",
         "Rockstar Games", TODAY.isoformat(), summary=(
             "Rockstar describes Jason Duval as a Grand Theft Auto VI character who grew up around grifters and crooks. "
             "He spent time in the Army before moving to the Leonida Keys and working for local drug runners. "
             "Brian Heder still runs his business from a boat yard and lets Jason stay at one of his properties. "
             "The arrangement is rent-free as long as he helps with the business."
         )),
]


@pytest.mark.parametrize("title", HEADLINES)
def test_headline_only_is_held_before_any_writer(title, monkeypatch):
    from app.niche import gemini_writer

    card = Card(title, "https://example.com/headline", "Fixture", TODAY.isoformat(), summary=title + ".")
    def forbidden(*args, **kwargs):
        pytest.fail("Provider was called on headline-only evidence")
    monkeypatch.setattr(gemini_writer, "_groq_direct", forbidden)
    with pytest.raises(InsufficientStoryEvidence):
        gemini_writer.gemini_script(card, production_evidence=True)


def test_provider_exhaustion_uses_distinct_grounded_local_scripts(monkeypatch):
    from app.niche import gemini_writer

    for name in ("_groq_direct", "_gemini_direct", "_pollinations_text"):
        monkeypatch.setattr(gemini_writer, name, lambda *args, **kwargs: None)
    journal = load_publication_history(REPLAY_JOURNAL)
    scripts = []
    for card in RICH_STORIES:
        state = {}
        evidence = require_story_evidence(card, card.summary)
        script = runner._production_narration(
            card, evidence, before_synthesis=lambda candidate: assert_script_originality(journal, candidate),
            allow_provider=True, story_format=None, writer_status=state, local_fact_notes=True,
        )
        assert state["provider"] == "verified_local_evidence"
        assert set(runner.validate_story_script(script)) <= set(evidence)
        scripts.append(script)
    with pytest.raises(runner.GroundedWriterUnavailable):
        runner._production_narration(
            RICH_STORIES[0], require_story_evidence(RICH_STORIES[0], RICH_STORIES[0].summary),
            before_synthesis=lambda _: pytest.fail("External article prose reached synthesis"),
            allow_provider=True, story_format=None, writer_status={},
        )
    assert not runner.script_repeated(*(runner.script_key(script) for script in scripts))


def test_explicit_insufficient_source_is_not_rewritten(monkeypatch):
    from app.niche import gemini_writer

    monkeypatch.setattr(gemini_writer, "_groq_direct", lambda *args, **kwargs: "INSUFFICIENT_SOURCE")
    card = RICH_STORIES[0]
    with pytest.raises(InsufficientStoryEvidence, match="Provider marked"):
        runner._production_narration(
            card, require_story_evidence(card, card.summary), before_synthesis=lambda _: pytest.fail("synthesis reached"),
            allow_provider=True, story_format=None, writer_status={},
        )


def test_exhausted_news_selects_evergreen_on_real_journal_without_rendering(tmp_path, monkeypatch):
    journal_path = tmp_path / "publication_history.json"
    journal_path.write_bytes(REPLAY_JOURNAL.read_bytes())
    monkeypatch.setattr(runner, "DEFAULT_HISTORY_PATH", journal_path)
    monkeypatch.setattr(runner.settings, "database_path", str(tmp_path / "factory.sqlite3"))
    cards = [Card(title, f"https://example.com/{index}", "Fixture", TODAY.isoformat(), summary=title + ".")
             for index, title in enumerate(HEADLINES)]
    monkeypatch.setattr(runner, "collect", lambda *a, **k: (cards, [{"ok": True}]))
    monkeypatch.setattr(runner, "fetch_article_text", lambda card, **kwargs: card.summary)
    monkeypatch.setattr(runner, "plan_day", lambda *a, **k: [] if k.get("relaxed") else cards)
    monkeypatch.setattr(runner, "refresh_learning", lambda *_: {})
    monkeypatch.setattr(runner, "refresh_consumer_learning", lambda *_: {})
    monkeypatch.setattr(runner, "save_weights", lambda *_: None)

    class StopBeforeRender:
        name = "offline-probe"
        calls = []

        def synth(self, text, path):
            self.calls.append(text)
            raise runner.VoiceError("Offline test stops before synthesis")

    monkeypatch.setattr(runner, "render_cinematic", lambda *a, **k: pytest.fail("Render reached"))
    monkeypatch.setattr(runner, "gemini_script", lambda *a, **k: pytest.fail("Hosted writer reached"))
    voice = StopBeforeRender()
    report = runner.run(tmp_path / "sources", tmp_path / "out", tmp_path / "ledger.json",
                        TODAY, count=1, voice=voice, publication=True)
    assert report["provider_candidates_attempted"] == 0
    assert [item["reason"] for item in report["rejected"][:4]] == ["insufficient_evidence"] * 4
    assert len(voice.calls) == 1 and "Super Yacht" in voice.calls[0]
    assert report["rejected"][-1]["selection_pass"] == "evergreen"
    assert report["produced"] == 0

    second = runner.run(tmp_path / "sources", tmp_path / "out", tmp_path / "ledger.json",
                        TODAY, count=1, voice=StopBeforeRender(), publication=True)
    assert second["candidate_rejections"]["unchanged_rejection"] == len(HEADLINES)

    journal = load_publication_history(journal_path)
    assert all(candidate_state(journal, card) == "rejected" for card in cards)
    evergreen, _, _ = next(eligible_evergreen(journal, runner._assets(ROOT / "assets/broll")))
    assert candidate_state(journal, evergreen) == "attempted"
    journal["entries"].append({"source_url": evergreen.source_url, "status": "pending"})
    assert candidate_state(journal, evergreen) == "reserved"
    journal["entries"][-1]["status"] = "uncertain"
    assert candidate_state(journal, evergreen) == "reserved"
    assert not list(eligible_evergreen(journal, runner._assets(ROOT / "assets/broll")))
    journal["entries"][-1].update(status="succeeded", upload_status="processed")
    assert candidate_state(journal, evergreen) == "published"


def test_production_writer_prefers_quota_tracked_free_model_and_keeps_source_hold(monkeypatch):
    from app.niche import gemini_writer, provider_router

    monkeypatch.setenv("FREE_TIER_APIS_ENABLED", "true")
    calls = []

    def route(prompt, *, timeout, providers):
        calls.append(providers)
        assert "ARTICLE EVIDENCE" in prompt
        return provider_router.RouteResult("openrouter", "test-free", "INSUFFICIENT_SOURCE", "OK")

    monkeypatch.setattr(provider_router, "generate_with_failover", route)
    monkeypatch.setattr(gemini_writer, "_groq_direct", lambda *a, **k: pytest.fail("direct writer reached"))
    card = RICH_STORIES[0]
    with pytest.raises(InsufficientStoryEvidence, match="Provider marked"):
        gemini_writer.gemini_script(card, source_text=card.summary, production_evidence=True)
    assert calls == [("openrouter",)]
