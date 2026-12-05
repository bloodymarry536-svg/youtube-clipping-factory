from datetime import date
import json

from app.niche.speedrun_discovery import HOST, recent_leaderboard_results


def test_only_recent_verified_first_place_runs_with_public_evidence_are_shortlisted():
    def board(run_id, status="verified", place=1, day="2026-12-04"):
        return {
            "game": "om1mx362", "level": None, "category": {"data": {"name": "Any%"}},
            "weblink": f"https://{HOST}/gtav?h=any",
            "players": {"data": [{"rel": "user", "id": "runner", "names": {"international": "Test Runner"}}]},
            "runs": [{"place": place, "run": {
                "id": run_id, "status": {"status": status, "verify-date": day},
                "date": day, "times": {"primary_t": 7392},
                "weblink": f"https://{HOST}/gtav/runs/{run_id}",
                "players": [{"rel": "user", "id": "runner"}],
            }}],
        }

    def fetch(url, host, limit, deadline):
        assert host == HOST
        if "yo1yv1q5" in url:
            raise OSError("Feed unavailable")
        return json.dumps({"data": [
            board("rankone"), board("rankone"), board("unverified", status="new"),
            board("ranktwo", place=2), board("older", day="2026-11-01"),
        ]})

    results, sources = recent_leaderboard_results(date(2026, 12, 5), fetch=fetch)
    assert [result["run_id"] for result in results] == ["rankone"]
    assert results[0]["players"] == ["Test Runner"]
    assert results[0]["status"] == "gameplay_permission_required"
    assert [source["ok"] for source in sources] == [True, False]
