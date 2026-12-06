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
    windows[3].update(role="payoff", story_source=archive.source_url,
                      payoff_evidence="At launch, Rockstar offered ten dives per day.")
    report = plan_stories(candidates, windows, [], TODAY, recent_media=["0"])
    assert report["winner"] == archive.id
    assert [shot["asset_id"] for shot in report["candidates"][0]["shots"]] == ["1", "3"]
    assert report["candidates"][1]["status"] == "source_evidence_required"
    assert plan_stories(candidates, windows, [archive], TODAY)["winner"] is None
    # Multiple windows from one source cannot serve as both hook and payoff.
    repeated = [dict(window, asset_id="same") for window in windows]
    blocked = plan_stories(candidates, repeated, [], TODAY)["candidates"][0]
    assert [shot["beat"] for shot in blocked["missing_shots"]] == [0]


def test_replay_reports_missing_footage_without_using_network(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("offline replay cannot use a provider")
    monkeypatch.setattr("app.niche.daily_brief.discover", forbidden)
    monkeypatch.setattr("app.niche.daily_brief.acquire_illustrations", forbidden)
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(json.dumps({"news": []}))
    video = tmp_path / "unmatched.mp4"
    video.write_bytes(b"replacement export")
    review = tmp_path / "review.json"
    review.write_text(json.dumps({"export_sha256": "0" * 64}))
    result = replay_report(tmp_path, tmp_path / "ledger.json", None, snapshot, TODAY,
                           cue_reviews=[(video, review)])
    assert result["export_timing"][0]["status"] == "invalid_review"
    assert "different export" in result["export_timing"][0]["reason"]
    assert result["winner"] is None
    assert len(result["candidates"]) == 2
    assert all(row["status"] == "footage_required" for row in result["candidates"])
    assert (tmp_path / "brief-preflight.json").exists()
    train = next(row for row in result["candidates"] if "freight train" in row["card"]["title"])
    assert [shot["role"] for shot in train["shots"]] == ["payoff"]
    assert [gap["role"] for gap in train["missing_shots"]] == ["hook"]
    priorities = result["sourcing_priorities"]
    assert priorities[0]["openers"] == 1
    assert any(row["concepts"] == ["skydiving"] for row in priorities)


def test_payoff_requires_reviewed_claim_and_distinct_source():
    train, _ = reviewed_mechanics()
    opener = {"asset_id": "opener", "source_sha1": "shared", "title": "Moving train",
              "concepts": ["train"], "approved": True, "start": 0, "end": 2}
    visual = dict(opener, asset_id="different-encode", role="payoff", story_source=train.source_url,
                  payoff_evidence="Driving the locomotive gave the crew a route into the factory.")
    candidates = [(train, True, True)]
    assert plan_stories(candidates, [opener, visual], [], TODAY)["winner"] is None
    visual["source_sha1"] = "original-diagram"
    assert plan_stories(candidates, [opener, visual], [], TODAY)["winner"] == train.id
    visual["payoff_evidence"] = "An unsupported claim about the factory."
    assert plan_stories(candidates, [opener, visual], [], TODAY)["winner"] is None


def test_old_news_stays_out_of_current_shortlist():
    archive, _ = reviewed_mechanics()
    results = plan_stories([(archive, True, False)], [], [], TODAY)
    assert results["candidates"][0]["status"] == "stale_news"
    results = plan_stories([(archive, True, True)], [], [], TODAY)
    assert results["candidates"][0]["status"] == "footage_required"
