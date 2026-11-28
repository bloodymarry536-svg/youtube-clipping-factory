"""Daily GTA NEXT run: dedupe -> Vice City script -> shared cinematic renderer -> publisher-ready manifest."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import subprocess
from datetime import date
from pathlib import Path

from ..rendering import render_clips
from .cinematic import CinematicRenderError, render_cinematic
from .collect import collect
from .captions import word_timings
from .commentary import commentary
from .compose import ComposeError, find_background_music, probe
from .lanes import NEWS, evaluate
from .music import synthesize_synthwave
from .voice import KokoroVoice, VoiceError
from .planner import load_ledger, plan_day, record, topic_key
from .formats import build_script
from .seo import build_metadata


def run(sources: Path, out_dir: Path, ledger_path: Path, today: date,
        count: int = NEWS["daily_count"], render: bool = True, fetcher=None, voice=None) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    cards, status = collect(sources, **({"fetcher": fetcher} if fetcher else {}))
    ledger = load_ledger(ledger_path)
    voice = voice or KokoroVoice()
    items, accepted, rejected = [], [], []
    # Ask for spares because a candidate may fail TTS/render/quality validation.
    candidates = plan_day(cards, today, ledger, count + 8)
    for card in candidates:
        if len(accepted) == count:
            break
        spoken = " ".join(commentary(card))
        base = out_dir / f"{today}_{len(accepted) + 1}_{card.id}"
        metadata = build_metadata(card)
        item = {
            "card": {**card.to_dict(), "topic_key": topic_key(card)}, "lane": "news", "voice": voice.name,
            "commentary": spoken, "metadata": metadata, "video": None,
        }
        try:
            if render:
                voiceover = base.with_suffix(".wav")
                duration = voice.synth(spoken, voiceover)
                if not 25.0 <= duration <= 32.0:
                    raise VoiceError(
                        f"Voiceover duration {duration:.1f}s is outside the 25-30 second target tolerance."
                    )

                script = build_script(card, len(accepted), duration)
                script_path = base.with_suffix(".json")
                script_path.write_text(json.dumps(script, indent=2), encoding="utf-8")

                # Scene generator supplies cleared B-roll or a moving neon fallback.
                background = render_cinematic(
                    script_path, base.with_suffix(".bg.mp4"), broll_dir=Path("assets/broll")
                )

                # Prefer an owner-cleared local track; otherwise synthesize an original loop.
                music = find_background_music(Path("assets/bgm"))
                music_source = "assets/bgm"
                if music is None:
                    music = synthesize_synthwave(base.with_suffix(".synthwave.wav"), duration)
                    music_source = "generated_original"

                # Reuse the existing app/rendering.py compositor: cinematic grade + motion,
                # animated word-highlight captions, Kokoro voiceover, and ducked synthwave.
                words = [
                    {"word": word, "start": start, "end": end}
                    for word, start, end in word_timings(spoken, duration)
                ]
                render_dir = out_dir / f"{base.name}_cinematic"
                source_hash = hashlib.sha256(
                    f"{card.id}|{card.source_url}".encode("utf-8")
                ).hexdigest()
                rendered = render_clips(
                    background,
                    [{
                        "start_seconds": 0.0,
                        "end_seconds": duration,
                        "layout": "cinematic_news",
                        "headline": card.title[:100],
                        "voiceover_path": str(voiceover.resolve()),
                        "music_path": str(music.resolve()),
                        "words": words,
                        "title": metadata["title"],
                        "description": metadata["description"],
                        "tags": metadata["tags"],
                        "story_id": card.id,
                    }],
                    render_dir,
                    source_sha256=source_hash,
                    rights_record={
                        "mode": "original_news",
                        "evidence_reference": card.source_url,
                        "permissions": {
                            "original_commentary": True,
                            "synthetic_voice": True,
                            "source_cited": True,
                            "no_game_footage_or_third_party_music": True,
                        },
                    },
                )
                if len(rendered) != 1:
                    raise RuntimeError("Shared cinematic renderer did not return exactly one finished clip.")
                final = Path(rendered[0]["path"])
                media = probe(final)
                facts = {
                    "video_s": media["video_s"],
                    "audio_s": media["audio_s"],
                    "caption_s": duration,
                    "music_used": rendered[0].get("music_used") is True,
                    "music_source": music_source,
                    "cinematic_visuals": rendered[0].get("layout") == "cinematic_news",
                    "captions_rendered": rendered[0].get("captions_rendered") is True,
                    "caption_word_count": rendered[0].get("caption_word_count", 0),
                }
                ok, why = evaluate(facts, NEWS["requirements"])
                if not facts["cinematic_visuals"]:
                    why.append("shared cinematic_news renderer was not used")
                if not facts["captions_rendered"] or facts["caption_word_count"] < 5:
                    why.append("highlighted word captions were not rendered")
                if not facts["music_used"]:
                    why.append("background music was not mixed")
                ok = ok and not why
                item.update(
                    video=str(final), checks=facts, check_passed=ok,
                    check_failures=why, renderer="app.rendering.render_clips",
                    render_manifest=str(render_dir / "render_manifest.json"),
                )
                if not ok:
                    rejected.append(item)
                    continue
        except (VoiceError, ComposeError, CinematicRenderError, OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
            detail = getattr(exc, "stderr", None) or str(exc)
            item.update(error=f"{type(exc).__name__}: {detail}"[:1000])
            rejected.append(item)
            continue
        accepted.append(card)
        items.append(item)

    manifest = {
        "date": today.isoformat(), "lane": "news", "requested": count,
        "produced": len(items), "sources": status, "items": items, "rejected": rejected,
    }
    (out_dir / f"manifest_{today}.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    if items:
        ledger_path.parent.mkdir(parents=True, exist_ok=True)
        ledger_path.write_text(json.dumps(record(ledger, accepted, today), indent=2), encoding="utf-8")
    return manifest


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", default="config/niche_sources.json")
    parser.add_argument("--out", default="out/niche")
    parser.add_argument("--ledger", default="data/niche_ledger.json")
    parser.add_argument("--count", type=int, default=NEWS["daily_count"])
    args = parser.parse_args(argv)
    result = run(
        Path(args.sources), Path(args.out), Path(args.ledger), date.today(), args.count
    )
    print(json.dumps({
        key: result[key] for key in ("date", "requested", "produced", "sources")
    }, indent=2))
    return 0 if result["produced"] >= args.count else 2


if __name__ == "__main__":
    sys.exit(main())
