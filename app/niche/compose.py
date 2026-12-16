"""Compose narration with SoundFont music and CC0/FluidSynth cinematic transition effects."""
from __future__ import annotations

import json
import logging
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

from .synthwave import build_transition_midis, render_midi

log = logging.getLogger(__name__)


class ComposeError(RuntimeError):
    pass


def _run(cmd: list[str], cwd: str | None = None) -> str:
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if result.returncode:
        raise ComposeError(f"{cmd[0]} failed ({result.returncode}): {result.stderr[-600:]}")
    return result.stdout


def find_background_music(directory: Path) -> Path | None:
    """Use a supplied track only when the owner has placed an explicit rights marker beside it."""
    if not directory.is_dir() or not (directory / "RIGHTS_CONFIRMED.txt").is_file():
        return None
    tracks = sorted(p for p in directory.iterdir()
                    if p.is_file() and not p.is_symlink() and p.suffix.lower() in {".mp3", ".wav"})
    return tracks[0] if tracks else None


def find_cc0_sfx(directory: Path = Path("assets/sfx")) -> list[Path]:
    """Load only regular WAV/MP3 files covered by an explicit CC0 1.0 license marker."""
    directory = Path(directory)
    marker = directory / "CC0_LICENSE.txt"
    if not directory.is_dir() or not marker.is_file():
        return []
    license_text = marker.read_text(encoding="utf-8", errors="replace").lower()
    if "cc0 1.0" not in license_text and "creative commons zero" not in license_text:
        return []
    return sorted(path for path in directory.iterdir()
                  if path.is_file() and not path.is_symlink()
                  and path.suffix.lower() in {".wav", ".mp3"})


def generate_sub_pad(path: Path, duration: float, sample_rate: int = 24000) -> Path:
    """Render a mono-compatible studio MIDI bed, retaining a test-safe silent fallback."""
    from .synthwave import generate_synthwave_loop
    path = Path(path)
    stereo = path.with_name(path.stem + ".stereo.wav")
    generate_synthwave_loop(stereo, duration, sample_rate=sample_rate,
                            seed=f"vice-city:{path.stem}")
    try:
        subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                        "-i", str(stereo), "-ac", "1", "-ar", str(sample_rate),
                        "-c:a", "pcm_s16le", str(path)],
                       check=True, capture_output=True, text=True, timeout=10)
    finally:
        stereo.unlink(missing_ok=True)
    return path


def _music_graph(duration: float, outro_seconds: float = 3.0) -> str:
    """Hold music at -6.0 dB under VO, then ramp to unity over the final three seconds."""
    if not 2.5 <= float(outro_seconds) <= 3.5:
        raise ValueError("Music outro swell must be 2.5-3.5 seconds.")
    bed = 0.501187
    ramp_multiplier = (1.0 / bed - 1.0) / float(outro_seconds)
    peak_multiplier = 1.0 / bed - 1.0
    return ("[1:a]aresample=48000,asetpts=PTS-STARTPTS[voice];"
            f"[2:a]aresample=48000,volume={bed:.6f}[musicbase];"
            f"[musicbase]volume='1+min(max(t-{float(duration):.3f},0)*{ramp_multiplier:.6f},{peak_multiplier:.6f})'[musicbed];"
            "[voice][musicbed]amix=inputs=2:duration=longest:dropout_transition=2:normalize=0,"
            "alimiter=limit=0.95,loudnorm=I=-14:TP=-1.0:LRA=11[aout]")


