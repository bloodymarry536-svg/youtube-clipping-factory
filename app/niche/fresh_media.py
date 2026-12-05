"""Experimental two-clip acquisition using the public Commons API and existing Drive adapter.

CC0 and CC BY metadata are screening signals, not independent rights or semantic proof.
Never enable publication for this prototype.
"""
import hashlib
from collections import Counter
from html.parser import HTMLParser
import json
import logging
import os
from itertools import chain, islice
import re
import subprocess
import time
from pathlib import Path
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

from app.drive_media import DriveMedia, MAX_BYTES
from .checkpoints import file_digest
from .local_visual_director import _concepts, is_illustrative_title

API = "https://commons.wikimedia.org/w/api.php"
UA = "GTA-NEXT-media-integration/1.0 (https://github.com/bloodymarry536-svg/youtube-clipping-factory)"
MAX_SOURCE = 35_000_000
QUERIES = {
    "billboard": ("billboard", "advertising sign"),
    "street": ("road traffic", "street traffic", "highway"),
    "car": ("car driving", "car traffic", "motor vehicle"),
    "police": ("police car", "police vehicle"),
    "helicopter": ("helicopter flying", "helicopter"),
    "chase": ("car driving", "road traffic"),
    "boat": ("boat sailing", "boat"),
    "water": ("beach ocean", "coast"),
    "party": ("nightlife", "dancing"),
    "snow": ("snowfall street", "snow road", "snow falling", "snow city", "snow walking", "snow driving"),
    "museum": ("art museum", "art gallery", "museum interior", "museum exterior"),
    "cemetery": ("cemetery", "cemetery walking", "graveyard", "cemetery tour", "cemetery aerial", "cemetery path"),
    "wreck": ("shipwreck", "wreck"),
    "city": ("Miami city", "city skyline", "urban street"),
    "gaming": ("gaming setup", "computer gaming"),
    "motorcycle": ("motorcycle riding", "motorcycle"),
    "aircraft": ("airplane landing", "aircraft"),
    "train": ("train moving", "railway"),
    "weather": ("rain storm", "lightning"),
}
ALLOWED_LICENSES = {
    "cc0": ("CC0-1.0", "/publicdomain/zero/1.0"),
    "cc0 1.0": ("CC0-1.0", "/publicdomain/zero/1.0"),
    "cc0-1.0": ("CC0-1.0", "/publicdomain/zero/1.0"),
    "cc by 4.0": ("CC-BY-4.0", "/licenses/by/4.0"),
    "cc by 3.0": ("CC-BY-3.0", "/licenses/by/3.0"),
}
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


class _PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
    def handle_data(self, data):
        self.parts.append(data)


def plain(value):
    parser = _PlainText()
    parser.feed(str(value or ""))
    return " ".join(" ".join(parser.parts).split())


def metadata_value(meta, key):
    return str(meta.get(key, {}).get("value", "")).strip()


def screen_license(meta):
    allowed = ALLOWED_LICENSES.get(metadata_value(meta, "LicenseShortName").lower())
    if not allowed:
        return None
    code, path = allowed
    url = urlparse(metadata_value(meta, "LicenseUrl"))
    if (url.scheme not in {"http","https"} or url.netloc != "creativecommons.org"
            or url.path.rstrip("/") != path or url.query or url.fragment):
        return None
    if metadata_value(meta, "Restrictions").lower() not in {"","none"}:
        return None
    artist = plain(metadata_value(meta, "Artist"))
    attribution = plain(metadata_value(meta, "Attribution"))
    credit = plain(metadata_value(meta, "Credit"))
    copyright_notice = plain(metadata_value(meta,"CopyrightNotice"))
    if not artist or any(len(v)>500 for v in (artist,attribution,credit,copyright_notice)):
        return None
    return {"license":code,"license_url":"https://creativecommons.org"+path+"/",
            "author":artist,"attribution":attribution,"credit":credit,
            "copyright_notice":copyright_notice,
            "rights_basis":"Commons metadata screened; independent rights review pending"}


def search_queries(text):
    wanted = _concepts(text)
    active = [alts for k,alts in QUERIES.items() if k in wanted]
    queries = []
    for i in range(max(map(len,active),default=0)):
        for alts in active:
            if i<len(alts) and alts[i] not in queries:
                queries.append(alts[i])
    return queries[:7]


