"""Verify evidence carried by the autonomous creator's private render manifest."""
from fractions import Fraction
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

from .quality_gate import validate_video_pixels


def creator_source(card, provenance, root):
    """Older checkpoints kept the original publisher card in the creator ledger."""
    if all(isinstance(card.get(field), str) and card[field].strip() for field in ("title", "summary")):
        return card["title"], card["summary"]
    entry = provenance.get(str(card.get("id", "")).removeprefix("gta-"), {})
    source = entry.get("card", {})
    if (not entry.get("out") or Path(entry["out"]).resolve() != root
            or source.get("source_url") != card.get("source_url")
            or not source.get("title") or not source.get("summary")):
        raise ValueError("Original publisher headline and evidence summary are missing.")
    return source["title"], source["summary"]


def verify_creator_preview(item, video, description, sha256):
    if (item.get("reviewed_creator_preview") is not True or item.get("production_eligible") is not False
            or item.get("autonomous_gta") is not True or item.get("video_sha256") != sha256(video)):
        raise ValueError("Expected a checksum-verified autonomous creator preview.")
    if video.parent.name != "final" or video.parents[1].name != item["card"]["id"]:
        raise ValueError("Expected the final render inside its creator checkpoint.")
    if "Illustrative footage (not GTA gameplay or source evidence)" not in description:
        raise ValueError("Missing illustrative-footage disclosure.")
    shots = item.get("shots")
    if not isinstance(shots, list) or not shots:
        raise ValueError("Missing shot provenance.")
    for shot in shots:
        if not isinstance(shot, dict) or not isinstance(shot.get("provenance"), dict):
            raise ValueError("Missing shot provenance.")
        row = shot["provenance"]
        license_name = row.get("license", "")
        license_url = row.get("license_url", "")
        page = row.get("page", "")
        credit = row.get("attribution") or row.get("author")
        version = re.fullmatch(r"CC-BY-(3\.0|4\.0)", license_name)
        credit_fields = (row.get("title"), credit, page, license_name, license_url, row.get("changes"))
        if (not version or license_url != f"https://creativecommons.org/licenses/by/{version[1]}/"
                or urlsplit(page).scheme != "https" or urlsplit(page).hostname != "commons.wikimedia.org"
                or row.get("rights_basis") != "commons_metadata_screened"
                or shot.get("authentic_event") is not False
                or not all(isinstance(value, str) and value and value in description for value in credit_fields)):
            raise ValueError("Incomplete or inconsistent Commons attribution.")
        source_id = row.get("source_sha1", "")
        if not re.fullmatch(r"[0-9a-f]{40}", source_id):
            raise ValueError("Missing original Commons file identity.")
        extract = video.parents[1] / "media" / f"{source_id}.mp4"
        if extract.is_symlink() or not extract.is_file() or sha256(extract) != row.get("sha256"):
            raise ValueError("The credited footage extract is missing or changed.")
    streams = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-of", "json", str(video)
    ], timeout=20))["streams"]
    visual = next((stream for stream in streams if stream["codec_type"] == "video"), {})
    cta = item.get("cta", {})
    expected = cta.get("start", 0) + cta.get("seconds", 0)
    if (visual.get("width") != 1080 or visual.get("height") != 1920
            or Fraction(visual["avg_frame_rate"]) != 60
            or cta.get("seconds", 0) <= 0
            or abs(float(visual["duration"]) - expected) > 0.05):
        raise ValueError("Final video does not match the portrait render and full CTA timing.")
    validate_video_pixels(video)
