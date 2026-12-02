"""Experimental two-clip acquisition using the public Commons API and existing Drive adapter.

CC0 metadata is a screening signal, not independent rights or semantic proof.
Never enable publication for this prototype.
"""
import hashlib
import json
import logging
import re
import subprocess
import time
from pathlib import Path
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

from app.drive_media import DriveMedia, MAX_BYTES
from .checkpoints import file_digest
from .local_visual_director import _concepts

API = "https://commons.wikimedia.org/w/api.php"
UA = "GTA-NEXT-media-integration/1.0 (https://github.com/bloodymarry536-svg/youtube-clipping-factory)"
MAX_SOURCE = 24_000_000
QUERIES = {"police":"police vehicle","helicopter":"helicopter","car":"car driving",
           "chase":"car driving","boat":"boat","water":"beach ocean",
           "party":"nightlife","street":"city street","wreck":"shipwreck"}
logger = logging.getLogger(__name__)


def source_identity(raw):
    raw = str(raw).lower()
    if re.fullmatch(r"[0-9a-f]{40}", raw):
        return raw
    n = int(raw, 36)
    if not 0 <= n < 2**160:
        raise ValueError("Invalid source SHA1")
    return f"{n:040x}"


def get_bytes(url, host, limit, deadline):
    if urlparse(url).scheme != "https" or urlparse(url).hostname != host:
        raise ValueError("Unapproved media host")
    if time.monotonic() >= deadline:
        raise TimeoutError("Acquisition budget elapsed")
    with urlopen(Request(url, headers={"User-Agent": UA}), timeout=15) as response:
        if urlparse(response.geturl()).hostname != host or urlparse(response.geturl()).scheme != "https":
            raise ValueError("Unexpected redirect")
        chunks = bytearray()
        while True:
            if time.monotonic() >= deadline:
                raise TimeoutError("Acquisition budget elapsed")
            block = response.read(65536)
            if not block:
                return bytes(chunks)
            chunks.extend(block)
            if len(chunks) > limit:
                raise ValueError("Download too large")


def candidates(text, deadline):
    wanted = _concepts(text)
    queries = list(dict.fromkeys(QUERIES[k] for k in sorted(wanted) if k in QUERIES))[:3]
    seen = set()
    for query in queries:
        params = {"action":"query","format":"json","generator":"search",
                  "gsrnamespace":6,"gsrlimit":20,
                  "gsrsearch":query+' filetype:video haswbstatement:P275=Q6938433',
                  "prop":"imageinfo","iiprop":"url|size|sha1|mime|extmetadata",
                  "iiextmetadatafilter":"LicenseShortName|LicenseUrl|Artist|Restrictions",
                  "iilimit":1}
        payload = json.loads(get_bytes(API+"?"+urlencode(params),"commons.wikimedia.org",2_000_000,deadline))
        if "error" in payload:
            raise ValueError("Commons search returned an API error")
        for page in sorted(payload.get("query",{}).get("pages",{}).values(),key=lambda p:p.get("index",999)):
            title = str(page.get("title",""))
            tags = _concepts(title)
            if not wanted.intersection(tags):
                continue
            info = (page.get("imageinfo") or [{}])[0]
            meta = info.get("extmetadata",{})
            def value(k):
                return str(meta.get(k,{}).get("value","")).strip()
            if (value("LicenseShortName").lower() not in {"cc0","cc0 1.0","cc0-1.0"}
                or value("LicenseUrl").rstrip("/") not in {"https://creativecommons.org/publicdomain/zero/1.0","http://creativecommons.org/publicdomain/zero/1.0"}
                or value("Restrictions").lower() not in {"","none"}
                or not value("Artist") or info.get("mime") not in {"video/webm","video/ogg","video/mp4"}
                or not 0 < int(info.get("size",0)) <= MAX_SOURCE):
                continue
            try:
                source = source_identity(info["sha1"])
            except (KeyError,ValueError):
                continue
            if source in seen:
                continue
            seen.add(source)
            yield {"title":title,"page":f"https://commons.wikimedia.org/?curid={int(page['pageid'])}",
                   "url":info["url"],"source_sha1":source,"size":int(info["size"]),
                   "author_metadata":value("Artist"),"license":"CC0-1.0",
                   "license_url":"https://creativecommons.org/publicdomain/zero/1.0/",
                   "rights_basis":"Commons metadata screened; independent review pending",
                   "concepts":sorted(tags)}


