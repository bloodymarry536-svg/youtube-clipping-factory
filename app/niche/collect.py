"""Collect cards from RSS/Atom feeds. Nothing is invented: a card is a real feed item (title, link, date)."""
from __future__ import annotations
import json, re, time, urllib.error, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from .cards import Card, CardError, clean_feed_text, validate_card
from .production_quality import is_gta_relevant, classify_story_tag

UA = "Mozilla/5.0 (compatible; GTA-NEXT-niche-bot)"
_UNCONFIRMED_TITLE = re.compile(
    r"\b(?:rumou?rs?|leaks?|leaked|allegedly|reportedly|unconfirmed|fan theor(?:y|ies)|speculation)\b", re.I
)

def _local(tag: str) -> str: return tag.rsplit("}", 1)[-1]

def _date(text: str | None) -> str | None:
    if not text: return None
    text = text.strip()
    try: return parsedate_to_datetime(text).astimezone(timezone.utc).strftime("%Y-%m-%d")
    except (TypeError, ValueError): pass
    try: return datetime.fromisoformat(text.replace("Z", "+00:00")).strftime("%Y-%m-%d")
    except ValueError: return None

def _on_topic(title: str, summary: str) -> bool:
    # Part one of the gate: mandatory explicit GTA anchor in title or summary.
    return is_gta_relevant(title, summary)

def parse_feed(xml_text: str, source_name: str, kind: str = "news") -> list[Card]:
    if re.search(r"<!DOCTYPE|<!ENTITY", xml_text, re.I): raise CardError("Feed with DTD/entities rejected.")
    root = ET.fromstring(xml_text)
    out: list[Card] = []
    for item in root.iter():
        if _local(item.tag) not in ("item", "entry"): continue
        f: dict[str, str] = {}
        for ch in item:
            n = _local(ch.tag)
            if n == "link": f.setdefault("link", ch.get("href") or (ch.text or ""))
            elif n == "source": f.setdefault("publisher", clean_feed_text(ch.text))
            elif n in ("title", "description", "summary", "content", "encoded", "pubDate", "published", "updated"):
                f.setdefault(n, clean_feed_text(ch.text))
        date = _date(f.get("pubDate") or f.get("published") or f.get("updated"))
        title = clean_feed_text(f.get("title"))
        summary = clean_feed_text(" ".join(dict.fromkeys(f.get(k, "") for k in ("description", "summary", "content", "encoded") if f.get(k))))
        if not date or not f.get("link") or not title: continue
        if not _on_topic(title, summary): continue
        # Part two: assign an explicit angle tag before a card can reach Gemini.
        story_tag = classify_story_tag(title, summary)
        try:
            out.append(validate_card(Card(title, f["link"].strip(),
                f.get("publisher") or source_name, date,
                "rumor" if _UNCONFIRMED_TITLE.search(title) else kind, summary, story_tag)))
        except CardError: continue
    return out

def fetch(url: str, timeout: int = 20, tries: int = 3, sleep=time.sleep) -> str:
    """https only. Retries 429/5xx with backoff (the feed returned 503 once from a CI runner)."""
    if not url.startswith("https://"): raise CardError("Only https feeds.")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for n in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - https feeds from registry only
                return r.read(2_000_000).decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or n == tries - 1: raise
            sleep(5 * (n + 1) ** 2)
    raise AssertionError("unreachable")

def collect(sources_path: str | Path, fetcher=fetch) -> tuple[list[Card], list[dict]]:
    """Returns (cards, per-source status). Failures are reported, never hidden."""
    sources = json.loads(Path(sources_path).read_text(encoding="utf-8"))["sources"]
    cards: dict[str, Card] = {}; status = []
    for s in sources:
        try:
            got = parse_feed(fetcher(s["url"]), s["name"], s.get("kind", "news"))
            for card in got:
                if card.id not in cards or card.kind == "rumor" and cards[card.id].kind != "rumor":
                    cards[card.id] = card
            status.append({"name": s["name"], "url": s["url"], "ok": True, "cards": len(got)})
        except Exception as exc:  # report and continue with other sources
            status.append({"name": s["name"], "url": s["url"], "ok": False, "error": f"{type(exc).__name__}: {exc}"[:200]})
    return list(cards.values()), status
