import json
from datetime import date, datetime, timezone

from app.niche import autonomous_creator


def test_discovery_accepts_only_recent_official_publisher_announcements(monkeypatch):
    body = "GTA Online features snowy streets and new race routes. [img]image data[/img] " \
           "[url=https://www.rockstargames.com/newswire/article/test/story?utm_source=steam]Full details[/url]"
    official = {"title": "Snow returns to GTA Online", "contents": body,
                "date": datetime(2026, 12, 4, tzinfo=timezone.utc).timestamp(),
                "feedname": "steam_community_announcements", "author": "rockstarintl_steam"}
    response = {"appnews": {"appid": 3240220, "newsitems": [
        {**official, "author": "someuser"}, {**official, "date": 1000},
        {**official, "contents": body.replace("www.rockstargames.com", "example.org")}, official,
    ]}}
    monkeypatch.setattr(autonomous_creator, "get_bytes", lambda *_: json.dumps(response).encode())
    cards = list(autonomous_creator.discover(today=date(2026, 12, 5)))
    assert len(cards) == 1
    assert cards[0].source_url == "https://www.rockstargames.com/newswire/article/test/story"
    assert "snowy streets" in cards[0].summary
    assert "image data" not in cards[0].summary


def test_historical_scripts_reject_exact_and_near_duplicates():
    from app.niche.creator_history import script_key, script_repeated

    original = "Snow covers the roads of Los Santos, and the new seasonal event changes how the whole city feels."
    history = [{"script_key": script_key(original)}]
    assert script_repeated(original.upper(), history)
    assert script_repeated(original.replace("whole city", "entire town"), history)
    assert not script_repeated("The museum has paintings and other artwork.", history)


def test_future_snowfall_narration_uses_future_tense():
    from app.niche.cards import Card

    card = Card("Los Santos holiday snow", "https://www.rockstargames.com/", "Rockstar Games",
                "2099-12-04", "news",
                "December 17–January 6: Los Santos goes snowblind for the holidays.")
    assert autonomous_creator._scheduled_snow(
        "Los Santos goes snowblind for the holidays. This change means players can now enjoy seasonal events.",
        card,
    ) == "Los Santos will see snow for the holidays. This change means players will get seasonal events."


def test_expired_monthly_promotion_is_filtered_before_writer():
    from datetime import date
    from app.niche.autonomous_creator import _expired_monthly_event
    from app.niche.cards import Card

    source = "https://www.rockstargames.com/newswire/article/test"
    seasonal = Card("Experience Halloween Thrills All Throughout October in GTA Online",
                    source, "Rockstar Games", "2026-10-01")
    assert _expired_monthly_event(seasonal, date(2026, 12, 5))
    assert not _expired_monthly_event(seasonal, date(2026, 10, 25))
    evergreen = Card("The Kortz Center Heist Now Available in GTA Online",
                    source, "Rockstar Games", "2026-10-01")
    assert not _expired_monthly_event(evergreen, date(2026, 12, 5))


def test_creator_priority_preserves_freshness_then_prefers_identifiable_subject():
    from datetime import date
    from app.niche.autonomous_creator import _creator_candidate_priority
    from app.niche.cards import Card

    url = "https://www.rockstargames.com/newswire/article/test"
    old_action = Card("GTA Online: Police vehicle pursuit", url, "Rockstar Games", "2026-07-24")
    old_generic = Card("GTA Online: The Business Rivalries Event", url, "Rockstar Games", "2026-09-10")
    fresh = Card("GTA Online: The latest festival returns", url, "Rockstar Games", "2026-12-03")
    now = date(2026, 12, 5)
    assert _creator_candidate_priority(fresh, now) > _creator_candidate_priority(old_action, now)
    assert _creator_candidate_priority(old_action, now) > _creator_candidate_priority(old_generic, now)


