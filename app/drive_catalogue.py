"""Metadata-first Drive shortlist. No downloads until a reviewed match exists.

Registry approval is an operator decision, not independent legal verification.
Existing clips never count as fresh. No upload, deletion or publishing.
"""
import re
from app.drive_media import eligible_media, MAX_BYTES
from app.niche.local_visual_director import _concepts

def shortlist(items, registry, narration, *, limit=3):
    if type(limit) is not int or not 1 <= limit <= 3:
        raise ValueError("Shortlist limit must be 1..3")
    if registry.get("schema") != 1:
        raise ValueError("Unsupported review registry")
    wanted = _concepts(narration)
    if not wanted:
        return []
    rows = {}
    for row in registry["entries"]:
        key = (row["provenance_id"], row["sha256"])
        if key in rows:
            raise ValueError("Duplicate review identity")
        rows[key] = row
    ranked = []
    for item in items:
        if not eligible_media(item):
            continue
        digest = item["sha256Checksum"]
        provenance = item["appProperties"].get("provenance_id")
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            continue
        row = rows.get((provenance, digest), {})
        if (row.get("status") != "approved" or row.get("rights_reviewed") is not True
                or row.get("visual_reviewed") is not True):
            continue
        if not isinstance(provenance, str) or not re.fullmatch(r"commons-sha1-[0-9a-f]{40}|pexels-[0-9]+", provenance):
            continue
        tags = row.get("concepts")
        if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
            continue
        if not all(isinstance(row.get(k), str) and row[k].strip() for k in ("page", "license", "author")):
            continue
        matches = wanted & set(tags)
        if not matches:
            continue
        try:
            size = int(item["size"])
        except (KeyError, TypeError, ValueError):
            continue
        if not 0 < size <= MAX_BYTES:
            continue
        ranked.append((-len(matches), size, digest, str(item["id"]), item, sorted(matches)))
    selected, seen = [], set()
    for _, _, digest, _, item, matches in sorted(ranked, key=lambda r: r[:4]):
        if digest in seen:
            continue
        seen.add(digest)
        selected.append((item, matches))
        if len(selected) == limit:
            break
    return selected

def retrieve(drive, registry, narration, *, limit=3):
    """Return verified existing bytes only; no render approval or fresh credit."""
    result = []
    for item, matches in shortlist(drive.inventory(), registry, narration, limit=limit):
        data = drive.download_verified(item)
        result.append({"sha256": item["sha256Checksum"], "matches": matches,
                       "provenance_id": item["appProperties"]["provenance_id"],
                       "fresh": False, "data": data})
    return result
