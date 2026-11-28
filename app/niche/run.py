"""Daily run: collect -> plan -> render -> manifest. Does NOT upload; publishing is a separate, gated step."""
from __future__ import annotations
import argparse, json, sys
from datetime import date
from pathlib import Path
from ..creative_renderer import CreativeRenderError, render_script
from .collect import collect
from .captions import build_ass, word_timings
from .commentary import commentary
from .compose import ComposeError, compose, probe
from .formats import build_script
from .lanes import NEWS, evaluate
from .voice import KokoroVoice, VoiceError
from .planner import load_ledger, plan_day, record
from .seo import build_metadata

def run(sources: Path, out_dir: Path, ledger_path: Path, today: date, count: int = NEWS["daily_count"], render: bool = True, fetcher=None, voice=None) -> dict:
    """News lane. Each item: voiceover -> scenes sized to the voice -> dynamic captions -> mux -> transformative check."""
    out_dir.mkdir(parents=True, exist_ok=True)
    cards, status = collect(sources, **({"fetcher": fetcher} if fetcher else {}))
    ledger = load_ledger(ledger_path)
    voice = voice or KokoroVoice()
    items, accepted, rejected = [], [], []
    for i, c in enumerate(plan_day(cards, today, ledger, count + 3)):   # spare candidates replace failed items
        if len(accepted) == count: break
        text = " ".join(commentary(c)); base = out_dir / f"{today}_{len(accepted)+1}_{c.id}"
        item = {"card": c.to_dict(), "lane": "news", "voice": voice.name, "commentary": text, "metadata": build_metadata(c), "video": None}
        try:
            if render:
                wav = base.with_suffix(".wav"); dur = voice.synth(text, wav)
                script = build_script(c, len(accepted), dur); sp = base.with_suffix(".json"); sp.write_text(json.dumps(script), encoding="utf-8")
                bg = render_script(sp, base.with_suffix(".bg.mp4"))
                ass = build_ass(word_timings(text, dur), script["width"], script["height"], script["scenes"][0]["accent"])
                final = compose(bg, wav, ass, base.with_suffix(".mp4"), dur)
                m = probe(final)
                facts = {"video_s": m["video_s"], "audio_s": m["audio_s"], "caption_s": dur}
                ok, why = evaluate(facts, NEWS["requirements"]); item.update(video=str(final), checks=facts, check_passed=ok, check_failures=why)
                if not ok: rejected.append(item); continue
        except (VoiceError, ComposeError, CreativeRenderError) as exc:
            item.update(error=f"{type(exc).__name__}: {exc}"[:300]); rejected.append(item); continue
        accepted.append(c); items.append(item)
    manifest = {"date": today.isoformat(), "lane": "news", "requested": count, "produced": len(items), "sources": status, "items": items, "rejected": rejected}
    (out_dir / f"manifest_{today}.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    if items:
        ledger_path.parent.mkdir(parents=True, exist_ok=True)
        ledger_path.write_text(json.dumps(record(ledger, accepted, today), indent=2), encoding="utf-8")
    return manifest

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sources", default="config/niche_sources.json"); ap.add_argument("--out", default="out/niche")
    ap.add_argument("--ledger", default="data/niche_ledger.json"); ap.add_argument("--count", type=int, default=NEWS["daily_count"])
    a = ap.parse_args(argv)
    m = run(Path(a.sources), Path(a.out), Path(a.ledger), date.today(), a.count)
    print(json.dumps({k: m[k] for k in ("date", "requested", "produced", "sources")}, indent=2))
    return 0 if m["produced"] >= a.count else 2

if __name__ == "__main__":
    sys.exit(main())
