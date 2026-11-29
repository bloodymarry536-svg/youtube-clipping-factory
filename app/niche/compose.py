"""Mux voiceover + captions + optional rights-cleared or generated Phonk bed."""
from __future__ import annotations
import json, shutil, subprocess, tempfile, math, struct, wave
from pathlib import Path

class ComposeError(RuntimeError):
    pass

def _run(cmd: list[str], cwd: str | None = None) -> str:
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if r.returncode: raise ComposeError(f"{cmd[0]} failed ({r.returncode}): {r.stderr[-600:]}")
    return r.stdout

def find_background_music(directory: Path) -> Path | None:
    """Use a supplied track only when the owner has placed an explicit rights marker beside it."""
    if not directory.is_dir() or not (directory / "RIGHTS_CONFIRMED.txt").is_file():
        return None
    tracks = sorted(p for p in directory.iterdir() if p.is_file() and p.suffix.lower() in {".mp3", ".wav"})
    return tracks[0] if tracks else None

def generate_sub_pad(path: Path, duration: float, sample_rate: int = 24000) -> Path:
    """Create a very quiet, warm low-frequency pad; no bright synth/cowbell partials."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    frames = int(max(0.1, duration) * sample_rate)
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(sample_rate)
        block = bytearray()
        for i in range(frames):
            t = i / sample_rate
            fade = min(1.0, t / 0.8, max(0.0, (duration - t) / 1.2))
            sample = (0.55 * math.sin(2 * math.pi * 55.0 * t)
                      + 0.18 * math.sin(2 * math.pi * 82.4 * t))
            block.extend(struct.pack("<h", int(max(-1.0, min(1.0, sample * fade)) * 32767)))
            if len(block) >= 48000:
                audio.writeframes(block)
                block.clear()
        if block:
            audio.writeframes(block)
    return path


def _music_graph(duration: float) -> str:
    """Narration sidechain plus a restrained closing CTA lift; opening drop is in the generated beat."""
    swell_at = max(0.0, float(duration) - 3.0)
    return ("[1:a]asplit=2[voice_sc][voice_out];"
            "[2:a]volume=0.65,aresample=48000[music_in];"
            "[music_in][voice_sc]sidechaincompress=threshold=0.025:ratio=10:attack=18:release=650:makeup=1[ducked];"
            f"[ducked]volume='if(gte(t,{swell_at:.3f}),0.276,0.23)'[music_low];"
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
    j = json.loads(_run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration",
                         "-show_entries", "format=duration", "-of", "json", str(path)]))
    d = {s["codec_type"]: float(s.get("duration") or j["format"]["duration"]) for s in j["streams"]}
    return {"video_s": d.get("video", 0.0), "audio_s": d.get("audio", 0.0),
            "format_s": float(j["format"]["duration"])}


def generate_transition_sfx(path: Path, duration: float, cut_interval: float = 2.0,
                            sample_rate: int = 48000) -> Path:
    """Create subtle deterministic transition whooshes locally; no downloaded sound assets."""
    import random
    if duration <= 0 or not 1.8 <= cut_interval <= 2.2:
        raise ValueError("Transition duration must be positive and cut interval 1.8-2.2 seconds.")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    total = int(duration * sample_rate)
    events = [int(t * sample_rate) for t in _frange(cut_interval, duration, cut_interval)]
    rng = random.Random(2026)
    noise = [rng.uniform(-1.0, 1.0) for _ in range(int(0.18 * sample_rate))]
    samples = [0.0] * total
    for start in events:
        for offset, value in enumerate(noise):
            index = start + offset
            if index >= total:
                break
            progress = offset / max(1, len(noise) - 1)
            envelope = (1.0 - progress) ** 2
            tone = math.sin(2 * math.pi * (900 - 650 * progress) * offset / sample_rate)
            samples[index] += (0.035 * value + 0.018 * tone) * envelope
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(sample_rate)
        block = bytearray()
        for sample in samples:
            block.extend(struct.pack("<h", int(max(-1.0, min(1.0, sample)) * 32767)))
            if len(block) >= 96000:
                audio.writeframes(block)
                block.clear()
        if block:
            audio.writeframes(block)
    return path


def _frange(start: float, stop: float, step: float):
    value = start
    while value < stop:
        yield value
        value += step
