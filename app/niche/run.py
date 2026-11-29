"""Daily GTA NEXT run: source selection -> Kokoro -> cinematic compositor -> quality gate."""
from __future__ import annotations
import argparse, hashlib, json, re, subprocess, sys
from datetime import date
from pathlib import Path
from app.config import settings
from app.rendering import render_clips, transcribe_word_timestamps
from .cinematic import CinematicRenderError, render_cinematic, generate_pollinations_visuals, fetch_article_visual, fetch_article_text
from .youtube_learning import refresh_learning, choose_hook
from .collect import collect
from .captions import word_timings, clip_word_timings
from .commentary import commentary, debate_question
from .gemini_writer import gemini_script
from .tts_pronunciation import tts_text
from .production_quality import strip_spoken_ctas, strip_publisher_names
from .compose import ComposeError, probe, find_background_music, generate_sub_pad, generate_transition_sfx
from .lanes import NEWS, evaluate
from .voice import StudioVoice, VoiceError
from .planner import load_ledger, plan_day, record, canonical_url
from .formats import build_script
from .seo import build_metadata, classify_playlist_lane
from .season import load_season_state, episode_context, advance_season_state, DEFAULT_SEASON_LEDGER
from .video_backend import build_fast_cut_reel
from .project_router import route_stages, DEFAULT_PROFILE
from .story_archetypes import choose_archetype, build_scene_prompts

def _sha256(path: Path) -> str:
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def _fit_voiceover(card, voice, wav: Path, hook: str | None = None, episode: dict | None = None,
                   source_text: str | None = None, archetype: str | None = None) -> tuple[str,float]:
    """Synthesize a source-backed 62-75 word story for a 24-27 second finished Short."""
    from .gemini_writer import deterministic_story_script
    parts=gemini_script(card,hook=hook,source_text=source_text,archetype=archetype)
    if not parts:
        parts=deterministic_story_script(card,source_text=source_text) or []
    # Keep sentence boundaries even when a provider/mock returns punctuation-trimmed beat strings.
    raw_script=" ".join(part.strip() if part.strip().endswith((".", "!", "?")) else part.strip()+"." for part in parts)
    spoken=strip_publisher_names(strip_spoken_ctas(raw_script), getattr(card,"source_name",None))
    count=len(spoken.split())
    if not 62<=count<=75:
        raise VoiceError(f"Source-backed narration must contain 62-75 words; got {count}.")
    duration=0.0
    for attempt in range(4):
        duration=voice.synth(tts_text(spoken),wav)
        if 21.5<=duration<=23.5:
            return spoken,duration
        if not hasattr(voice,"speed"):
            break
        # Kokoro speed is adjusted from the measured duration, not guessed from word count.
        voice.speed=max(0.80,min(1.30,float(voice.speed)*duration/22.5))
    raise VoiceError(f"Measured narration must be 21.5-23.5 seconds after TTS speed calibration; got {duration:.1f}s.")