def acquire_pair(text, broll_dir):
    root = Path(broll_dir).parent
    broll_dir = Path(broll_dir)
    root.mkdir(parents=True,exist_ok=True)
    broll_dir.mkdir(exist_ok=True)
    deadline = time.monotonic()+150
    drive = DriveMedia.from_environment()
    inventory = drive.inventory()
    used_sources = {(i.get("appProperties") or {}).get("provenance_id") for i in inventory}
    used_sources.add("commons-sha1-f731168d29e287072ba2a5dded194b072fe79d2e")
    used_hashes = {i.get("sha256Checksum") for i in inventory}
    used_hashes.update(file_digest(p) for p in broll_dir.glob("*.mp4"))
    from .cinematic import _probe_broll_asset
    prepared = []
    attempts = 0
    for record in candidates(text,deadline):
        identity = "commons-sha1-"+record["source_sha1"]
        if identity in used_sources:
            continue
        attempts += 1
        if attempts > 5 or time.monotonic() >= deadline:
            break
        source = root/(record["source_sha1"]+".source")
        target = root/(record["source_sha1"]+".mp4")
        try:
            payload = get_bytes(record["url"],"upload.wikimedia.org",record["size"],deadline)
            if len(payload)!=record["size"] or hashlib.sha1(payload).hexdigest()!=record["source_sha1"]:
                raise ValueError("Source integrity mismatch")
            source.write_bytes(payload)
            # Preserve aspect ratio; existing renderer performs vertical crop.
            subprocess.run(["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-y",
                            "-i",str(source),"-t","6","-an","-vf",
                            "scale=540:960:force_original_aspect_ratio=decrease:force_divisible_by=2,fps=30",
                            "-c:v","libx264","-pix_fmt","yuv420p","-crf","25",
                            "-threads","2",str(target)],check=True,timeout=30,capture_output=True)
            valid,reason=_probe_broll_asset(target)
            duration=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration",
                           "-of","default=noprint_wrappers=1:nokey=1",str(target)],timeout=10,text=True).strip())
            digest=file_digest(target)
            if not valid or duration<2.85 or not 0<target.stat().st_size<=MAX_BYTES or digest in used_hashes:
                raise ValueError("Clip failed duration, uniqueness or size validation")
            used_hashes.add(digest)
            used_sources.add(identity)
            # Keep semantic filename hints from the original title, not invented tags.
            stem=re.sub(r"[^a-zA-Z0-9]+","_",record["title"])[:100]
            record.update(asset_name=f"fresh_{stem}_{record['source_sha1'][:12]}.mp4",
                          derivative_sha256=digest,changes="up to 6s excerpt, silent, scaled, 30fps")
            prepared.append((target,identity,record))
        except (OSError,ValueError,subprocess.SubprocessError) as exc:
            logger.warning("Fresh media candidate rejected: %s",type(exc).__name__)
            target.unlink(missing_ok=True)
        finally:
            source.unlink(missing_ok=True)
        if len(prepared)==2:
            break
    if len(prepared)!=2:
        raise ValueError("Two relevant CC0-screened new sources not found within search budget")
    records=[]
    for target,identity,record in prepared:
        item,created=drive.upload_approved(target,approved_sha256=record["derivative_sha256"],provenance_id=identity)
        if not created:
            raise ValueError("Fresh source unexpectedly already stored; no publishing")
        downloaded=drive.download_verified(item)
        (broll_dir/record["asset_name"]).write_bytes(downloaded)
        record.update(drive_verified=True,uploaded_this_run=True)
        records.append(record)
    (root/"provenance.json").write_text(json.dumps({"assets":records},indent=2),encoding="utf-8")
    logger.info("Two distinct new Commons derivatives uploaded and verified; rights review pending")
    return records
