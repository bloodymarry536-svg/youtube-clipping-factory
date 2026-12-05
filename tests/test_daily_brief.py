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