def test_local_writer_rejection_survives_runs_but_retries_changed_source(tmp_path, monkeypatch):
    import json
    from dataclasses import replace
    from datetime import datetime, timezone

    from app.niche import autonomous_creator as creator
    from app.niche.cards import Card

    card = Card("GTA Online: Police vehicle pursuit", "https://example.test/story", "Test",
                datetime.now(timezone.utc).date().isoformat(), summary="A source-backed story.")
    current = [card]
    attempted = []

    def reject(candidate, feedback, directory):
        attempted.append(candidate.summary)
        raise creator.CreatorScriptRejected("grounding attempts exhausted")

    monkeypatch.setattr(creator, "discover", lambda **kwargs: current)
    monkeypatch.setattr(creator, "reviewed_mechanics", lambda: ())
    monkeypatch.setattr(creator, "_prepare", reject)
    monkeypatch.setattr(creator, "refresh_consumer_learning", lambda weights: {})
    monkeypatch.setenv("NICHE_IMPACT_VOICE", "0")
    monkeypatch.setattr(creator.settings, "youtube_upload_enabled", False)
    monkeypatch.setattr(creator.settings, "youtube_public_autopublish_enabled", False)
    ledger = tmp_path / "history.json"
    assert creator.run_autonomous(tmp_path / "first", ledger, 1) == 2
    assert creator.run_autonomous(tmp_path / "second", ledger, 1) == 2
    assert len(attempted) == 1
    repeat = json.loads((tmp_path / "second/manifest_reviewed.json").read_text())
    assert repeat["candidate_attempted"] == 0
    current[0] = replace(card, summary="Additional independent evidence.")
    assert creator.run_autonomous(tmp_path / "third", ledger, 1) == 2
    assert len(attempted) == 2


def test_concrete_announcement_uses_lead_without_unrelated_sections():
    from app.niche.autonomous_creator import _lead_subject_evidence
    from app.niche.cards import Card

    lead = (
        "Rockstar Games. GTA Online. The new pursuit vehicle joins the fleet in Los Santos. "
        "Players can drive the Pegassi Ignus Pursuit. The designers combined an aerodynamic "
        "body with the styling of the local police department. The vehicle was available "
        "through the in-game dealership when the announcement was issued."
    )
    summary = lead + " WINTER, NOWHERE IN PARTICULAR: THIS WEEK’S PRIMARY TARGET A painting appears in the museum."
    card = Card("GTA Online: New law enforcement vehicle", "https://example.test/ignus",
                "Rockstar Games", "2026-07-24", summary=summary)
    assert _lead_subject_evidence(card).summary == lead
    general = Card("GTA Online holiday schedule", card.source_url, card.source_name,
                   card.published, summary=summary)
    assert _lead_subject_evidence(general).summary == summary


def test_vehicle_comparison_requires_comparative_source_statement(monkeypatch):
    from dataclasses import replace
    from app.niche import autonomous_creator as creator
    from app.niche.cards import Card

    card = Card("GTA Online: New police pursuit vehicle", "https://example.test/ignus",
                "Rockstar Games", "2026-07-24", summary="The car combines aerodynamic styling with a high-speed look.")
    monkeypatch.setattr(creator, "_valid_script", lambda text, **_: [text])
    assert not creator._valid_creator_script("Police can reach higher speeds.", card)
    assert creator._valid_creator_script("The car has aerodynamic styling.", card)
    supported = replace(card, summary="Rockstar confirmed the vehicle can reach higher speeds.")
    assert creator._valid_creator_script("Police can reach higher speeds.", supported)


def test_pursuit_draft_cannot_open_with_generic_traffic(tmp_path):
    import pytest
    from app.niche.autonomous_creator import render_illustration

    media = {tmp_path / "traffic.mp4": {
        "seconds": 7.5, "concepts": ["car"], "source_sha1": "traffic", "title": "Road traffic in Ljubljana",
    }}
    with pytest.raises(ValueError, match="identified a pursuit"):
        render_illustration({"script": "In GTA Online, a police car chase starts."},
                            media, [], 18, 5, tmp_path, tmp_path / "out.mp4")


def test_pursuit_acquisition_waits_for_a_screened_opener(monkeypatch, tmp_path):
    import pytest
    from app.niche import autonomous_creator as creator

    monkeypatch.setattr(creator, "screen_version", lambda: "test")
    monkeypatch.setattr(creator, "candidates", lambda *args, **kwargs: iter([
        {"title": "Road traffic in Ljubljana", "source_sha1": "traffic", "concepts": ["car"]},
    ]))
    monkeypatch.setattr(creator, "get_bytes", lambda *args: pytest.fail("Do not download generic traffic"))
    with pytest.raises(ValueError, match="identified a pursuit"):
        creator.acquire_illustrations("GTA Online police car chase", "", tmp_path, set())

    traffic = {"title": "Road traffic in Ljubljana"}
    pursuit = {"title": "Police car pursuit"}
    accepted = {}
    ordered = creator._pursuit_first(iter([traffic, pursuit]), accepted)
    assert next(ordered) == pursuit
    accepted["screened"] = pursuit
    assert list(ordered) == [traffic]


