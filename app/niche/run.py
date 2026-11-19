"""Daily run: collect -> plan -> render -> manifest. Does NOT upload; publishing is a separate, gated step."""
from __future__ import annotations
import argparse, json, sys
from datetime import date
from pathlib import Path
from ..creative_renderer import render_script
from .collect import collect
from .formats import build_script
from .planner import load_ledger, plan_day, record
from .seo import build_metadata

def run(sources: Path, out_dir: Path, ledger_path: Path, today: date, count: int = 5, render: bool = True, fetcher=None) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    cards, status = collect(sources, **({"fetcher": fetcher} if fetcher else {}))
    ledger = load_ledger(ledger_path)
    chosen = plan_day(cards, today, ledger, count)
    items = []
    for i, c in enumerate(chosen):
        script = build_script(c, i); sp = out_dir / f"{today}_{i+1}_{c.id}.json"
        sp.write_text(json.dumps(script), encoding="utf-8")
        mp4 = None
        if render: mp4 = str(render_script(sp, sp.with_suffix(".mp4")))
        items.append({"card": c.to_dict(), "script": str(sp), "video": mp4, "metadata": build_metadata(c)})
    manifest = {"date": today.isoformat(), "requested": count, "produced": len(items), "sources": status, "items": items}
    (out_dir / f"manifest_{today}.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    if items:
        ledger_path.parent.mkdir(parents=True, exist_ok=True)
        ledger_path.write_text(json.dumps(record(ledger, chosen, today), indent=2), encoding="utf-8")
    return manifest

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sources", default="config/niche_sources.json"); ap.add_argument("--out", default="out/niche")
    ap.add_argument("--ledger", default="data/niche_ledger.json"); ap.add_argument("--count", type=int, default=5)
    ap.add_argument("--no-render", action="store_true")
    a = ap.parse_args(argv)
    m = run(Path(a.sources), Path(a.out), Path(a.ledger), date.today(), a.count, not a.no_render)
    print(json.dumps({k: m[k] for k in ("date", "requested", "produced", "sources")}, indent=2))
    return 0 if m["produced"] >= a.count else 2

if __name__ == "__main__":
    sys.exit(main())
