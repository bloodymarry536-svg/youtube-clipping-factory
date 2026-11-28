"""Mux voiceover + captions + optional rights-cleared synthwave, with voice-sidechain ducking."""
from __future__ import annotations
import json, shutil, subprocess, tempfile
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

def compose(video: Path, wav: Path, ass_text: str, out: Path, duration: float, music: Path | None = None) -> Path:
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
            graph = ("[1:a]asplit=2[voice_sc][voice_out];"
                     "[2:a]volume=0.65,aresample=48000[music_in];"
                     "[music_in][voice_sc]sidechaincompress=threshold=0.025:ratio=10:attack=18:release=650:makeup=1[ducked];"
                     "[ducked]volume=0.23[music_low];"
                     "[voice_out][music_low]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[aout]")
            cmd += ["-filter_complex", graph, "-map", "0:v:0", "-map", "[aout]"]
        else:
            cmd += ["-vf", "ass=c.ass", "-map", "0:v:0", "-map", "1:a:0"]
        if music:
            # Burn captions before muxing the ducked soundtrack.
            cmd[cmd.index("-filter_complex") + 1] += ";[0:v]ass=c.ass[vout]"
            cmd[cmd.index("-map") + 1] = "[vout]"
        cmd += ["-t", f"{duration:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "out.mp4"]
        _run(cmd, cwd=str(tmp))
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(tmp / "out.mp4"), out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out

def probe(path: Path) -> dict:
    j = json.loads(_run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-show_entries", "format=duration", "-of", "json", str(path)]))
    d = {s["codec_type"]: float(s.get("duration") or j["format"]["duration"]) for s in j["streams"]}
    return {"video_s": d.get("video", 0.0), "audio_s": d.get("audio", 0.0), "format_s": float(j["format"]["duration"])}
