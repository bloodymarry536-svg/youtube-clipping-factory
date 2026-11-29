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


def _music_graph(duration: float) -> str:
    """Keep the mastered -14 LUFS bed restrained under narration with smooth sidechain ducking."""
    swell_at = max(0.0, float(duration) - 3.0)
    return ("[1:a]asplit=2[voice_sc][voice_out];"
            "[2:a]volume=0.1995,aresample=48000[music_in];"
            "[music_in][voice_sc]sidechaincompress=threshold=0.025:ratio=10:attack=18:release=650:makeup=1[ducked];"
            f"[ducked]volume='if(gte(t,{swell_at:.3f}),0.2394,0.1995)'[music_low];"
            "[voice_out][music_low]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[aout]")


def compose(video: Path, wav: Path, ass_text: str, out: Path, duration: float,
            music: Path | None = None) -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="compose_"))
    try:
        shutil.copy(video, tmp / "v.mp4")
        shutil.copy(wav, tmp / "a.wav")
        (tmp / "c.ass").write_text(ass_text, encoding="utf-8")
        cmd = ["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", "v.mp4", "-i", "a.wav"]
        if music:
            shutil.copy(music, tmp / ("music" + music.suffix.lower()))
            music_name = "music" + music.suffix.lower()
            cmd += ["-stream_loop", "-1", "-i", music_name]
            graph = _music_graph(duration)
            cmd += ["-filter_complex", graph + ";[0:v]ass=c.ass[vout]",
                    "-map", "[vout]", "-map", "[aout]"]
        else:
            cmd += ["-vf", "ass=c.ass", "-map", "0:v:0", "-map", "1:a:0"]
        cmd += ["-t", f"{duration:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "out.mp4"]
        _run(cmd, cwd=str(tmp))
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(tmp / "out.mp4"), out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out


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
