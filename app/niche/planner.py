"""Pick the day's Shorts: deterministic, deduped, varied, newest first."""
from __future__ import annotations
import json, re
from datetime import date, timedelta
from pathlib import Path
from .cards import Card

def _norm(t: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", t.lower()) if len(w) > 2}

def similar(a: str, b: str, threshold: float = 0.6) -> bool:
    x, y = _norm(a), _norm(b)
    return bool(x and y) and len(x & y) / min(len(x), len(y)) >= threshold

def load_ledger(path: str | Path) -> dict:
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {"used": {}}

def plan_day(cards: list[Card], today: date, ledger: dict, count: int = 5, max_age_days: int = 14, max_per_kind: int = 3) -> list[Card]:
    used = ledger.get("used", {})
    used_titles = [v.get("title", "") for v in used.values()]
    oldest = (today - timedelta(days=max_age_days)).isoformat()
    pool = sorted((c for c in cards if c.id not in used and oldest <= c.published <= today.isoformat()),
                  key=lambda c: (c.published, c.id), reverse=True)
    chosen: list[Card] = []; per_kind: dict[str, int] = {}; domains: dict[str, int] = {}
    for c in pool:
        if len(chosen) == count: break
        if per_kind.get(c.kind, 0) >= max_per_kind or domains.get(c.source_name, 0) >= 2: continue
        if any(similar(c.title, o.title) for o in chosen) or any(similar(c.title, t) for t in used_titles if t): continue
        chosen.append(c); per_kind[c.kind] = per_kind.get(c.kind, 0) + 1; domains[c.domain] = domains.get(c.source_name, 0) + 1
    return chosen

def record(ledger: dict, cards: list[Card], today: date) -> dict:
    for c in cards: ledger.setdefault("used", {})[c.id] = {"title": c.title, "date": today.isoformat()}
    return ledger
