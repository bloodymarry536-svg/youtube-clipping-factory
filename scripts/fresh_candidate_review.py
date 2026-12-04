"""Bounded candidate staging: no publishing, Drive writes, or AI calls."""
import hashlib
import json
import logging
import subprocess
import time
from pathlib import Path
from urllib.parse import urlencode
from app.drive_media import DriveMedia, MAX_BYTES
from app.niche.fresh_media import API, MAX_SOURCE, get_bytes, screen_license, source_identity
from app.niche.checkpoints import file_digest
from app.niche.broll_catalogue import build_catalogue, probe_clip

# Curated initial illustrative road/city test; not authentic GTA footage.
TITLES=("File:City Timelapse - Free video.webm",
        "File:Fence Traffic Time Lapse - (Free to Use HD Stock Video Footage).webm",
        "File:Traffic on bridge at night.webm")
LOG=logging.getLogger(__name__)


def discover(titles,deadline):
    params={"action":"query","format":"json","titles":"|".join(titles),
            "prop":"imageinfo","iiprop":"url|size|sha1|mime|extmetadata",
            "iiextmetadatafilter":"LicenseShortName|LicenseUrl|Artist|Attribution|Credit|CopyrightNotice|Restrictions",
            "iilimit":1}
    result=json.loads(get_bytes(API+"?"+urlencode(params),"commons.wikimedia.org",3_000_000,deadline))
    if "error" in result:
        raise ValueError("Commons metadata request failed")
    for page in result.get("query",{}).get("pages",{}).values():
        if page.get("title") not in titles:
            continue
        info=(page.get("imageinfo") or [{}])[0]
        licence=screen_license(info.get("extmetadata",{}))
        if not licence or info.get("mime") not in {"video/webm","video/ogg","video/mp4"}:
            continue
        if not 0<int(info.get("size",0))<=MAX_SOURCE:
            continue
        yield {**licence,"title":page["title"],"page":f'https://commons.wikimedia.org/?curid={int(page["pageid"])}',
               "url":info["url"],"size":int(info["size"]),"source_sha1":source_identity(info["sha1"])}


def stage(output,used_sources,used_hashes,titles=TITLES):
    root=Path(output)
    pool=root/"clips"
    pool.mkdir(parents=True,exist_ok=True)
    if any(pool.iterdir()):
        raise ValueError("Expected empty review pool")
    deadline=time.monotonic()+150
    records=[]
    rejected=[]
    seen=set(used_sources)
    try:
        for r in discover(titles,deadline):
            identity="commons-sha1-"+r["source_sha1"]
            if identity in seen:
                rejected.append({"title":r["title"],"reason":"previously_acquired"})
                continue
            seen.add(identity)
            original=root/(r["source_sha1"]+".source")
            target=pool/(r["source_sha1"]+".mp4")
            try:
                data=get_bytes(r["url"],"upload.wikimedia.org",r["size"],deadline)
                if len(data)!=r["size"] or hashlib.sha1(data).hexdigest()!=r["source_sha1"]:
                    raise ValueError("Source checksum mismatch")
                original.write_bytes(data)
                subprocess.run(["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-y",
                    "-i",str(original),"-t","6","-an","-vf",
                    "scale=540:960:force_original_aspect_ratio=decrease:force_divisible_by=2,fps=30",
                    "-c:v","libx264","-pix_fmt","yuv420p","-crf","25","-threads","2",str(target)],
                    check=True,timeout=30,capture_output=True)
                props=probe_clip(target)
                digest=file_digest(target)
                if props["duration_s"]<2.85 or not 0<target.stat().st_size<=MAX_BYTES or digest in used_hashes:
                    raise ValueError("Derivative fails duration/size/uniqueness")
                used_hashes.add(digest)
                records.append({**r,"asset":target.name,"provenance_id":identity,
                                "derivative_sha256":digest,"duration_s":props["duration_s"],
                                "changes":"up to 6s excerpt, silent, scaled, 30fps",
                                "source_checksum_verified":True,"status":"pending_visual_and_rights_review",
                                "fresh_counted":False,"uploaded_this_run":False})
            except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as exc:
                rejected.append({"title":r["title"],"reason":type(exc).__name__})
                target.unlink(missing_ok=True)
            finally:
                original.unlink(missing_ok=True)
        if records:
            catalogue=build_catalogue(pool,root/"review")
            if catalogue["rejected"]:
                raise ValueError("Review sample generation failed")
            # Candidate bytes are not approved simply because a preview exists.
    finally:
        (root/"candidates.json").write_text(json.dumps({"schema":1,"mode":"review_only",
            "concept":"illustrative road traffic and night city scenery",
            "approved_count":0,"fresh_count":0,"candidates":records,"rejected":rejected},indent=2),encoding="utf-8")
    print("Staged candidate clips:",len(records))
    print("Approved fresh footage: 0; requires actual review")
    if len(records)<2:
        raise ValueError("Fewer than two new candidates available")
    return records


def main():
    logging.basicConfig(level=logging.INFO)
    inventory=DriveMedia.from_environment().inventory()
    used={(i.get("appProperties") or {}).get("provenance_id") for i in inventory}
    hashes={i.get("sha256Checksum") for i in inventory}
    # Permanent historical exclusions even if storage contents change.
    registry=json.loads(Path("docs/drive-media-review.json").read_text())
    used.update(r["provenance_id"] for r in registry["entries"])
    hashes.update(r["sha256"] for r in registry["entries"])
    hashes.update(file_digest(p) for p in Path("assets/broll").glob("*.mp4"))
    stage("out/fresh-candidate-review",used,hashes)


if __name__=="__main__":
    main()
