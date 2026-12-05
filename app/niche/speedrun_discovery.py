"""Read-only primary-source evidence for recent GTA leaderboard results."""
from datetime import date, timedelta
from decimal import Decimal
import json
import re
import time
from urllib.parse import urlsplit

from .fresh_media import get_bytes
from .story_quality import estimate_narration_duration

HOST = "www.speedrun.com"
GAMES = (
    ("om1mx362", "Grand Theft Auto V"),
    ("yo1yv1q5", "Grand Theft Auto: San Andreas"),
)


def _public_link(value, path):
    link = urlsplit(value)
    return link.scheme == "https" and link.netloc == HOST and re.fullmatch(path, link.path)


def _verified_run(placed, names, today):
    run = placed["run"]
    played = date.fromisoformat(run["date"])
    verified = date.fromisoformat(run["status"]["verify-date"][:10])
    seconds = run["times"]["primary_t"]
    if (run["status"]["status"] != "verified" or not played <= verified <= today
            or type(seconds) not in (int, float) or not 0 < seconds < 86400):
        return None
    run_id = run["id"]
    run_url = run["weblink"]
    if not re.fullmatch(r"[a-z0-9]+", run_id) or not _public_link(run_url, rf"/[a-z0-9_-]+/runs/{run_id}"):
        return None
    players = [names.get(row["id"]) if row["rel"] == "user" else row.get("name")
               for row in run["players"]]
    if not players or not all(isinstance(name, str) and name.strip() for name in players):
        return None
    return {"run_id": run_id, "players": players, "place": placed["place"],
            "time_seconds": seconds, "run_date": played.isoformat(),
            "verified_date": verified.isoformat(), "source_url": run_url}


def _record(board, game_id, game_name, oldest, today):
    category = board["category"]["data"]["name"]
    board_url = board["weblink"]
    if (board["game"] != game_id or board["level"] is not None or not category.strip()
            or not _public_link(board_url, r"/[a-z0-9_-]+")):
        return None
    names = {row["id"]: row.get("names", {}).get("international")
             for row in board["players"]["data"] if row.get("rel") == "user" and "id" in row}
    first = board["runs"][0]
    leader = _verified_run(first, names, today)
    if not leader or leader["place"] != 1 or leader["run_date"] < oldest.isoformat():
        return None
    record = {**leader, "game": game_name, "category": category,
              "leaderboard_url": board_url, "status": "gameplay_permission_required"}
    if len(board["runs"]) < 2:
        return record
    second = board["runs"][1]
    first_run = first["run"]
    second_run = second["run"]
    if (second.get("place") != 2 or not isinstance(first_run.get("values"), dict)
            or first_run["values"] != second_run.get("values")
            or first_run.get("game") != game_id or second_run.get("game") != game_id
            or not first_run.get("category") or first_run["category"] != second_run.get("category")):
        return record
    try:
        runner_up = _verified_run(second, names, today)
    except (KeyError, TypeError, ValueError, AttributeError):
        return record
    if runner_up and runner_up["run_id"] != leader["run_id"]:
        gap = Decimal(str(runner_up["time_seconds"])) - Decimal(str(leader["time_seconds"]))
        if gap > 0:
            record["comparison"] = {
                "runner_up": runner_up, "gap_seconds": float(gap),
                "scope": "first_and_second_on_current_leaderboard",
                "visuals": "original timing graphics",
                "status": "editorial_review_required",
            }
    return record


def _clock(seconds):
    minutes, remainder = divmod(Decimal(str(seconds)), 60)
    hours, minutes = divmod(int(minutes), 60)
    seconds_text = format(remainder.normalize(), "f")
    whole, separator, fraction = seconds_text.partition(".")
    return f"{hours}:{minutes:02d}:{int(whole):02d}{separator}{fraction}"


def _spoken_duration(seconds):
    hours, minutes, remainder = map(Decimal, _clock(seconds).split(":"))
    parts = [
        f"{format(value.normalize(), 'f')} {unit}{'' if value == 1 else 's'}"
        for value, unit in ((hours, "hour"), (minutes, "minute"), (remainder, "second"))
        if value
    ]
    return " and ".join(parts) if len(parts) < 3 else f"{parts[0]}, {parts[1]} and {parts[2]}"


