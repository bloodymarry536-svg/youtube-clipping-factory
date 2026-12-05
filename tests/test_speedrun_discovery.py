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

    comparable = board("rankone")
    second = board("runnerup", place=2)["runs"][0]
    for entry in (comparable["runs"][0], second):
        entry["run"].update(game="om1mx362", category="any", values={"platform": "pc"})
    second["run"]["times"]["primary_t"] = 7477
    comparable["runs"].append(second)

    mismatch = json.loads(json.dumps(comparable))
    mismatch["runs"][0]["run"].update(id="different", weblink=f"https://{HOST}/gtav/runs/different")
    mismatch["runs"][1]["run"]["values"] = {"platform": "console"}

    def fetch(url, host, limit, deadline):
        assert host == HOST
        if "yo1yv1q5" in url:
            raise OSError("Feed unavailable")
        return json.dumps({"data": [
            comparable, board("rankone"), mismatch, board("unverified", status="new"),
            board("ranktwo", place=2), board("older", day="2026-11-01"),
        ]})

    results, sources = recent_leaderboard_results(date(2026, 12, 5), fetch=fetch)
    assert [result["run_id"] for result in results] == ["rankone", "different"]
    assert results[0]["players"] == ["Test Runner"]
    assert results[0]["status"] == "gameplay_permission_required"
    assert results[0]["comparison"]["gap_seconds"] == 85.0
    assert results[0]["comparison"]["runner_up"]["run_id"] == "runnerup"
    assert "comparison" not in results[1]
    assert [source["ok"] for source in sources] == [True, False]
    from app.niche.speedrun_discovery import comparison_brief

    brief = comparison_brief(results[0], date(2026, 12, 5))
    assert brief["status"] == "editorial_review_required"
    assert len(brief["beats"]) == 4
    assert "85 seconds" in brief["beats"][0]["narration"]
    assert "2 hours, 3 minutes and 12 seconds" in brief["beats"][1]["narration"]
    assert "Any percent" in brief["beats"][2]["narration"]
    assert "Check the category first" in brief["beats"][3]["narration"]
    assert brief["beats"][3]["narration"].endswith("?")
    assert brief["narration_estimate"]["word_count"] > 0
    assert brief["timing_graphics"]["markers"][0]["clock"] == "2:03:12"
    assert brief["beats"][1]["evidence"] == [
        f"https://{HOST}/gtav/runs/rankone", f"https://{HOST}/gtav/runs/runnerup",
    ]
    graphics = brief["timing_graphics"]
    assert graphics["overview_axis"] == [0, 7477.0]
    assert graphics["detail_axis"] == [7307.0, 7562.0]
    assert graphics["detail_label"] == "Magnified finish gap"
    assert [m["seconds"] for m in graphics["markers"]] == [7392.0, 7477.0]
    assert graphics["gap_seconds"] == 85.0
