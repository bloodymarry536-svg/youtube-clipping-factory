"""Pick varied, newest GTA stories with strict batch and persisted-ledger deduplication."""
from __future__ import annotations
import hashlib, json, re
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from .cards import Card

_STOP = {"the","and","for","with","from","this","that","into","about","after","before","gta","grand","theft","auto","game","games","rockstar","news","update","report","new","reveals","confirmed","says","will","has","its","his","her","their","are","was","were","what","when","where","how","why","more","official"}

def canonical_url(url: str) -> str:
    p = urlsplit(url.strip())
    return urlunsplit((p.scheme.lower(), p.netloc.lower().removeprefix("www."), p.path.rstrip("/"), "", ""))

def _norm(t: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", t.lower()) if len(w) > 2 and w not in _STOP}

def topic_key(card: Card) -> str:
    tokens = _norm(f"{card.title} {card.summary}")
    # Stable, order-independent signature of the story's specific subject.
    return " ".join(sorted(tokens))

def similar(a: str, b: str, threshold: float = 0.55) -> bool:
    x, y = _norm(a), _norm(b)
    return bool(x and y) and len(x & y) / min(len(x), len(y)) >= threshold

def same_topic(a: Card, b: Card) -> bool:
    if canonical_url(a.source_url) == canonical_url(b.source_url):
        return True
    # Compare the full article context, not just publisher-specific headline wording.
    left, right = _norm(f"{a.title} {a.summary}"), _norm(f"{b.title} {b.summary}")
    if not left or not right:
        return similar(a.title, b.title, 0.5)
    overlap = len(left & right) / min(len(left), len(right))
    return overlap >= 0.48 or similar(a.title, b.title, 0.45)

def load_ledger(path: str | Path) -> dict:
    p = Path(path)
    ledger = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {"used": {}}
    # Merge stories that were actually uploaded, even if the build ledger was evicted
    # or a later run was started from a fresh workspace.
    uploaded_path = p.with_name("niche_uploaded_story_ids.json")
    if uploaded_path.is_file():
        uploaded = json.loads(uploaded_path.read_text(encoding="utf-8")).get("uploaded", {})
        used = ledger.setdefault("used", {})
        for entry in uploaded.values():
            if not isinstance(entry, dict):
                continue
            story_id = entry.get("story_id")
            if isinstance(story_id, str) and story_id:
                used.setdefault(story_id, {
                    "title": entry.get("title", ""),
                    "summary": entry.get("summary", ""),
                    "source_url": entry.get("source_url", ""),
                    "published": entry.get("published", ""),
                    "topic_key": entry.get("topic_key", ""),
                    "date": entry.get("uploaded_at", "")[:10],
                    "video_id": entry.get("video_id", ""),
                })
    return ledger

def plan_day(cards: list[Card], today: date, ledger: dict, count: int = 5, max_age_days: int = 14, max_per_kind: int = 3) -> list[Card]:
    used = ledger.get("used", {})
    used_titles = [v.get("title", "") for v in used.values() if isinstance(v, dict)]
    used_urls = {canonical_url(v.get("source_url", "")) for v in used.values()
                 if isinstance(v, dict) and v.get("source_url")}
    used_cards = [Card(v.get("title", ""), v.get("source_url", "https://invalid.example/"),
                       "ledger", v.get("published", today.isoformat()), "news", v.get("summary", ""))
                  for v in used.values() if isinstance(v, dict) and v.get("title")]
    oldest = (today - timedelta(days=max_age_days)).isoformat()
    pool = sorted((c for c in cards if oldest <= c.published <= today.isoformat()),
                  key=lambda c: (c.published, c.id), reverse=True)
    chosen: list[Card] = []; per_kind: dict[str, int] = {}; domains: dict[str, int] = {}
    batch_urls: set[str] = set()
    for c in pool:
        url = canonical_url(c.source_url)
        if url in used_urls or url in batch_urls: continue
        if c.id in used or per_kind.get(c.kind, 0) >= max_per_kind or domains.get(c.domain, 0) >= 2: continue
        if any(same_topic(c, o) for o in chosen): continue
        if any(similar(c.title, t, 0.5) for t in used_titles if t): continue
        if any(same_topic(c, old) for old in used_cards): continue
        chosen.append(c); batch_urls.add(url)
        per_kind[c.kind] = per_kind.get(c.kind, 0) + 1
        domains[c.domain] = domains.get(c.domain, 0) + 1
        if len(chosen) == count: break
    return chosen

def record(ledger: dict, cards: list[Card], today: date) -> dict:
    used = ledger.setdefault("used", {})
    for c in cards:
        used[c.id] = {"title": c.title, "summary": c.summary, "source_url": canonical_url(c.source_url),
                      "published": c.published, "topic_key": topic_key(c), "date": today.isoformat()}
    return ledger
