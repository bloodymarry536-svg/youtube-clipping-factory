"""Daily GTA NEXT run: source selection -> Kokoro -> cinematic compositor -> quality gate."""
from __future__ import annotations
import argparse, hashlib, json, subprocess, sys
from datetime import date
from pathlib import Path
from app.rendering import render_clips
from .cinematic import CinematicRenderError, render_cinematic, generate_story_visuals, fetch_article_visual
from .youtube_learning import refresh_learning, choose_hook
from .collect import collect
from .captions import word_timings
from .commentary import commentary, debate_question
from .gemini_writer import gemini_script, LIKE_CTA, SHARE_CTA
from .tts_pronunciation import tts_text
from .overlays import apply_short_overlays
from .compose import ComposeError, probe, find_background_music
from .synthwave import generate_synthwave_loop
from .lanes import NEWS, evaluate
from .voice import KokoroVoice, VoiceError
from .planner import load_ledger, plan_day, record, canonical_url
from .formats import build_script
from .seo import build_metadata, classify_playlist_lane
from .season import load_season_state, episode_context, advance_season_state, DEFAULT_SEASON_LEDGER

def _sha256(path: Path) -> str:
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def _compact_required_context(sentence: str) -> str:
    """Shorten setting-context sentences without dropping their required phrases."""
    lower=sentence.casefold()
    if "leonida" in lower and "florida" in lower:
        return "Leonida is fictional Florida; Vice City is central."
    if "social media" in lower and "lucia" in lower and "jason" in lower:
        return "Lucia and Jason's story satirizes social media."
    return sentence

def _fit_voiceover(card, voice, wav: Path, hook: str | None = None, episode: dict | None = None) -> tuple[str,float]:
    """Fit narration to 25-29s; Gemini is optional and captions retain canonical spelling."""
    parts=(gemini_script(card,hook or "DON'T SCROLL PAST THIS.",season_context=episode)
           or commentary(card,hook=hook,episode=episode))
    duration=0.0
    protected={"DON'T SCROLL PAST THIS.",hook or "DON'T SCROLL PAST THIS.",
               debate_question(card),LIKE_CTA,SHARE_CTA,
               "Hit like and subscribe so you don't miss the next Vice City drop.",
               "Send this to your GTA squad—and drop your take in the comments!",
               "Now, don't scroll past this."}
    if episode and episode.get("narration_line"):
        protected.add(episode["narration_line"])
    required_context=("Leonida","social media")
    for attempt in range(24):
        spoken=" ".join(parts)
        duration=voice.synth(tts_text(spoken),wav)
        if 25.0<=duration<=29.0: return spoken,duration
        if duration>29.0:
            # First compact the context sentences themselves. Their key phrases
            # remain intact; only redundant wording around those phrases is removed.
            compacted=False
            for i in range(2,len(parts)):
                shorter=_compact_required_context(parts[i])
                if shorter != parts[i]:
                    parts[i]=shorter
                    compacted=True
                    break
            if compacted: continue
            # Context phrases are now concise anchors, not whole frozen sentences.
            # Trim other explanatory filler in measured chunks while retaining them.
            eligible=[i for i in range(2,len(parts)) if parts[i] not in protected
                      and not parts[i].startswith("Hit like and subscribe")
                      and not any(term.casefold() in parts[i].casefold()
                                  for term in required_context)]
            middle=max(eligible,key=lambda i:len(parts[i].split()),default=None)
            if middle is None: break
            words=parts[middle].split()
            if len(words)<=8:
                parts.pop(middle)
            else:
                parts[middle]=" ".join(words[:max(5,len(words)-8)]).rstrip(" ,;:.")+"…"
        else:
            context=("Leonida is a fictional state inspired by Florida, and Vice City is its central city."
                     if attempt%2==0 else
                     "This is established setting context, not confirmation of a new leak.")
            if context not in parts: parts.insert(-3,context)
            else: parts.insert(-3,"Judge the report by its published facts, not online speculation.")
    raise VoiceError(f"Could not fit measured narration into 25-29 seconds after adjustment; last duration was {duration:.1f}s.")
