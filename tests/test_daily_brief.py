from datetime import date
import json

from app.niche import daily_brief


def test_daily_intake_reuses_history_and_holds_failed_media(monkeypatch, tmp_path):
    today = date(2026, 12, 5)
    covered, unseen = list(daily_brief.reviewed_mechanics())
    ledger = tmp_path / "history.json"
    card_data = covered.to_dict()
    card_data.pop("id")
    state = {covered.id: {"card": card_data, "media": ["already-used"]}}
    ledger.write_text(json.dumps(state))
    monkeypatch.setattr(daily_brief, "discover", lambda **kwargs: [])
    monkeypatch.setattr(daily_brief, "previous_frames", lambda rows: ())

    def probe(title, summary, root, used, *, prior_frames):
        assert title == unseen.title
        assert used == {"already-used"}
        raise ValueError("No eligible footage")

    monkeypatch.setattr(daily_brief, "acquire_illustrations", probe)
    report = daily_brief.prepare_report(tmp_path / "out", ledger, today=today)
    assert report["status"] == "media_unavailable"
    assert report["media_error"] == "No eligible footage"
    assert json.loads(ledger.read_text()) == state
    assert json.loads((tmp_path / "out" / "brief-intake.json").read_text()) == report


def test_daily_intake_skips_production_events_and_recent_probes(monkeypatch, tmp_path):
    today = date(2026, 12, 5)
    covered, unseen = list(daily_brief.reviewed_mechanics())
    journal = tmp_path / "publications.json"
    journal.write_text(json.dumps({"version": 1, "entries": [{
        "clip_key": "news-url:covered", "status": "uncertain",
        "quota_day": today.isoformat(), "source_url": covered.source_url,
        "title": covered.title, "summary": covered.summary, "visibility": "public",
    }]}))
    probes = tmp_path / "probes.json"
    monkeypatch.setattr(daily_brief, "discover", lambda **kwargs: [])
    attempts = []

    def probe(title, *args, **kwargs):
        attempts.append(title)
        raise ValueError("No eligible footage")

    monkeypatch.setattr(daily_brief, "acquire_illustrations", probe)
    before = journal.read_bytes()
    for day in (today, date(2026, 12, 6)):
        report = daily_brief.prepare_report(
            tmp_path / str(day), tmp_path / "missing-creator-ledger.json",
            publications=journal, probe_state=probes, today=day,
        )
    assert attempts == [unseen.title]
    assert report["status"] == "no_candidate"
    assert report["protected_publication_events"] == 1
    assert {entry["reason"] for entry in report["rejected"]} == {
        "Protected publication event", "Media probed in the last seven days",
    }
    assert journal.read_bytes() == before


def test_coverr_leads_filter_titles_and_never_export_download_links(monkeypatch):
    def candidates(queries, key):
        assert queries == ["skydiving", "parachute jump"]
        return iter([
            ({"id": "a", "title": "Packing a parachute"}, "signed-private-url", queries[0]),
            ({"id": "b", "title": "Skydiving above the coast"}, "signed-private-url", queries[0]),
        ])

    monkeypatch.setattr(daily_brief, "coverr_candidates", candidates)
    leads = daily_brief.coverr_leads("GTA Online skydiving challenge", "test")
    assert [item["source_id"] for item in leads] == ["b"]
    assert leads[0]["status"] == "pending_visual_and_asset_rights_review"
    assert "signed-private-url" not in json.dumps(leads)


def test_editorial_leads_are_not_promoted_to_media_or_script_input(monkeypatch, tmp_path):
    today = date(2026, 12, 5)
    lead = daily_brief.Card("GTA speedrunner reportedly set a new record", "https://example.com/record",
                            "Example", today.isoformat(), "rumor")
    monkeypatch.setattr(daily_brief, "discover", lambda **kwargs: [])
    monkeypatch.setattr(daily_brief, "reviewed_mechanics", lambda: [])
    monkeypatch.setattr(daily_brief, "recent_leaderboard_results", lambda today: ([], []))
    monkeypatch.setattr(daily_brief, "collect", lambda *args, **kwargs: ([lead], []))

    def unexpected_probe(*args, **kwargs):
        raise AssertionError("Unverified editorial lead entered media path")

    monkeypatch.setattr(daily_brief, "acquire_illustrations", unexpected_probe)
    report = daily_brief.prepare_report(tmp_path / "out", tmp_path / "history",
                                        discovery_sources=tmp_path / "feeds", today=today)
    assert report["status"] == "no_candidate"
    assert report["unverified_editorial_leads"] == [
        {"card": lead.to_dict(), "category": "rumor_or_theory", "status": "source_verification_required"},
    ]
