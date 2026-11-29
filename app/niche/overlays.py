"Legacy overlay entry point; timed word captions are the only on-screen text layer."
from pathlib import Path

def apply_short_overlays(video: Path, *, duration: float, hook: str, subscribe: str, debate: str, share: str="", ffmpeg: str="ffmpeg") -> Path:
    """No-op to prevent duplicate hook/title/paragraph overlays."""
    return Path(video)