def run(sources: Path, out_dir: Path, ledger_path: Path, today: date,
        count: int=NEWS["daily_count"], render: bool=True, fetcher=None, voice=None,
        season_ledger_path: Path=DEFAULT_SEASON_LEDGER) -> dict:
    out_dir.mkdir(parents=True,exist_ok=True)
    cards,status=collect(sources,**({"fetcher":fetcher} if fetcher else {}))
    ledger=load_ledger(ledger_path)
    season_state=load_season_state(season_ledger_path)
    try:
        radar_status=refresh_learning(ledger)
    except Exception as exc:
        radar_status={'enabled':False,'reason':f'{type(exc).__name__}: {exc}'[:180]}
    hook_text,hook_key=choose_hook(ledger,today.isoformat())
    voice=voice or KokoroVoice()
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
        item={"card":card.to_dict(),"lane":"news","voice":voice.name,
              "metadata":build_metadata(card,episode),"playlist_lane":classify_playlist_lane(card),
              "video":None,"selection_pass":selection_pass,
              "season":episode}
        try:
            if render:
                wav=base.with_suffix(".wav")
                spoken,duration=_fit_voiceover(card,voice,wav,hook=hook_text,episode=episode)
                item["commentary"]=spoken
                script=build_script(card,len(accepted),duration,episode=episode)
                script_path=base.with_suffix(".json")
                script_path.write_text(json.dumps(script,indent=2),encoding="utf-8")
                article_visual=fetch_article_visual(card,base.with_suffix(".article-preview.jpg"))
                ai_visuals=generate_story_visuals(card,base.parent / (base.name + ".flux-frames"))
                background=render_cinematic(script_path,base.with_suffix(".visuals.mp4"),
                    broll_dir=Path("assets/broll"),ai_image_path=ai_visuals,
                    article_image_path=article_visual)
                custom_music=find_background_music(Path("assets/bgm"))
                music=custom_music or generate_synthwave_loop(base.with_suffix(".phonk.wav"),duration,seed=card.id)
                words=[{"word":w,"start":start,"end":end} for w,start,end in word_timings(spoken,duration)]
                metadata=item["metadata"]
                rights={"mode":"original_news",
                    "visuals":"article social preview for source-led news commentary, original AI-generated scene, procedural Vice City-inspired animation, or rights-cleared non-game B-roll",
                    "audio":"Kokoro voiceover plus procedurally synthesized original synthwave",
                    "permissions":{"original_commentary":True,"synthetic_voice":True,"source_cited":True,
                                   "no_game_footage_or_third_party_music":True}}
                rendered=render_clips(background,[{
                    "start_seconds":0.0,"end_seconds":duration,"layout":"cinematic_news",
                    "headline":metadata["title"],"title":metadata["title"],
                    "description":metadata["description"],"tags":metadata["tags"],
                    "voiceover_path":str(wav),"music_path":str(music),"mute_source_audio":True,
                    "music_gain":0.35,"music_post_gain":0.43,"music_release_ms":500,
                    "music_cta_swell_start":max(0.0,duration-3.0),"music_cta_swell":1.20,"words":words,
                }],base.with_suffix(".render"),source_sha256=_sha256(background),rights_record=rights)
                if len(rendered)!=1: raise RuntimeError("Cinematic compositor did not return exactly one final Short.")
                final=Path(rendered[0]["path"])
                apply_short_overlays(final,duration=duration,hook=hook_text,
                    subscribe="HIT LIKE + SUBSCRIBE • NEXT VICE CITY DROP",debate=debate_question(card), share="SEND THIS TO YOUR GTA SQUAD • DROP YOUR TAKE!")
                media=probe(final)
                visual_source=("hf_flux_story_frames" if ai_visuals else
                    "rights_cleared_broll" if
                    (Path("assets/broll/RIGHTS_CONFIRMED.txt").is_file()
                     and any(p.suffix.lower() in {".mp4",".mov",".mkv",".webm"} and p.is_file()
                             and not p.is_symlink() for p in Path("assets/broll").glob("*")))
                    else "article_social_preview" if article_visual else "generated_vice_city_skyline")
                facts={"video_s":media["video_s"],"audio_s":media["audio_s"],"caption_s":duration,
                    "voiceover_s":duration,"music_used":True,
                    "music_source":"owner_supplied" if custom_music else "procedural_original",
                    "visual_source":visual_source,"cinematic_visuals":True,
                    "renderer":"app.rendering.cinematic_news","highlighted_word_captions":True,
                    "hook_overlay_s":"0-2","subscribe_overlay_s":"14.5-15.8","subscribe_overlay_text":"Hit like and subscribe",
                    "debate_overlay_s":f"{max(0,duration-3):.1f}-{max(0,duration-1.5):.1f}", "share_overlay_s":f"{max(0,duration-1.5):.1f}-{duration:.1f}"}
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
    manifest={"date":today.isoformat(),"lane":"news","requested":count,"produced":len(items),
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
