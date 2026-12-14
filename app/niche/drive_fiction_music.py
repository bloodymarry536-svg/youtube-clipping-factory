"""Optional, bounded Drive music for fiction. Only explicitly catalogued tracks."""
import logging
from pathlib import Path
import httpx
from .spooky_drive_probe import authenticate_service_account, children, download

ROOT = "1sENDJO8x_4aPdVbib5o7pSPIWnMpYQt-"
FOLDER = "1lVAsdJNbKr5Z56v_Mh7FjUqk6IgbVJxs"
TRACK_ID = "1IemovFO8qG9Ebzd-dyePQRykQ20EGjLa"
SHA256 = "630ab7b1c57fbc1f5c26fa3bb37ad04958a4a4d102a10f8b8073108bf7719f7f"
CREDIT = ('Music: "Trepidation" by Kevin MacLeod (incompetech.com), '
          'CC BY 4.0 https://creativecommons.org/licenses/by/4.0/ — excerpt, trimmed and mixed. '
          'Source: https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1100034')
log = logging.getLogger(__name__)


def prepare_drive_music(out):
    """Return verified local track or a nonfatal, reportable reason."""
    target = Path(out) / "Trepidation.mp3"
    try:
        with httpx.Client(timeout=httpx.Timeout(30, connect=10)) as client:
            authenticate_service_account(client)
            if not any(e.get("id") == FOLDER and e.get("mimeType") ==
                       "application/vnd.google-apps.folder" for e in children(client, ROOT)):
                raise ValueError("Music folder unavailable")
            entry = next(e for e in children(client, FOLDER)
                         if e.get("id") == TRACK_ID and e.get("name") == target.name
                         and e.get("mimeType") in {"audio/mpeg", "audio/mp3"})
            if not 0 < int(entry.get("size") or 0) <= 40 * 1024 * 1024:
                raise ValueError("Invalid music size")
            target.parent.mkdir(parents=True, exist_ok=True)
            if download(client, entry, target) != SHA256:
                raise ValueError("Music hash mismatch")
        return target, {"status": "verified", "drive_id": TRACK_ID,
                        "sha256": SHA256, "attribution": CREDIT}
    except Exception as exc:
        target.unlink(missing_ok=True)
        log.warning("Optional Drive music unavailable: %s", type(exc).__name__)
        return None, {"status": "unavailable", "reason": type(exc).__name__}