def compose(video: Path, wav: Path, ass_text: str, out: Path, duration: float,
            music: Path | None = None) -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="compose_"))
    try:
        shutil.copy(video, tmp / "v.mp4")
        shutil.copy(wav, tmp / "a.wav")
        (tmp / "c.ass").write_text(ass_text, encoding="utf-8")
        cmd = ["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", "v.mp4", "-i", "a.wav"]
        total_duration = float(duration) + (3.0 if music else 0.0)
        if music:
            shutil.copy(music, tmp / ("music" + music.suffix.lower()))
            music_name = "music" + music.suffix.lower()
            cmd += ["-stream_loop", "-1", "-i", music_name]
            graph = _music_graph(duration, 3.0)
            cmd += ["-filter_complex", graph + ";[0:v]tpad=stop_mode=clone:stop_duration=3,ass=c.ass[vout]",
                    "-map", "[vout]", "-map", "[aout]"]
        else:
            cmd += ["-vf", "ass=c.ass", "-map", "0:v:0", "-map", "1:a:0"]
        cmd += ["-t", f"{total_duration:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "out.mp4"]
        _run(cmd, cwd=str(tmp))
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(tmp / "out.mp4"), out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out


def probe_duration_s(path: Path) -> float:
    return float(_run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                       "-of", "default=nw=1:nk=1", str(path)]).strip() or 0.0)


def probe(path: Path) -> dict:
    data = json.loads(_run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration",
                            "-show_entries", "format=duration", "-of", "json", str(path)]))
    durations = {stream["codec_type"]: float(stream.get("duration") or data["format"]["duration"])
                 for stream in data["streams"]}
    return {"video_s": durations.get("video", 0.0), "audio_s": durations.get("audio", 0.0),
            "format_s": float(data["format"]["duration"])}


def _silent_mono(path: Path, duration: float, sample_rate: int = 48000) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(sample_rate)
        remaining = int(duration * sample_rate)
        block = b"\x00\x00" * min(8192, max(1, remaining))
        while remaining:
            count = min(8192, remaining)
            audio.writeframesraw(block[:count * 2])
            remaining -= count
    return path


