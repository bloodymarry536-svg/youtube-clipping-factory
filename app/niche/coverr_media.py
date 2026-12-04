"""Bounded Coverr stock acquisition for isolated, non-publishing review.

Metadata relevance is not visual or rights approval. Do not pass these assets
to production, or mark Drive/visual verification complete here.
"""
from pathlib import Path
import hashlib
import json
import os
import re
import subprocess
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener

API = "https://api.coverr.co/videos"
UA = "youtube-clipping-factory/1.0 (+https://github.com/bloodymarry536-svg/youtube-clipping-factory)"
MAX_SEARCHES = 6
MAX_DOWNLOADS = 3
MAX_BYTES = 30_000_000
LICENSE = "https://coverr.co/license"
HOSTS = {"storage.coverr.co", "cdn.coverr.co"}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def safe_mode():
    if any(os.environ.get(k, "").lower() != "false" for k in
           ("YOUTUBE_UPLOAD_ENABLED", "YOUTUBE_PUBLIC_AUTOPUBLISH_ENABLED")):
        raise ValueError("Explicit non-publishing mode required")


def read_bytes(url, *, key=None, limit=MAX_BYTES, opener=None):
    u = urlsplit(url)
    allowed = {"api.coverr.co"} if key else HOSTS
    if u.scheme != "https" or u.netloc not in allowed:
        raise ValueError("Unapproved Coverr origin")
    headers = {"User-Agent": UA}
    if key:
        headers.update(Authorization="Bearer " + key, Accept="application/json")
    opener = opener or build_opener(NoRedirect())
    try:
        with opener.open(Request(url, headers=headers), timeout=25) as response:
            data = response.read(limit + 1)
    except OSError:
        # Never expose signed URLs or credentials in exception messages.
        raise ValueError("Coverr request failed") from None
    if not 0 < len(data) <= limit:
        raise ValueError("Invalid response size")
    return data


def candidates(queries, key, *, fetch=read_bytes):
    safe_mode()
    if not key.strip():
        raise ValueError("Missing Coverr API key")
    seen = set()
    for query in list(dict.fromkeys(q.strip() for q in queries if q.strip()))[:MAX_SEARCHES]:
        params = {"query": query[:150], "filter": "is_premium:false,-is_ai_generated:true",
                  "page_size": 12, "urls": "true"}
        payload = json.loads(fetch(API + "?" + urlencode(params), key=key, limit=2_000_000))
        rows = payload.get("hits", payload.get("videos", []))
        if not isinstance(rows, list):
            raise ValueError("Unexpected Coverr result format")
        for row in sorted(rows, key=lambda r: r.get("is_vertical") is not True):
            id = row.get("id", "")
            if not isinstance(id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", id) or id in seen:
                continue
            if row.get("is_premium") is not False or row.get("is_ai_generated") is not False:
                continue
            if row.get("is_sponsored") is True or row.get("sponsored") is True:
                continue
            url = (row.get("urls") or {}).get("mp4_download")
            if not isinstance(url, str) or urlsplit(url).scheme != "https" or urlsplit(url).netloc not in HOSTS:
                continue
            seen.add(id)
            yield row, url, query


def stage(queries, root, key, *, fetch=read_bytes, probe=None):
    safe_mode()
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise ValueError("Use a new isolated review directory")
    records, seen_hashes = [], set()
    attempts = 0
    for row, url, query in candidates(queries, key, fetch=fetch):
        if attempts >= MAX_DOWNLOADS:
            break
        attempts += 1
        data = fetch(url, limit=MAX_BYTES)
        digest = hashlib.sha256(data).hexdigest()
        if digest in seen_hashes:
            continue
        path = root / (row["id"] + ".mp4")
        path.write_bytes(data)
        try:
            if probe is None:
                info = json.loads(subprocess.check_output(
                    ["ffprobe", "-v", "error", "-show_streams", "-show_format",
                     "-of", "json", str(path)], timeout=15))
            else:
                info = probe(path)
            v = next(s for s in info["streams"] if s["codec_type"] == "video")
            duration = float(info["format"]["duration"])
            if duration < 2.85 or min(v["width"], v["height"]) < 720:
                raise ValueError("Insufficient HD quality")
        except (OSError, ValueError, KeyError, StopIteration, subprocess.SubprocessError):
            path.unlink(missing_ok=True)
            continue
        seen_hashes.add(digest)
        records.append({
            "provider": "coverr", "source_id": row["id"], "title": row.get("title"),
            "query": query, "asset_name": path.name, "sha256": digest,
            "bytes": len(data), "width": v["width"], "height": v["height"],
            "duration": duration, "license_url": LICENSE,
            "credit": "Coverr.co", "creator_metadata": row.get("creator"),
            "download_method": "mp4_download",
            "status": "pending_visual_and_asset_rights_review",
            "illustrative_only": True, "drive_verified": False,
        })
    (root / "review.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
    return records
