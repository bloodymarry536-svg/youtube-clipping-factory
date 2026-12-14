"""Bounded, optional, owner-cleared Drive sound effects for fiction."""
import hashlib
import logging
import subprocess
from pathlib import Path

import httpx

from .spooky_drive_probe import authenticate_service_account, children, download

ROOT = "1yB-bQjtZzrHRjUKq2d8bXoow4QcOG0Bi"
SOUNDS = "1j7c8qqUNgNfSmnW1uNey7bTWD2LHqvSF"
FOLDER = "application/vnd.google-apps.folder"
# Exact observed Wyzowl CC0 kit filenames in their known category folders.
# Existing cue semantics and timestamps are deliberately preserved.
CUES = {
    "bass_boom": ("1-ZNWSuu0qdXixLSFK7mVkD7-lAjNuf1h",
                  ("boom-hit-medium.wav", "boom-hit-soft.wav")),
    "slap_hit": ("1TNa4iOrTemA_Svu-15qeotK0FEXquabW",
                 ("cinematic-slam-big.wav",)),
    "cash_ching": ("1oYAwgoRQbflHOYWi9-EDs6W3Z11Z1kxo",
                   ("money-register.wav",)),
    "suspense_riser": ("1iX48vF0nsmLZBKQC0uhhA_vycn6kGMtt",
                       ("riser-1s-soft.wav", "riser-2s-soft.wav")),
    "whoosh": ("10O_IL4eLukFFhwTBD3EeNlHNDJ_Wodaz",
               ("swish-soft.wav", "swish-medium.wav")),
}
log = logging.getLogger(__name__)


def prepare_drive_sfx(out, cues, story_key):
    """Download at most three requested effects, trim to short stems, report misses."""
    out = Path(out)
    wanted = list(dict.fromkeys(cues))[:3]
    assets, report = {}, {"requested": wanted, "selected": {}, "missing": []}
    if not wanted:
        return assets, report
    try:
        out.mkdir(parents=True, exist_ok=True)
        with httpx.Client(timeout=httpx.Timeout(15, connect=5)) as client:
            authenticate_service_account(client)
            root = list(children(client, ROOT))
            if not any(e.get("id") == SOUNDS and e.get("mimeType") == FOLDER for e in root):
                raise ValueError("SFX sounds folder unavailable")
            if not any(e.get("id") == "133Lh-kjD2udVk0L9KDEmm50peuRfDWRB" for e in root):
                raise ValueError("SFX license unavailable")
            folders = {e["id"] for e in children(client, SOUNDS) if e.get("mimeType") == FOLDER}
            for cue in wanted:
                raw, stem = out / (cue + ".source.wav"), out / (cue + ".wav")
                try:
                    folder, names = CUES[cue]
                    if folder not in folders:
                        raise ValueError("Expected SFX category missing")
                    eligible = [e for e in children(client, folder)
                                if e.get("name") in names
                                and e.get("mimeType") in {"audio/wav", "audio/x-wav", "audio/wave", "audio/vnd.wave"}
                                and 0 < int(e.get("size") or 0) <= 8 * 1024 * 1024
                                and e.get("md5Checksum")]
                    entry = max(eligible, key=lambda e: hashlib.sha256(
                        f"{story_key}:{cue}:{e['id']}".encode()).hexdigest())
                    digest = download(client, entry, raw)
                    # Bound effect duration; do not insert a minute-long source in the mix.
                    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y",
                                    "-i", str(raw), "-t", "2.5", "-af", "afade=t=out:st=2.4:d=0.1",
                                    "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(stem)],
                                   check=True, capture_output=True, timeout=12)
                    if not stem.is_file() or stem.stat().st_size <= 44:
                        raise ValueError("Empty SFX stem")
                    assets[cue] = stem
                    report["selected"][cue] = {"drive_id": entry["id"], "name": entry["name"],
                                                "sha256": digest, "license": "CC0-1.0",
                                                "max_seconds": 2.5}
                except Exception as exc:
                    stem.unlink(missing_ok=True)
                    report["missing"].append({"cue": cue, "reason": type(exc).__name__})
                finally:
                    raw.unlink(missing_ok=True)
    except Exception as exc:
        report["missing"].extend({"cue": cue, "reason": type(exc).__name__}
                                 for cue in wanted if cue not in assets)
    log.info("Drive SFX selection: %d selected, %d missing", len(assets), len(report["missing"]))
    return assets, report
