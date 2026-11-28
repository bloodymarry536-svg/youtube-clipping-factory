"""50/50 split-screen layout for the streamer lane: source on top, commentator panel on the bottom.
Panel = a supplied facecam/reaction clip, or (default) an animated waveform of the voiceover."""
from __future__ import annotations
import shutil, tempfile
from pathlib import Path
from .compose import _run

W, H = 1080, 1920

def render_split(source: Path, wav: Path, ass_text: str, out: Path, duration: float, panel: Path | None = None) -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="split_"))
    try:
        shutil.copy(source, tmp / "s.mp4"); shutil.copy(wav, tmp / "a.wav"); (tmp / "c.ass").write_text(ass_text, encoding="utf-8")
        top = f"[0:v]scale={W}:{H//2}:force_original_aspect_ratio=increase,crop={W}:{H//2},setsar=1[t]"
        if panel:
            shutil.copy(panel, tmp / "p.mp4")
            cmd_in = ["-i", "s.mp4", "-i", "a.wav", "-i", "p.mp4"]
            bottom = f"[2:v]scale={W}:{H//2}:force_original_aspect_ratio=increase,crop={W}:{H//2},setsar=1[b]"
        else:
            cmd_in = ["-i", "s.mp4", "-i", "a.wav"]
            bottom = f"[1:a]showwaves=s={W}x{H//2}:mode=cline:colors=0xffc400:rate=30,format=yuv420p[b]"
        graph = f"{top};{bottom};[t][b]vstack=inputs=2,ass=c.ass[v]"
        _run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", *cmd_in, "-filter_complex", graph, "-map", "[v]", "-map", "1:a:0", "-t", f"{duration:.3f}",
              "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "out.mp4"], cwd=str(tmp))
        out.parent.mkdir(parents=True, exist_ok=True); shutil.move(str(tmp / "out.mp4"), out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out
