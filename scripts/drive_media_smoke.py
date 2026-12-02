"""Isolated smoke test: create and round-trip two tiny original synthetic MP4s."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from app.drive_media import DriveMedia


def run():
    drive = DriveMedia.from_environment()
    with tempfile.TemporaryDirectory() as directory:
        for color in ("red", "blue"):
            clip = Path(directory) / (color + ".mp4")
            subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
                            "-f", "lavfi", "-i", f"color=c={color}:s=160x288:r=12:d=1",
                            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-threads", "1",
                            str(clip)], check=True, timeout=20, capture_output=True)
            probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                                    "-show_entries", "stream=codec_type", "-of", "json",
                                    str(clip)], check=True, timeout=10, capture_output=True)
            if not any(s.get("codec_type") == "video" for s in json.loads(probe.stdout)["streams"]):
                raise ValueError("Synthetic test video invalid")
            data = clip.read_bytes()
            item, created = drive.upload_approved(
                clip, approved_sha256=hashlib.sha256(data).hexdigest(),
                provenance_id="original-synthetic-smoke-v1-" + color)
            if drive.download_verified(item) != data:
                raise ValueError("Round trip mismatch")
            print("PASS: synthetic", color, "clip;", "uploaded" if created else "reused", flush=True)
    print("PASS: two protected original media round trips; no deletions.", flush=True)


if __name__ == "__main__":
    try:
        run()
    except Exception as exc:
        # Never print credentials, response bodies or request URLs.
        print("Media smoke failed:", type(exc).__name__, getattr(exc, "code", ""), flush=True)
        raise SystemExit(1)
