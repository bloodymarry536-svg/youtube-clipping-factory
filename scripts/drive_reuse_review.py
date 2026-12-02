"""Read-only review pack for existing small project media. No uploads or deletion."""
import json
import re
import time
from pathlib import Path
from app.drive_media import DriveMedia, eligible_media, MAX_BYTES
from app.niche.broll_catalogue import build_catalogue

SOURCE=re.compile(r"(?:commons-sha1-[0-9a-f]{40}|pexels-[0-9]+)\Z")
MAX_FILES=8
MAX_TOTAL=40_000_000
REGISTRY=Path(__file__).resolve().parents[1]/"docs/drive-media-review.json"


def previously_excluded(items,registry=REGISTRY):
    payload=json.loads(Path(registry).read_text(encoding="utf-8"))
    if payload.get("schema")!=1:
        raise ValueError("Unsupported exclusion registry")
    known={(r["provenance_id"],r["sha256"]):r for r in payload["entries"] if r["status"]=="excluded"}
    result=[]
    for item in items:
        if not eligible_media(item):
            continue
        key=(item["appProperties"].get("provenance_id"),item["sha256Checksum"])
        if key in known:
            result.append({"sha256":key[1],"provenance_id":key[0],"reason":known[key]["reason"],"eligible_for_render":False,"uploaded_this_run":False})
    return result


def candidates(items):
    selected=[]
    seen=set()
    total=0
    for item in sorted(items,key=lambda i:(str(i.get("createdTime","")),str(i.get("id",""))),reverse=True):
        if not eligible_media(item):
            continue
        provenance=(item.get("appProperties") or {}).get("provenance_id","")
        if not isinstance(provenance,str) or not SOURCE.fullmatch(provenance):
            continue
        digest=item["sha256Checksum"]
        if not re.fullmatch(r"[0-9a-f]{64}",digest) or digest in seen:
            continue
        try:
            size=int(item["size"])
        except (KeyError,TypeError,ValueError):
            continue
        if not 0<size<=MAX_BYTES or total+size>MAX_TOTAL:
            continue
        selected.append(item)
        seen.add(digest)
        total+=size
        if len(selected)==MAX_FILES:
            break
    return selected


def review(drive,output):
    root=Path(output)
    root.mkdir(parents=True,exist_ok=True)
    pool=root/"clips"
    pool.mkdir(exist_ok=True)
    if any(pool.iterdir()):
        raise ValueError("Expected empty scratch clip directory")
    items=drive.inventory()
    excluded=previously_excluded(items)
    blocked={(r["provenance_id"],r["sha256"]) for r in excluded}
    selected=candidates([i for i in items if ((i.get("appProperties") or {}).get("provenance_id"),i.get("sha256Checksum")) not in blocked])
    report={"schema":1,"mode":"read_only","project_tagged_count":len(items),
            "selected_count":len(selected),"verified":[],"failed":[],
            "previously_excluded":excluded,
            "reuse_approved":False,"fresh_count":0}
    deadline=time.monotonic()+100
    try:
        for item in selected:
            if time.monotonic()>=deadline:
                report["budget_exhausted"]=True
                break
            digest=item["sha256Checksum"]
            provenance=item["appProperties"]["provenance_id"]
            try:
                data=drive.download_verified(item)
                name="stored_"+digest+".mp4"
                (pool/name).write_bytes(data)
                report["verified"].append({"asset":name,"sha256":digest,"bytes":len(data),
                    "provenance_id":provenance,"uploaded_this_run":False,
                    "license_review":"pending_original_source_record",
                    "visual_review":"pending","eligible_for_render":False})
            except (OSError,ValueError,KeyError,TypeError) as exc:
                report["failed"].append({"sha256":digest,"error_type":type(exc).__name__})
        if report["verified"]:
            catalogue=build_catalogue(pool,root/"review")
            report["sampled_count"]=len(catalogue["entries"])
            report["possible_duplicate_pairs"]=len(catalogue["possible_duplicates"])
            if catalogue["rejected"]:
                raise ValueError("Stored clip failed technical inspection")
    finally:
        (root/"drive-review.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print("Tagged project items:",len(items))
    print("Previously reviewed exclusions:",len(excluded))
    print("Eligible bounded candidates:",len(selected))
    print("Checksum verified existing clips:",len(report["verified"]))
    print("Sampled existing clips:",report.get("sampled_count",0))
    print("Fresh clips counted: 0; no upload, delete or publishing")
    if report["failed"] or len(report["verified"])!=len(selected):
        raise ValueError("Read-only Drive review incomplete")
    if not selected:
        print("No unreviewed eligible clips; review completed, no render reuse approved")
    return report


if __name__=="__main__":
    review(DriveMedia.from_environment(),"out/drive-reuse-review")
