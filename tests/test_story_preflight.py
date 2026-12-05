from datetime import date
import json

from app.niche.autonomous_creator import reviewed_mechanics
from app.niche.cards import Card
from app.niche.daily_brief import replay_report
from app.niche.story_preflight import plan_stories


TODAY = date(2026, 12, 5)


def test_evergreen_requires_distinct_relevant_reviewed_shots():
    _, archive = reviewed_mechanics()
    thin = Card("GTA Online new feature rumour", "https://example.com/gta", "Example", str(TODAY))
    candidates = [(thin, False, False), (archive, True, True)]
    windows = [
        {"asset_id": str(i), "title": "Parachute jump", "concepts": ["skydiving"],
         "approved": i != 4, "start": 0, "end": 3}
        for i in range(5)
    ]
    report = plan_stories(candidates, windows, [], TODAY, recent_media=["0"])
    assert report["winner"] == archive.id
    assert [shot["asset_id"] for shot in report["candidates"][0]["shots"]] == ["1", "2", "3"]
    assert report["candidates"][1]["status"] == "source_evidence_required"
    assert plan_stories(candidates, windows, [archive], TODAY)["winner"] is None
    # Multiple windows from one source cannot fill an entire Short.
    repeated = [dict(window, asset_id="same") for window in windows]
    blocked = plan_stories(candidates, repeated, [], TODAY)["candidates"][0]
    assert [shot["beat"] for shot in blocked["missing_shots"]] == [1, 2]


def test_replay_reports_missing_footage_without_using_network(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("offline replay cannot use a provider")
    monkeypatch.setattr("app.niche.daily_brief.discover", forbidden)
    monkeypatch.setattr("app.niche.daily_brief.acquire_illustrations", forbidden)
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(json.dumps({"news": []}))
    result = replay_report(tmp_path, tmp_path / "ledger.json", None, snapshot, TODAY)
    assert result["winner"] is None
    assert len(result["candidates"]) == 2
    assert all(row["status"] == "footage_required" for row in result["candidates"])
    assert (tmp_path / "brief-preflight.json").exists()
    priorities = result["sourcing_priorities"]
    assert priorities[0]["openers"] == 1
    assert any(row["concepts"] == ["skydiving"] for row in priorities)