def test_archive_mechanic_uses_canonical_reviewed_source(tmp_path):
    import json
    import pytest
    from app.niche.autonomous_creator import reviewed_mechanics
    from app.niche.local_visual_director import _concepts

    entries = list(reviewed_mechanics())
    assert all(card.kind == "fact" for card in entries)
    assert any("train" in _concepts(card.title) for card in entries)
    assert "skydiving" in _concepts("Parachutes and a skydive")
    registry = tmp_path / "archive.json"
    registry.write_text(json.dumps([{
        "title": entries[0].title, "published": entries[0].published,
        "source_url": "https://www.gamespot.com.example.org/articles/story", "facts": [entries[0].summary],
    }]))
    with pytest.raises(ValueError, match="canonical reviewed editorial source"):
        list(reviewed_mechanics(registry))


def test_archive_opportunity_prepares_media_before_writer(monkeypatch, tmp_path):
    from app.niche import autonomous_creator as creator

    card = next(creator.reviewed_mechanics())
    monkeypatch.setattr(creator, "reviewed_mechanics", lambda: [card])
    monkeypatch.setenv("NICHE_CREATOR_ARCHIVE_ONLY", "1")
    monkeypatch.setenv("NICHE_IMPACT_VOICE", "0")
    monkeypatch.setattr(creator.settings, "youtube_upload_enabled", False)
    monkeypatch.setattr(creator.settings, "youtube_public_autopublish_enabled", False)
    monkeypatch.setattr(creator, "refresh_consumer_learning", lambda weights: {})
    calls = []

    def no_media(*args, **kwargs):
        calls.append("media")
        raise ValueError("No eligible footage")

    monkeypatch.setattr(creator, "acquire_illustrations", no_media)
    monkeypatch.setattr(creator, "_prepare", lambda *args: calls.append("writer"))
    assert creator.run_autonomous(tmp_path / "out", tmp_path / "history.json", 1) == 2
    assert calls == ["media"]


def test_archive_writer_uses_verified_evidence_without_a_rewrite(monkeypatch):
    import pytest
    from app.niche import autonomous_creator as creator

    card = next(creator.reviewed_mechanics())
    monkeypatch.delenv("NICHE_LOCAL_CREATOR_MODEL", raising=False)
    monkeypatch.setattr(creator, "gemini_script", lambda *args, **kwargs: pytest.fail("Evidence was sufficient"))
    narration, writer = creator._write_story(card, {})
    assert writer["provider"] == "reviewed_evidence_selection"
    assert creator._valid_creator_script(narration, card)
    assert "freight train" in narration


def test_skydiving_media_requires_action_in_title():
    from app.niche.autonomous_creator import _illustration_title_ok

    wanted = {"skydiving"}
    assert not _illustration_title_ok("How to Pack a Parachute", wanted, pursuit=False)
    assert not _illustration_title_ok(
        "331st Guards Parachute Landing Regiment's BMD-2 firing at the Pesochnoye TG",
        wanted, pursuit=False,
    )
    assert _illustration_title_ok("Banzai Skydiving", wanted, pursuit=False)
    assert _illustration_title_ok("Parachute landing", wanted, pursuit=False)


def test_drastically_different_scripts_cannot_reuse_closing_question():
    from app.niche.creator_history import closing_question_key, script_key, script_repeated

    first = "A freight train carried the crew to the factory. Would you drive the train or take the road?"
    second = "Gold medals on all ten dives unlocked a bonus. Would you drive the train or take the road?"
    distinct = "Gold medals on all ten dives unlocked a bonus. Which dive would you try for gold first?"
    history = [{"script_key": script_key(first), "closing_question_key": closing_question_key(first)}]
    assert script_repeated(second, history)
    assert not script_repeated(distinct, history)
    assert script_repeated(first, [{"script_key": script_key(first)}])