def _mix_timed_effects(path: Path, duration: float, effects: list[tuple[Path, float]],
                       sample_rate: int = 48000) -> Path:
    """Place short effects on cut points; the final video mixer applies the -10 dB gain."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg or not effects:
        return _silent_mono(path, duration, sample_rate)
    command = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y"]
    for source, _ in effects:
        command += ["-i", str(source)]
    filters, labels = [], []
    for index, (_, start) in enumerate(effects):
        delay = max(0, round(start * 1000))
        label = f"fx{index}"
        filters.append(
            f"[{index}:a]aresample={sample_rate},adelay={delay}|{delay},"
            f"atrim=duration={duration:.3f}[{label}]"
        )
        labels.append(f"[{label}]")
    filters.append("".join(labels) + f"amix=inputs={len(labels)}:duration=longest:normalize=0,"
                   "alimiter=limit=0.90[aout]")
    command += ["-filter_complex", ";".join(filters), "-map", "[aout]", "-t", f"{duration:.3f}",
                "-ar", str(sample_rate), "-ac", "1", "-c:a", "pcm_s16le", str(path)]
    try:
        subprocess.run(command, check=True, capture_output=True, text=True, timeout=35)
    except (OSError, subprocess.SubprocessError):
        path.unlink(missing_ok=True)
        return _silent_mono(path, duration, sample_rate)
    return path


def generate_transition_sfx(path: Path, duration: float, cut_interval: float = 2.0,
                            sample_rate: int = 48000,
                            sfx_dir: Path = Path("assets/sfx")) -> Path:
    """Use CC0 effects when supplied; otherwise layer FluidSynth timpani/sub impacts and reversed cymbal risers."""
    if duration <= 0 or not 1.8 <= cut_interval <= 2.2:
        raise ValueError("Transition duration must be positive and cut interval 1.8-2.2 seconds.")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    cuts = []
    position = cut_interval
    while position < duration:
        cuts.append(position)
        position += cut_interval
    if not cuts:
        return _silent_mono(path, duration, sample_rate)

    # The opening hook reveal is accented as well as every subsequent scene cut.
    event_cuts = [0.0, *cuts]
    licensed = find_cc0_sfx(sfx_dir)
    if licensed:
        timed_assets = [(licensed[index % len(licensed)], cut)
                        for index, cut in enumerate(event_cuts)]
        return _mix_timed_effects(path, duration, timed_assets, sample_rate)

    from .synthwave import build_transition_midis
    impact_midi, cymbal_midi = build_transition_midis()
    with tempfile.TemporaryDirectory(prefix="vice-city-sfx-") as directory:
        work = Path(directory)
        impact, cymbal, reverse = work / "impact.wav", work / "cymbal.wav", work / "reverse.wav"
        impact_ok = render_midi(impact_midi, impact, 2.0, sample_rate, normalize=False)
        cymbal_ok = render_midi(cymbal_midi, cymbal, 2.0, sample_rate, normalize=False)
        if impact_ok is None or cymbal_ok is None or not shutil.which("ffmpeg"):
            return _silent_mono(path, duration, sample_rate)
        try:
            subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                            "-i", str(cymbal), "-af", "areverse,afade=t=in:st=0:d=1.2",
                            "-ar", str(sample_rate), "-ac", "2", str(reverse)],
                           check=True, capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.SubprocessError):
            return _silent_mono(path, duration, sample_rate)
        events = []
        for cut in event_cuts:
            events.append((impact, cut))
            events.append((reverse, max(0.0, cut - 1.2)) )
        return _mix_timed_effects(path, duration, events, sample_rate)


def contextual_sfx_schedule(text: str, duration: float,
                            word_timings: list[dict] | None = None, *, genre=None) -> list[tuple[str, float]]:
    """Schedule at most three creator hits: hook, head-fake, reveal; 4.5s minimum spacing."""
    import re
    if duration <= 0:
        raise ValueError("SFX duration must be positive.")
    timed=[]
    for item in word_timings or []:
        word=str(item.get("word","")).casefold().strip(".,!?;:")
        try:
            start=float(item.get("start",0))
        except (TypeError,ValueError):
            continue
        if word and 0 <= start < duration:
            timed.append((word,start))
    if not timed:
        tokens=re.findall(r"\$|[a-z0-9']+",str(text).casefold())
        step=duration/max(1,len(tokens))
        timed=[(word,index*step) for index,word in enumerate(tokens)]
    timed.sort(key=lambda item:item[1])
    pivot_words={"until","flips","flip","reverses","reverse","turns","twist","betrays","betrayal"}
    reveal_words={"reveal","revealed","reveals","final","secret","hidden","cash","million","billion"}
    pivot=next((start for word,start in timed
                if word in pivot_words and 0.25*duration <= start <= 0.75*duration),
               duration*0.50)
    reveal=next((start for word,start in reversed(timed)
                 if word in reveal_words and start >= 0.55*duration),
                duration*0.82)
    candidates=[("bass_boom",0.0),("slap_hit",pivot),("cash_ching",reveal)]
    if genre is not None:
        # Fiction: choose optional cues for actual context, not a universal template.
        genre = str(genre).lower()
        candidates = []
        if genre == "action":
            candidates = [("whoosh", start) for word, start in timed
                          if word in {"chase", "races", "speeds", "zooms", "accelerates", "leaps", "swerves"}]
            impacts = [("slap_hit", start) for word, start in timed
                       if word in {"crash", "crashes", "collides", "smashes", "impact"}]
            candidates += impacts
        elif genre in {"horror", "mystery", "crime", "twist", "supernatural mystery"}:
            candidates = [("suspense_riser", max(0.0, pivot - 1.0))]
        # A literal cash event, not an arbitrary reveal, justifies a register.
        candidates += [("cash_ching", start) for word, start in timed
                       if word in {"cash", "coins", "payment", "paid", "pays", "fare", "banknotes"}]
        candidates.sort(key=lambda event: event[1])
    selected=[]
    for name,start in candidates:
        start=round(max(0.0,min(duration-0.05,float(start))),3)
        if all(abs(start-previous)>=4.5 for _,previous in selected):
            selected.append((name,start))
    return selected[:3]


def generate_contextual_sfx(path: Path, text: str, duration: float,
                             word_timings: list[dict] | None = None,
                             sfx_dir: Path = Path("assets/sfx"), *, preferred_assets=None,
                             skip_missing=False, schedule_override=None) -> Path:
    """Mix timestamped creator cues; licensed CC0 assets override FluidSynth GM one-shots."""
    from .synthwave import _midi_file, _note, render_midi, build_transition_midis
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    schedule = (contextual_sfx_schedule(text,duration,word_timings)
                if schedule_override is None else list(schedule_override))
    licensed=find_cc0_sfx(sfx_dir)
    def asset_for(cue):
        return next((p for p in licensed if cue in p.stem.casefold()),None)
    with tempfile.TemporaryDirectory(prefix="context-sfx-") as tmp:
        work=Path(tmp)
        stems={}
        for cue in {name for name,_ in schedule}:
            supplied=(preferred_assets or {}).get(cue) or asset_for(cue)
            if supplied:
                stems[cue]=supplied
                continue
            if skip_missing:
                continue
            # plinkfx ships MIT code and CC0 generated sounds; use its named cues
            # when installed, retaining the local FluidSynth GM fallback below.
            plinkfx=shutil.which("plinkfx")
            plink_name={"cash_ching":"ka-ching","slap_hit":"punch",
                        "suspense_riser":"secret-found","bass_boom":"explosion-big",
                        "whoosh":"whoosh"}.get(cue)
            stem=work/f"{cue}.wav"
            if plinkfx and plink_name:
                try:
                    subprocess.run([plinkfx,"render",plink_name,"-o",str(stem)],
                        check=True,capture_output=True,text=True,timeout=8)
                    if stem.is_file() and stem.stat().st_size>44:
                        stems[cue]=stem
                        continue
                except (OSError,subprocess.SubprocessError):
                    stem.unlink(missing_ok=True)
            events=[]
            if cue=="cash_ching":
                events.append((0,0,bytes((0xC0,9))))  # GM glockenspiel
                _note(events,0,88,0,180,112)
                _note(events,0,100,90,240,96)
                midi=_midi_file([events],150)
            elif cue=="slap_hit":
                _note(events,9,39,0,100,120)  # GM hand clap
                _note(events,9,36,0,90,100)
                midi=_midi_file([events],120)
            elif cue in {"suspense_riser","whoosh"}:
                _,midi=build_transition_midis()
            else:
                events.append((0,0,bytes((0xC0,38))))  # synth bass
                _note(events,0,28,0,420,120)
                _note(events,0,36,80,300,105)
                midi=_midi_file([events],120)
            stem=work/f"{cue}.wav"
            rendered=render_midi(midi,stem,1.5,48000,normalize=False)
            if rendered is None:
                _silent_mono(stem,1.5,48000)
            if cue in {"suspense_riser","whoosh"} and shutil.which("ffmpeg"):
                reverse=work/f"{cue}-reverse.wav"
                try:
                    subprocess.run(["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-y",
                        "-i",str(stem),"-af","areverse,afade=t=in:st=0:d=1.2",
                        "-ar","48000","-ac","1",str(reverse)],
                        check=True,capture_output=True,text=True,timeout=8)
                    stem=reverse
                except (OSError,subprocess.SubprocessError):
                    pass
            stems[cue]=stem
        effects=[(stems[name],start) for name,start in schedule if name in stems]
        return _mix_timed_effects(path,duration,effects,48000)


def generate_showdown_music(path: Path, duration: float, sample_rate: int = 24000) -> Path:
    """Create the four-era GTA Showdown bed; FluidSynth's silent fallback stays render-safe."""
    from .synthwave import generate_showdown_loop
    return generate_showdown_loop(Path(path),duration,sample_rate=sample_rate,seed="gta-showdown-era-switch")
