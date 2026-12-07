"""Validation for a manually reviewed original explainer export."""
from fractions import Fraction
from pathlib import Path
import re
from urllib.parse import urlsplit

from .quality_gate import validate_story_script, validate_video_pixels

_LICENSES = {"CC BY 3.0", "CC BY 4.0", "CC0", "Public domain"}


def _https(value):
    return isinstance(value, str) and value.startswith("https://") and bool(urlsplit(value).hostname)


def verify_reserve(rights, clip, media_path: Path):
    from app.rendering import _probe

    permissions = rights.get("permissions")
    required = ("original_commentary", "synthetic_voice", "source_cited",
                "no_game_footage_or_third_party_music", "stock_video_cleared")
    if (not isinstance(permissions, dict) or any(permissions.get(key) is not True for key in required)
            or rights.get("voice_engine") not in {"kokoro", "edge-tts:en-US-AndrewNeural"}
            or not isinstance(rights.get("evidence_reference"), str) or not rights["evidence_reference"].strip()):
        raise ValueError("Reviewed reserve requires documented original-explainer rights and voice provenance.")
    assets = rights.get("stock_video")
    if not isinstance(assets, list):
        raise ValueError("Reviewed reserve requires an explicit stock-video ledger.")
    for asset in assets:
        if (not isinstance(asset, dict) or asset.get("license") not in _LICENSES
                or not _https(asset.get("url")) or not _https(asset.get("license_url"))
                or any(not isinstance(asset.get(key), str) or not asset[key].strip()
                       for key in ("credit", "edits"))
                or any(asset[key] not in clip["description"] for key in ("url", "license_url", "credit", "edits"))):
            raise ValueError("Reviewed reserve stock footage requires a compatible license and complete description credit.")
    script = clip.get("commentary", "")
    validate_story_script(script)
    if not 55 <= len(re.findall(r"\b[\w'-]+\b", script)) <= 70:
        raise ValueError("Reviewed reserve narration must contain 55–70 words.")
    info = _probe(media_path)
    video = next((stream for stream in info["streams"] if stream["codec_type"] == "video"), {})
    total = float(info.get("format", {}).get("duration", 0))
    narration = clip.get("story_seconds")
    if ((video.get("width"), video.get("height")) != (1080, 1920)
            or Fraction(video.get("avg_frame_rate", "0")) != 60
            or not 12 <= total <= 58
            or type(narration) not in (int, float) or not 0.6 * total <= narration < total):
        raise ValueError("Reviewed reserve requires a 1080×1920 60 fps Short with sufficient narration.")
    validate_video_pixels(media_path)