def run(sources: Path, out_dir: Path, ledger_path: Path, today: date,
        count: int=NEWS["daily_count"], render: bool=True, fetcher=None, voice=None,
        season_ledger_path: Path=DEFAULT_SEASON_LEDGER) -> dict:
    profile, route_scorecard = route_stages()
    if profile.name != DEFAULT_PROFILE:
        raise RuntimeError(f"PROJECT_PROFILE={profile.name} is declarative-only until its dedicated production adapter is enabled; refusing to run the GTA story pipeline under a different profile.")
    out_dir.mkdir(parents=True,exist_ok=True)
    cards,status=collect(sources,**({"fetcher":fetcher} if fetcher else {}))
    ledger=load_ledger(ledger_path)
    season_state=load_season_state(season_ledger_path)
    try:
        radar_status=refresh_learning(ledger)
    except Exception as exc:
        radar_status={'enabled':False,'reason':f'{type(exc).__name__}: {exc}'[:180]}
    hook_text,hook_key=choose_hook(ledger,today.isoformat())
    voice=voice or StudioVoice()
    items,accepted,rejected=[],[],[]
    # Strict pass keeps conservative cross-run topic deduplication.
    strict=plan_day(cards,today,ledger,max(count,len(cards)),
                    max_per_kind=max(count,len(cards)),max_per_domain=2)
    # Reserve pass relaxes topic history/similarity and source concentration only.
    # Canonical URL duplicates are still rejected by plan_day, including tracking variants.
    strict_urls={canonical_url(c.source_url) for c in strict}
    relaxed=[c for c in plan_day(cards,today,ledger,max(count,len(cards)),relaxed=True,
                    max_per_kind=max(count,len(cards)),max_per_domain=max(2,len(cards)))
             if canonical_url(c.source_url) not in strict_urls]
    candidates=[(c,"strict") for c in strict]+[(c,"relaxed") for c in relaxed]
    fallback_used=False
    for card,selection_pass in candidates:
        if len(accepted)==count: break
        if selection_pass=="relaxed": fallback_used=True
        base=out_dir/f"{today}_{len(accepted)+1}_{card.id}"
        episode=episode_context(season_state,card)
        archetype=choose_archetype(card, rotation=len(items))
        item={"card":card.to_dict(),"lane":"news","story_tag":card.story_tag,"archetype":archetype,"voice":voice.name,
              "metadata":build_metadata(card,episode),"playlist_lane":classify_playlist_lane(card),
              "video":None,"selection_pass":selection_pass,
              "season":episode}
        try:
            if render:
                wav=base.with_suffix(".wav")
                article_text=fetch_article_text(card)
                spoken,duration=_fit_voiceover(card,voice,wav,hook=hook_text,episode=episode,source_text=article_text,archetype=archetype)
                item["voice"]=voice.name
                item["commentary"]=spoken
                story_beats=[part.strip() for part in spoken.strip().split(". ") if part.strip()]
                if len(story_beats)==4:
                    item["scene_prompts"]=list(build_scene_prompts(card,story_beats))
                else:
                    raise VoiceError("Archetype storyteller must return exactly four distinct scene beats.")
                script=build_script(card,len(accepted),duration,episode=episode)
                script_path=base.with_suffix(".json")
                script_path.write_text(json.dumps(script,indent=2),encoding="utf-8")
                article_visual=fetch_article_visual(card,base.with_suffix(".article-preview.jpg"))
                broll_dir=Path("assets/broll")
                # Always request four fresh story stills; rights-cleared Veo/B-roll is
                # interleaved later by the 2-second 1080p60 motion-cut compositor.
                ai_visuals=generate_pollinations_visuals(card,base.parent / (base.name + ".flux-frames"),scene_prompts=item.get("scene_prompts"))
                background=render_cinematic(script_path,base.with_suffix(".visuals.mp4"),
                    broll_dir=broll_dir,ai_image_path=ai_visuals,
                    article_image_path=article_visual)
                background=build_fast_cut_reel(background,base.with_suffix(".fast-cuts.mp4"),
                    duration + 3.5,broll_dir=Path("assets/broll"),wan_dir=Path("assets/wan21"),
                    cut_seconds=2.0)
                custom_music=find_background_music(Path("assets/music"))
                music=custom_music or generate_sub_pad(base.with_suffix(".warm-pad.wav"),duration + 3.5)
                transition_sfx=generate_transition_sfx(base.with_suffix(".transitions.wav"),duration)
                timed_words=transcribe_word_timestamps(wav, settings.whisper_model_path) or [{"word":w,"start":start,"end":end} for w,start,end in word_timings(spoken,duration)]
                words=clip_word_timings(timed_words,duration)
                metadata=item["metadata"]
                rights={"mode":"original_news",
                    "visuals":"article social preview for source-led news commentary, original AI-generated scene, procedural Vice City-inspired animation, or rights-cleared non-game B-roll",
                    "audio":"Kokoro voiceover plus owner-cleared music or FluidSynth General MIDI bed; CC0/FluidSynth cinematic transition effects",
                    "permissions":{"original_commentary":True,"synthetic_voice":True,"source_cited":True,
                                   "no_game_footage_or_third_party_music":True}}
                rendered=render_clips(background,[{
                    "start_seconds":0.0,"end_seconds":duration + 3.5,"narration_end_seconds":duration,"cta_outro_seconds":3.5,"cta_asset_path":"assets/cta_greenscreen.mp4","layout":"cinematic_news",
                    "headline":metadata["title"],"title":metadata["title"],
                    "description":metadata["description"],"tags":metadata["tags"],
                    "voiceover_path":str(wav),"music_path":str(music),
                    "transition_sfx_path":str(transition_sfx),"mute_source_audio":True,
                    "music_gain":0.1995,"music_post_gain":1.0,"music_release_ms":500,
                    "music_cta_swell_start":duration,"music_cta_swell":1.20,"words":words,
                }],base.with_suffix(".render"),source_sha256=_sha256(background),rights_record=rights)
                if len(rendered)!=1: raise RuntimeError("Cinematic compositor did not return exactly one final Short.")
                final=Path(rendered[0]["path"])

                media=probe(final)
                visual_source=("pollinations_flux_story_frames" if ai_visuals else
                    "rights_cleared_broll" if
                    (Path("assets/broll/RIGHTS_CONFIRMED.txt").is_file()
                     and any(p.suffix.lower() in {".mp4",".mov",".mkv",".webm"} and p.is_file()
                             and not p.is_symlink() for p in Path("assets/broll").glob("*")))
                    else "article_social_preview" if article_visual else "generated_vice_city_skyline")
                facts={"video_s":media["video_s"],"audio_s":media["audio_s"],"caption_s":duration,
                    "voiceover_s":duration,"music_used":True,
                    "music_source":"owner_supplied" if custom_music else "fluidsynth_general_midi",
                    "visual_source":visual_source,"cinematic_visuals":True,
                    "renderer":"app.rendering.cinematic_news","highlighted_word_captions":True,
                    
                    }
                ok,why=evaluate(facts,NEWS["requirements"])
                item.update(video=str(final),checks=facts,check_passed=ok,check_failures=why,
                            cinematic_visuals=True,story_id=card.id)
                if not ok:
                    rejected.append(item); continue
            else:
                item["commentary"]=" ".join(commentary(card))
            accepted.append(card); items.append(item)
            season_state=advance_season_state(season_state,episode)
        except (VoiceError,ComposeError,CinematicRenderError,OSError,ValueError,RuntimeError,
                subprocess.SubprocessError) as exc:
            item.update(error=f"{type(exc).__name__}: {exc}"[:400])
            rejected.append(item); continue
    manifest={"date":today.isoformat(),"lane":"news","project_profile":profile.name,"project_route":route_scorecard.as_dict(),"requested":count,"produced":len(items),
              "selection":{"strict_candidates":len(strict),"relaxed_candidates":len(relaxed),
                           "fallback_used":fallback_used,"canonical_url_dedup":"always_on"},
              "sources":status,"radar":radar_status,"hook_template":hook_key,"items":items,"rejected":rejected}
    (out_dir/f"manifest_{today}.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    if accepted:
        ledger=record(ledger,accepted,today)
    ledger_path.parent.mkdir(parents=True,exist_ok=True)
    ledger_path.write_text(json.dumps(ledger,indent=2),encoding="utf-8")
    return manifest

def main(argv=None) -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources",default="config/niche_sources.json")
    parser.add_argument("--out",default="out/niche")
    parser.add_argument("--ledger",default="data/niche_ledger.json")
    parser.add_argument("--count",type=int,default=NEWS["daily_count"])
    parser.add_argument("--season-ledger",default=str(DEFAULT_SEASON_LEDGER))
    args=parser.parse_args(argv)
    manifest=run(Path(args.sources),Path(args.out),Path(args.ledger),date.today(),args.count,
                 season_ledger_path=Path(args.season_ledger))
    print(json.dumps({k:manifest[k] for k in ("date","requested","produced","selection","sources")},indent=2))
    return 0 if manifest["produced"]>=args.count else 2

if __name__=="__main__":
    sys.exit(main())
