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
import math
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
            if not math.isfinite(duration) or duration < 2.85 or min(v["width"], v["height"]) < 720:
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

def reviewed_assets(root, review_path, *, narration, broll_dir):
    """Accept only exact-byte, explicitly human-reviewed illustrative assets.

    A metadata hit alone never authorizes rendering. No Coverr bytes are sent
    to AI models. Rights review and creator attribution are per asset.
    """
    from .local_visual_director import _concepts, _CONCEPTS
    safe_mode()
    root, broll_dir = Path(root), Path(broll_dir)
    if broll_dir.resolve() == Path("assets/broll").resolve():
        raise ValueError("Coverr cannot enter the production B-roll pool")
    rows = json.loads((root / "review.json").read_text(encoding="utf-8"))
    approvals = json.loads(Path(review_path).read_text(encoding="utf-8"))
    if not isinstance(approvals, dict) or approvals.get("mode") != "human_review":
        raise ValueError("Explicit human review pack required")
    approved = approvals.get("assets", {})
    if not isinstance(approved, dict):
        raise ValueError("Invalid approval registry")
    wanted = _concepts(narration)
    records = []
    for row in rows:
        asset_id = row["source_id"]
        review = approved.get(asset_id)
        if not review:
            continue
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", asset_id):
            raise ValueError("Invalid Coverr asset ID")
        source = root / (asset_id + ".mp4")
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        if (row.get("provider") != "coverr" or row.get("asset_name") != source.name
                or digest != row.get("sha256") or digest != review.get("sha256")
                or review.get("visual_approved") is not True
                or review.get("asset_rights_reviewed") is not True
                or not isinstance(review.get("reviewer"), str) or not review["reviewer"].strip()):
            raise ValueError("Invalid or stale human review for Coverr asset")
        concepts = review.get("concepts")
        if not isinstance(concepts, list) or not all(isinstance(x, str) for x in concepts):
            raise ValueError("Invalid reviewed concepts")
        concepts = sorted(set(concepts) & set(_CONCEPTS))
        if not wanted.intersection(concepts):
            continue
        creator = review.get("creator")
        creator_url = review.get("creator_url")
        page = review.get("page")
        if not isinstance(creator, str) or not creator.strip():
            raise ValueError("Creator credit must be verified, or explicitly marked not listed")
        def coverr_link(value):
            if not isinstance(value, str):
                return False
            url = urlsplit(value)
            return url.scheme == "https" and url.netloc in {"coverr.co", "www.coverr.co"} and not url.query and not url.fragment
        if not coverr_link(page) or (creator != "Not listed" and not coverr_link(creator_url)):
            raise ValueError("Verified Coverr source and creator links required")
        name = "coverr_" + asset_id + ".mp4"
        record = dict(provider="coverr", source_id=asset_id, asset_name=name,
                      derivative_sha256=digest, source_sha1=hashlib.sha1(source.read_bytes()).hexdigest(),
                      title=row.get("title"), page=page, license="Coverr", license_url=LICENSE,
                      author=creator, creator_url=creator_url, credit="Coverr.co https://coverr.co/",
                      changes="Edited into illustrative Short", local_review_verified=True,
                      drive_verified=False, uploaded_this_run=False, illustrative_only=True,
                      visual_review={"approved": True, "concepts": concepts, "kind": "real_world",
                                     "basis": "explicit_human_review", "reviewer": review["reviewer"]})
        records.append((source, record))
    if len({r["derivative_sha256"] for _, r in records}) != len(records):
        raise ValueError("Duplicate reviewed bytes")
    broll_dir.mkdir(parents=True, exist_ok=True)
    for source, record in records:
        target = broll_dir / record["asset_name"]
        if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() != record["derivative_sha256"]:
            raise ValueError("Conflicting scratch asset")
        target.write_bytes(source.read_bytes())
    return [record for _, record in records]

def integration_enabled():
    return os.environ.get("NICHE_COVERR_REVIEWED") == "1"


def integration_guard(broll_dir):
    safe_mode()
    root = Path(broll_dir).resolve()
    if not integration_enabled() or not root.is_relative_to(Path("out").resolve()):
        raise ValueError("Coverr experiment requires isolated output pool")
    if os.environ.get("NICHE_ADAPTIVE_EDIT") != "1" or os.environ.get("NICHE_CONTEXT_VISUALS") != "1":
        raise ValueError("Coverr requires adaptive contextual rendering")
    if os.environ.get("NICHE_REQUIRE_TWO_FRESH") == "1":
        raise ValueError("Coverr experiment has no mandatory fresh quota")


def prepare_for_render(narration, broll_dir):
    integration_guard(broll_dir)
    broll_dir = Path(broll_dir)
    provenance = broll_dir.parent / "provenance.json"
    # Remove old experimental clips before processing another story.
    for old in broll_dir.glob("coverr_*.mp4"):
        old.unlink()
    provenance.unlink(missing_ok=True)
    records = reviewed_assets(os.environ["NICHE_COVERR_STAGE_DIR"],
                             os.environ["NICHE_COVERR_APPROVALS"],
                             narration=narration, broll_dir=broll_dir)
    provenance.write_text(json.dumps({"assets": records}, indent=2), encoding="utf-8")
    return records


def verified_local_record(clip, row, broll_dir):
    if not integration_enabled():
        return False
    integration_guard(broll_dir)
    return (row.get("provider") == "coverr" and row.get("local_review_verified") is True
            and row.get("illustrative_only") is True
            and row.get("drive_verified") is False
            and row.get("uploaded_this_run") is False
            and row.get("asset_name") == clip.name
            and clip.name.startswith("coverr_")
            and hashlib.sha256(clip.read_bytes()).hexdigest() == row.get("derivative_sha256")
            and (row.get("visual_review") or {}).get("basis") == "explicit_human_review"
            and (row.get("visual_review") or {}).get("approved") is True)
