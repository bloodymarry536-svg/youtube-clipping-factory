"""Bounded public trend lookup. Only editorially defined words enter the writer prompt."""
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import re
import xml.etree.ElementTree as ET

FEED = "https://trends.google.com/trending/rss?geo=US"
LIMIT = 512 * 1024
# Exact search terms, a narrative clue, and an incidental background motif.
TOPICS = {
    "avengers doomsday": ("midnight", "lightning"),
    "avengers": ("midnight", "lightning"),
    "formula 1": ("pit stop", "supercar"),
    "f1": ("pit stop", "supercar"),
    "world cup": ("final whistle", "crowd"),
    "minecraft": ("blocks", "building"),
    "gta 6": ("six", "neon"),
    "grand theft auto vi": ("six", "neon"),
    "super bowl": ("halftime", "crowd"),
    "lunar eclipse": ("moon", "shadow"),
    "solar eclipse": ("sun", "shadow"),
}


def candidates(raw, now):
    if len(raw) > LIMIT or b"<!DOCTYPE" in raw.upper() or b"\x00" in raw:
        return []
    root = ET.fromstring(raw)
    result = []
    for item in root.findall("./channel/item")[:100]:
        key = " ".join(re.findall(r"[a-z0-9]+", (item.findtext("title") or "").lower()))
        if key not in TOPICS:
            continue
        try:
            when = parsedate_to_datetime(item.findtext("pubDate") or "")
            if when.tzinfo is None or not timedelta(0) <= now - when <= timedelta(hours=24):
                continue
        except (ValueError, TypeError, OverflowError):
            continue
        word, motif = TOPICS[key]
        result.append(dict(topic=key, source=FEED, observed_at=now.isoformat(),
                           started_at=when.isoformat(), word=word, motif=motif))
    return result


def fetch():
    try:
        import httpx
    except ImportError:
        return []
    try:
        with httpx.stream("GET", FEED, timeout=5, follow_redirects=False,
                          headers={"Accept-Encoding": "identity"}) as response:
            response.raise_for_status()
            raw = bytearray()
            for chunk in response.iter_bytes():
                if len(raw) + len(chunk) > LIMIT:
                    return []
                raw.extend(chunk)
        signals = candidates(bytes(raw), datetime.now(timezone.utc))
        print(f"Trend feed returned {len(signals)} eligible signals before footage and repeat checks.")
        return signals
    except (OSError, ValueError, ET.ParseError, LookupError, httpx.HTTPError):
        print("::warning::Trend feed unavailable. Using evergreen fiction.")
        return []


def choose(signals, footage, recent):
    from .story_direction import tokens, usable
    words = set()
    for entry in footage:
        if entry.get("id") and usable(entry) and entry.get("capabilities", {}).get("canDownload") is not False:
            words.update(tokens(entry.get("name", "")))
    used = {r["trend_clue"]["motif"] for r in recent if r.get("trend_clue")}
    available = [s for s in signals if s["motif"] not in used]
    if not words or not available:
        return None
    for signal in available:
        if signal["motif"] in words:
            return signal
    return dict(available[0], needs_insert=True)


def matches(signal, title, script, plan, picks):
    if not signal or not picks:
        return False
    motif = signal["motif"]
    return (bool(re.search(r"\b" + re.escape(signal["word"]) + r"\b", script, re.I))
            and motif in plan["visual_requirements"][1].lower().split()
            and (motif in picks[1][1] or (signal.get("needs_insert") and picks[1][1]))
            and not re.search(r"\b" + motif + r"\b", title + " " + script, re.I)
            and not any(k in (title + " " + script).lower() for k in TOPICS))


# Original background inserts. Never forward feed text, narration, or Drive media.
INSERTS = {
    "lightning": "From a pedestrian's eye level on a wet city street, an ordinary courier passes. Far behind him a fork of lightning briefly illuminates a rooftop clock with both hands pointing straight up.",
    "supercar": "Sidewalk view of a parked red supercar. In the background two mechanics in plain overalls exchange a single tire in perfect synchronization.",
    "crowd": "From a street food stall a crowd crosses a coastal boulevard. In the distance two passersby silently lift their arms in victory together.",
    "building": "Street level view of a modern apartment building. A distant maintenance crane lowers a single cube into a stepped skyline of square balconies.",
    "neon": "From a pedestrian's viewpoint a taxi passes down a dark boulevard. Six small pink neon lamps briefly illuminate one after another behind it.",
    "shadow": "Sidewalk level view of a palm lined plaza. A round shadow drifts across a distant wall while a pedestrian walks past.",
}


def stage_insert(rows, directory, now):
    """Queue at most one fresh optional background shot in the existing review batch."""
    from pathlib import Path
    import hashlib
    import json
    for row in rows:
        clue = row.get("trend_clue") or {}
        if (row.get("status") != "waiting" or row.get("series") != "trend"
                or clue.get("visibility_verified") is not False or clue.get("beat") != 2
                or clue.get("source") != FEED or clue.get("motif") not in INSERTS
                or TOPICS.get(clue.get("topic")) != (clue.get("word"), clue.get("motif"))
                or hashlib.sha256(row["script"].encode()).hexdigest()[:24] != row.get("id")):
            continue
        try:
            age = now - datetime.fromisoformat(clue["started_at"])
        except (KeyError, ValueError, TypeError):
            continue
        if not timedelta(0) <= age <= timedelta(hours=24):
            continue
        request = dict(story_id=row["id"], beat=2, review_required=True,
                       reason="trend_insert_unverified", prompt="", motif=clue["motif"])
        path = Path(directory) / "review-wan-trend.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(dict(version=1, requests=[request])), encoding="utf-8")
        return
