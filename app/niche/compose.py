"""Mux voiceover + burned-in captions onto a rendered video, and measure the result."""
from __future__ import annotations
import json, shutil, subprocess, tempfile
from pathlib import Path

class ComposeError(RuntimeError):
    pass

def _run(cmd: list[str], cwd: str | None = None) -> str:
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if r.returncode: raise ComposeError(f"{cmd[0]} failed ({r.returncode}): {r.stderr[-400:]}")
    return r.stdout

def compose(video: Path, wav: Path, ass_text: str, out: Path, duration: float) -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="compose_"))
    try:
        shutil.copy(video, tmp / "v.mp4"); shutil.copy(wav, tmp / "a.wav"); (tmp / "c.ass").write_text(ass_text, encoding="utf-8")
        _run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", "v.mp4", "-i", "a.wav", "-vf", "ass=c.ass", "-map", "0:v:0", "-map", "1:a:0",
              "-t", f"{duration:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
              "-movflags", "+faststart", "out.mp4"], cwd=str(tmp))
        out.parent.mkdir(parents=True, exist_ok=True); shutil.move(str(tmp / "out.mp4"), out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out

def probe(path: Path) -> dict:
    j = json.loads(_run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-show_entries", "format=duration", "-of", "json", str(path)]))
    d = {s["codec_type"]: float(s.get("duration") or j["format"]["duration"]) for s in j["streams"]}
    return {"video_s": d.get("video", 0.0), "audio_s": d.get("audio", 0.0), "format_s": float(j["format"]["duration"])}