def comparison_brief(leader, eligibility_date):
    """Write a review draft from verified facts, with original graphics as a plan."""
    comparison = leader["comparison"]
    second = comparison["runner_up"]
    gap = format(Decimal(str(comparison["gap_seconds"])).normalize(), "f")
    first_names = " and ".join(leader["players"])
    second_names = " and ".join(second["players"])
    board_url = leader["leaderboard_url"]
    first_time = Decimal(str(leader["time_seconds"]))
    second_time = Decimal(str(second["time_seconds"]))
    expected_gap = second_time - first_time
    if expected_gap <= 0 or float(expected_gap) != comparison["gap_seconds"]:
        raise ValueError("Timing graphics require the same positive gap as the verified times.")
    # Keep a zero-based overview and explicitly label the magnified view.
    zoom_start = max(Decimal(0), first_time - expected_gap)
    zoom_end = second_time + expected_gap
    category_spoken = leader["category"].replace("%", " percent").replace("AJS", "A J S")
    beats = [
        {
            "narration": f"Just {gap} seconds separated the top two runs on this {leader['game']} leaderboard.",
            "visual": "Animate two original finish markers and reveal the gap.",
            "evidence": [board_url, leader["source_url"], second["source_url"]],
        },
        {
            "narration": f"{first_names} finished first in {_spoken_duration(first_time)}. "
                         f"{second_names} took second in {_spoken_duration(second_time)}.",
            "visual": "Reveal both exact times on original clock graphics.",
            "evidence": [leader["source_url"], second["source_url"]],
        },
        {
            "narration": f"Here’s what makes that comparison fair. Both runs were listed under {category_spoken}.",
            "visual": "Show the exact category name beside the two clocks.",
            "evidence": [board_url],
        },
        {
            "narration": "Check the category first when comparing times. "
                         + ("Would you rather watch San Andreas with big skips, or a run that bans them?"
                            if leader["game"] == "Grand Theft Auto: San Andreas" and leader["category"] == "Any% (No AJS)"
                            else f"Would you try {category_spoken} in {leader['game']}, or pick a different category?"),
            "visual": "Highlight the finish gap and show the two run dates.",
            "evidence": [board_url],
        },
    ]
    return {
        "title": f"{leader['game']} speedrun leaders: {gap} seconds apart",
        "eligibility_date": eligibility_date.isoformat(),
        "status": "editorial_review_required",
        "visual_provenance": "Original timing graphics planned from leaderboard facts",
        "timing_graphics": {
            "unit": "seconds",
            "overview_axis": [0, float(second_time)],
            "detail_axis": [float(zoom_start), float(zoom_end)],
            "detail_label": "Magnified finish gap",
            "gap_seconds": float(expected_gap),
            "markers": [
                {"rank": 1, "label": first_names, "seconds": float(first_time),
                 "clock": _clock(first_time), "date": leader["run_date"]},
                {"rank": 2, "label": second_names, "seconds": float(second_time),
                 "clock": _clock(second_time), "date": second["run_date"]},
            ],
        },
        "beats": beats,
        "narration_estimate": estimate_narration_duration(" ".join(beat["narration"] for beat in beats)),
    }


def recent_leaderboard_results(today, *, fetch=get_bytes):
    """Return a bounded shortlist and per-game availability without downloading gameplay."""
    deadline = time.monotonic() + 24
    oldest = today - timedelta(days=14)
    records, availability = {}, []
    for game_id, game_name in GAMES:
        url = f"https://{HOST}/api/v1/games/{game_id}/records?top=2&max=10&embed=category,players"
        try:
            boards = json.loads(fetch(url, HOST, 2_000_000, deadline))["data"]
            if not isinstance(boards, list):
                raise ValueError("Unexpected leaderboard response")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            availability.append({"game": game_name, "ok": False, "error": type(exc).__name__})
            continue
        availability.append({"game": game_name, "ok": True, "boards_checked": min(len(boards), 10)})
        for board in boards[:10]:
            try:
                record = _record(board, game_id, game_name, oldest, today)
            except (IndexError, KeyError, TypeError, ValueError, AttributeError):
                continue
            if record:
                records.setdefault(record["run_id"], record)
    return sorted(records.values(), key=lambda record: record["verified_date"], reverse=True)[:3], availability