def candidates(text, deadline, *, queries=None):
    wanted = _concepts(text)
    seen = set()
    counts = Counter()
    try:
        for query in (queries if queries is not None else search_queries(text)):
            if time.monotonic() >= deadline:
                break
            params = {"action":"query","format":"json","generator":"search",
                      "gsrnamespace":6,"gsrlimit":35,
                      "gsrsearch":query+" filetype:video filesize:<35000",
                      "prop":"imageinfo","iiprop":"url|size|sha1|mime|extmetadata",
                      "iiextmetadatafilter":"LicenseShortName|LicenseUrl|Artist|Attribution|Credit|CopyrightNotice|Restrictions",
                      "iilimit":1}
            try:
                payload = json.loads(get_bytes(API+"?"+urlencode(params),"commons.wikimedia.org",3_000_000,deadline))
            except (OSError,ValueError):
                counts["query_error"]+=1
                continue
            if "error" in payload:
                counts["query_error"]+=1
                continue
            pages = list(payload.get("query",{}).get("pages",{}).values())
            counts["queries"]+=1
            counts["results"]+=len(pages)
            pages.sort(key=lambda p:(-len(wanted & _concepts(str(p.get("title","")))),p.get("index",999)))
            for page in pages:
                title = str(page.get("title",""))
                if not is_illustrative_title(title):
                    counts["promotional_graphic"]+=1
                    continue
                tags = _concepts(title)
                if not wanted.intersection(tags):
                    counts["title_mismatch"]+=1
                    continue
                info = (page.get("imageinfo") or [{}])[0]
                licence = screen_license(info.get("extmetadata",{}))
                if not licence:
                    counts["license_rejected"]+=1
                    continue
                if (info.get("mime") not in {"video/webm","video/ogg","video/mp4"}
                    or not 0<int(info.get("size",0))<=MAX_SOURCE):
                    counts["format_or_size"]+=1
                    continue
                try:
                    source = source_identity(info["sha1"])
                    pageid = int(page["pageid"])
                    url = info["url"]
                except (KeyError,ValueError):
                    counts["missing_identity"]+=1
                    continue
                if source in seen:
                    continue
                seen.add(source)
                counts["eligible"]+=1
                yield {**licence,"title":title,"page":f"https://commons.wikimedia.org/?curid={pageid}",
                       "url":url,"source_sha1":source,"size":int(info["size"]),"concepts":sorted(tags)}
    finally:
        logger.info("Commons discovery counters: %s",dict(counts))


def attribution_text(records):
    lines = ["Illustrative footage (not GTA gameplay or source evidence):"]
    for r in records:
        parts = [r["title"],"Creator: "+r["author"],r["page"],r["license"]+" "+r["license_url"],
                 "Edited: "+r["changes"]]
        parts.extend(r[k] for k in ("attribution","credit","copyright_notice") if r.get(k))
        lines.append(" | ".join(parts))
    result = "\n".join(lines)
    if len(result)>3500 or "<" in result or ">" in result:
        raise ValueError("Credits need manual review before use")
    return result


def acquire_pair(text, broll_dir):
    root = Path(broll_dir).parent
    broll_dir = Path(broll_dir)
    root.mkdir(parents=True,exist_ok=True)
    broll_dir.mkdir(exist_ok=True)
    deadline = time.monotonic()+180
    drive = DriveMedia.from_environment()
    inventory = drive.inventory()
    used_sources = {(i.get("appProperties") or {}).get("provenance_id") for i in inventory}
    used_sources.add("commons-sha1-f731168d29e287072ba2a5dded194b072fe79d2e")
    used_hashes = {i.get("sha256Checksum") for i in inventory}
    used_hashes.update(file_digest(p) for p in broll_dir.glob("*.mp4"))
    from .cinematic import _probe_broll_asset
    prepared = []
    attempts = 0
    key=os.environ.get("PEXELS_API_KEY","").strip()
    if key:
        from .pexels_media import candidates as stock_candidates
        # Give each configured provider a bounded share, using the same acquisition code.
        streams=chain(islice(stock_candidates(text,search_queries(text),key,
                                             min(deadline,time.monotonic()+75)),4),
                      candidates(text,deadline))
    else:
        logger.info("Pexels key not configured; Commons-only discovery")
        streams=candidates(text,deadline)
    source_hashes=set()
    for record in streams:
        stock=record.get("provider")=="pexels"
        identity=record["source_id"] if stock else "commons-sha1-"+record["source_sha1"]
        if identity in used_sources:
            continue
        attempts += 1
        if attempts > 8 or time.monotonic() >= deadline:
            break
        source = root/(identity+".source")
        target = root/(identity+".mp4")
        try:
            host=urlparse(record["url"]).hostname
            if stock:
                from .pexels_media import DOWNLOAD_HOSTS
                if host not in DOWNLOAD_HOSTS:
                    raise ValueError("Unexpected Pexels CDN")
                payload=get_bytes(record["url"],host,MAX_SOURCE,deadline)
                record["source_sha1"]=hashlib.sha1(payload).hexdigest()
                record["size"]=len(payload)
                record["source_hash_basis"]="locally_computed_not_provider_checksum"
            else:
                payload=get_bytes(record["url"],"upload.wikimedia.org",record["size"],deadline)
                if len(payload)!=record["size"] or hashlib.sha1(payload).hexdigest()!=record["source_sha1"]:
                    raise ValueError("Source integrity mismatch")
                record["source_hash_basis"]="provider_checksum_verified"
            if record["source_sha1"] in source_hashes or "commons-sha1-"+record["source_sha1"] in used_sources:
                # A Commons candidate itself has already passed the identity check above.
                raise ValueError("Source bytes already acquired")
            source_hashes.add(record["source_sha1"])
            if stock:
                record.pop("url",None)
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
            if os.environ.get("NICHE_CONTEXT_VISUALS") == "1":
                from .visual_review import samples, free_frame_review, ReviewUnavailable
                record["visual_review"]=free_frame_review(samples(target,duration),text,deadline=deadline)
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
            if os.environ.get("NICHE_CONTEXT_VISUALS") == "1":
                from .visual_review import ReviewUnavailable
                if isinstance(exc,ReviewUnavailable):
                    raise ValueError("Free visual review unavailable; stop acquisition without bypass") from None
        finally:
            source.unlink(missing_ok=True)
        if len(prepared)==2:
            break
    if len(prepared)!=2:
        raise ValueError("Two relevant commercially adaptable licence-screened sources not found within search budget")
    credits = attribution_text([r for _,_,r in prepared])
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
    (root/"credits.txt").write_text(credits,encoding="utf-8")
    logger.info("Two distinct new media derivatives uploaded and verified; rights review pending")
    return records
