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
        return candidates(bytes(raw), datetime.now(timezone.utc))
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
    return next((s for s in signals if s["motif"] in words and s["motif"] not in used), None)


def matches(signal, title, script, plan, picks):
    if not signal or not picks:
        return False
    motif = signal["motif"]
    return (bool(re.search(r"\b" + re.escape(signal["word"]) + r"\b", script, re.I))
            and motif in plan["visual_requirements"][1].lower().split()
            and motif in picks[1][1]
            and not re.search(r"\b" + motif + r"\b", title + " " + script, re.I)
            and not any(k in (title + " " + script).lower() for k in TOPICS))
