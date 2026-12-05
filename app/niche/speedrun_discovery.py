"""Read-only primary-source evidence for recent GTA leaderboard results."""
from datetime import date, timedelta
import json
import re
import time
from urllib.parse import urlsplit

from .fresh_media import get_bytes

HOST = "www.speedrun.com"
GAMES = (
    ("om1mx362", "Grand Theft Auto V"),
    ("yo1yv1q5", "Grand Theft Auto: San Andreas"),
)


def _public_link(value, path):
    link = urlsplit(value)
    return link.scheme == "https" and link.netloc == HOST and re.fullmatch(path, link.path)


def _record(board, game_id, game_name, oldest, today):
    category = board["category"]["data"]["name"]
    if board["game"] != game_id or board["level"] is not None or not category.strip():
        return None
    placed = board["runs"][0]
    run = placed["run"]
    played = date.fromisoformat(run["date"])
    verified = date.fromisoformat(run["status"]["verify-date"][:10])
    seconds = run["times"]["primary_t"]
    if (placed["place"] != 1 or run["status"]["status"] != "verified"
            or not oldest <= played <= verified <= today
            or type(seconds) not in (int, float) or not 0 < seconds < 86400):
        return None
    run_id = run["id"]
    run_url = run["weblink"]
    if not re.fullmatch(r"[a-z0-9]+", run_id) or not _public_link(run_url, rf"/[a-z0-9_-]+/runs/{run_id}"):
        return None
    board_url = board["weblink"]
    if not _public_link(board_url, r"/[a-z0-9_-]+"):
        return None
    names = {row["id"]: row.get("names", {}).get("international")
             for row in board["players"]["data"] if row.get("rel") == "user" and "id" in row}
    players = [names.get(row["id"]) if row["rel"] == "user" else row.get("name")
               for row in run["players"]]
    if not players or not all(isinstance(name, str) and name.strip() for name in players):
        return None
    return {"run_id": run_id, "game": game_name, "category": category, "players": players,
            "place": 1, "time_seconds": seconds, "run_date": played.isoformat(),
            "verified_date": verified.isoformat(), "source_url": run_url,
            "leaderboard_url": board_url, "status": "gameplay_permission_required"}


def recent_leaderboard_results(today, *, fetch=get_bytes):
    """Return a bounded shortlist and per-game availability without downloading gameplay."""
    deadline = time.monotonic() + 24
    oldest = today - timedelta(days=14)
    records, availability = {}, []
    for game_id, game_name in GAMES:
        url = f"https://{HOST}/api/v1/games/{game_id}/records?top=1&max=10&embed=category,players"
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
