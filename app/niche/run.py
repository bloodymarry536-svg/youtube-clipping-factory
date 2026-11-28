"""Daily GTA NEXT run: source selection -> Kokoro -> cinematic compositor -> quality gate."""
from __future__ import annotations
import argparse, hashlib, json, os, subprocess, sys
from datetime import date
from pathlib import Path
from app.rendering import render_clips
from .cinematic import CinematicRenderError, render_cinematic, generate_story_visual
from .collect import collect
from .captions import word_timings
from .commentary import commentary
from .compose import ComposeError, probe, find_background_music
from .synthwave import generate_synthwave_loop
from .lanes import NEWS, evaluate
from .voice import KokoroVoice, VoiceError
from .planner import load_ledger, plan_day, record
from .formats import build_script
from .seo import build_metadata

def _sha256(path: Path) -> str:
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def run(sources: Path, out_dir: Path, ledger_path: Path, today: date,
        count: int=NEWS["daily_count"], render: bool=True, fetcher=None, voice=None) -> dict:
    out_dir.mkdir(parents=True,exist_ok=True)
    cards,status=collect(sources,**({"fetcher":fetcher} if fetcher else {}))
    ledger=load_ledger(ledger_path)
    voice=voice or KokoroVoice()
    items,accepted,rejected=[],[],[]
    candidates=plan_day(cards,today,ledger,count+12)
    for card in candidates:
        if len(accepted)==count: break
        # A missing/echo-only RSS description is not a reason to discard a valid story:
        # commentary() supplies established GTA 6 / Vice City context instead.
        spoken=" ".join(commentary(card))
        base=out_dir/f"{today}_{len(accepted)+1}_{card.id}"
        item={"card":card.to_dict(),"lane":"news","voice":voice.name,
              "commentary":spoken,"metadata":build_metadata(card),"video":None}
        try:
            if render:
                wav=base.with_suffix(".wav")
                duration=voice.synth(spoken,wav)
                if not 25.0<=duration<=32.0:
                    raise VoiceError(f"Voiceover duration {duration:.1f}s is outside the 25-30 second target tolerance.")
                script=build_script(card,len(accepted),duration)
                script_path=base.with_suffix(".json")
                script_path.write_text(json.dumps(script,indent=2),encoding="utf-8")
                # Optional per-story AI artwork. Missing key, rate limit, timeout or
                # provider error returns immediately to the procedural animated skyline.
                ai_visual=generate_story_visual(card,base.with_suffix(".ai-vice-city.png"))
                background=render_cinematic(
                    script_path,base.with_suffix(".visuals.mp4"),
                    broll_dir=Path("assets/broll"),ai_image_path=ai_visual)
                custom_music=find_background_music(Path("assets/bgm"))
                music=custom_music or generate_synthwave_loop(base.with_suffix(".synthwave.wav"),duration)
                words=[{"word":w,"start":start,"end":end}
                       for w,start,end in word_timings(spoken,duration)]
                metadata=item["metadata"]
                rights={
                    "mode":"original_news",
                    "visuals":"original AI-generated story scene, procedural Vice City-inspired animation, or rights-cleared non-game B-roll",
                    "audio":"Kokoro voiceover plus procedurally synthesized original synthwave",
                    "permissions":{"original_commentary":True,"synthetic_voice":True,
                                   "source_cited":True,"no_game_footage_or_third_party_music":True},
                }
                rendered=render_clips(
                    background,
                    [{
                        "start_seconds":0.0,"end_seconds":duration,
                        "layout":"cinematic_news","headline":metadata["title"],
                        "title":metadata["title"],"description":metadata["description"],"tags":metadata["tags"],
                        "voiceover_path":str(wav),"music_path":str(music),"mute_source_audio":True,
                        "music_gain":0.35,"music_post_gain":0.43,"music_release_ms":500,
                        "words":words,
                    }],
                    base.with_suffix(".render"),
                    source_sha256=_sha256(background),rights_record=rights,
                )
                if len(rendered)!=1:
                    raise RuntimeError("Cinematic compositor did not return exactly one final Short.")
                final=Path(rendered[0]["path"])
                media=probe(final)
                visual_source=("rights_cleared_broll" if
                    (Path("assets/broll/RIGHTS_CONFIRMED.txt").is_file()
                     and any(p.suffix.lower() in {".mp4",".mov",".mkv",".webm"}
                             and p.is_file() and not p.is_symlink() for p in Path("assets/broll").glob("*")))
                    else "ai_generated_story_scene" if ai_visual
                    else "generated_vice_city_skyline")
                facts={"video_s":media["video_s"],"audio_s":media["audio_s"],
                       "caption_s":duration,"voiceover_s":duration,"music_used":True,
                       "music_source":"owner_supplied" if custom_music else "procedural_original",
                       "visual_source":visual_source,"cinematic_visuals":True,
                       "renderer":"app.rendering.cinematic_news","highlighted_word_captions":True}
                ok,why=evaluate(facts,NEWS["requirements"])
                item.update(video=str(final),checks=facts,check_passed=ok,check_failures=why,
                            cinematic_visuals=True,story_id=card.id)
                if not ok:
                    rejected.append(item); continue
        except (VoiceError,ComposeError,CinematicRenderError,OSError,ValueError,RuntimeError,
                subprocess.SubprocessError) as exc:
            item.update(error=f"{type(exc).__name__}: {exc}"[:400])
            rejected.append(item); continue
        accepted.append(card); items.append(item)
    manifest={"date":today.isoformat(),"lane":"news","requested":count,"produced":len(items),
              "sources":status,"items":items,"rejected":rejected}
    (out_dir/f"manifest_{today}.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    if accepted:
        ledger_path.parent.mkdir(parents=True,exist_ok=True)
        ledger_path.write_text(json.dumps(record(ledger,accepted,today),indent=2),encoding="utf-8")
    return manifest

def main(argv=None) -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources",default="config/niche_sources.json")
    parser.add_argument("--out",default="out/niche")
    parser.add_argument("--ledger",default="data/niche_ledger.json")
    parser.add_argument("--count",type=int,default=NEWS["daily_count"])
    args=parser.parse_args(argv)
    manifest=run(Path(args.sources),Path(args.out),Path(args.ledger),date.today(),args.count)
    print(json.dumps({k:manifest[k] for k in ("date","requested","produced","sources")},indent=2))
    return 0 if manifest["produced"]>=args.count else 2

if __name__=="__main__":
    sys.exit(main())
