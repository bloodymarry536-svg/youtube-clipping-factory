"""One pinned, reviewed Commons clip for an isolated integration smoke test.

This is not general-purpose source search or proof of semantic relevance.
Never publish the test render or use the scratch marker for other media.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import time
from urllib.request import Request, urlopen
from urllib.parse import urlparse

from app.drive_media import DriveMedia

SOURCE = {
    "page": "https://commons.wikimedia.org/w/index.php?title=File:Sunrise_Glow_Over_Surf_Beach_with_Pink_Horizon_and_Vibrant_Sand_Tones.webm&oldid=1210039791",
    "url": "https://upload.wikimedia.org/wikipedia/commons/e/ee/Sunrise_Glow_Over_Surf_Beach_with_Pink_Horizon_and_Vibrant_Sand_Tones.webm",
    "author": "JaredMcKenzie",
    "license": "CC0-1.0",
    "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
    "sha1": "f731168d29e287072ba2a5dded194b072fe79d2e",
    "size": 7097794,
    "description": "Illustrative beach sunrise; not GTA gameplay or evidence of a news claim.",
}


def acquire(destination):
    deadline = time.monotonic() + 90
    request = Request(SOURCE["url"], headers={
        "User-Agent": "GTA-NEXT-media-integration/1.0 (https://github.com/bloodymarry536-svg/youtube-clipping-factory)"})
    digest = hashlib.sha1()
    size = 0
    partial = destination.with_suffix(".partial")
    try:
        with urlopen(request, timeout=20) as response, partial.open("wb") as output:
            parsed = urlparse(response.geturl())
            if parsed.scheme != "https" or parsed.hostname != "upload.wikimedia.org":
                raise ValueError("Unexpected download host")
            while True:
                if time.monotonic() >= deadline:
                    raise TimeoutError("Download time budget exhausted")
                block = response.read(65536)
                if not block:
                    break
                size += len(block)
                if size > SOURCE["size"]:
                    raise ValueError("Source size changed")
                digest.update(block)
                output.write(block)
        if size != SOURCE["size"] or digest.hexdigest() != SOURCE["sha1"]:
            raise ValueError("Pinned source integrity mismatch")
        partial.replace(destination)
    finally:
        partial.unlink(missing_ok=True)


def run():
    root = Path("out/experimental-media")
    root.mkdir(parents=True, exist_ok=True)
    broll = root / "broll"
    broll.mkdir(exist_ok=True)
    original = root / "source.webm"
    acquire(original)
    print("PASS: pinned Commons source SHA-1 and size", flush=True)
    output = root / "beach.mp4"
    subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                    "-i", str(original), "-t", "6", "-an", "-vf", "scale=540:960,fps=30",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23",
                    "-threads", "2", str(output)], check=True, timeout=60)
    from app.niche.cinematic import _probe_broll_asset
    valid, reason = _probe_broll_asset(output)
    if not valid:
        raise ValueError("Transcoded clip failed technical validation: " + reason)
    payload = output.read_bytes()
    sha = hashlib.sha256(payload).hexdigest()
    drive = DriveMedia.from_environment()
    item, created = drive.upload_approved(output, approved_sha256=sha,
        provenance_id="commons-1210039791-cc0")
    downloaded = drive.download_verified(item)
    if downloaded != payload:
        raise ValueError("Drive round trip mismatch")
    (broll / "beach_sunrise.mp4").write_bytes(downloaded)
    record = {**SOURCE, "derivative_sha256": sha, "changes": "6s excerpt, silent, 540x960, 30fps",
              "drive_verified": True, "asset_name": "beach_sunrise.mp4", "uploaded_this_run": created}
    (root / "provenance.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    # Only an isolated, explicitly reviewed CC0 derivative; original marker untouched.
    (broll / "RIGHTS_CONFIRMED.txt").write_text(
        "Isolated non-publishing smoke test only. CC0 derivative of Commons revision 1210039791; see ../provenance.json.\n",
        encoding="utf-8")
    print("PASS: approved clip", "uploaded" if created else "reused", "and downloaded byte-identically", flush=True)


if __name__ == "__main__":
    try:
        run()
    except Exception as exc:
        print("Acquisition smoke failed:", type(exc).__name__, getattr(exc, "code", ""), flush=True)
        raise SystemExit(1)
