"""Offline inventory and review pack for existing repository footage.

Measured properties and filename hints are deliberately separate from reviewed
visual descriptions. A catalogue entry never grants publication or rights approval.
"""
import json
import math
import subprocess
from itertools import combinations
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageStat
from .checkpoints import file_digest
from .local_visual_director import _concepts
from .visual_review import samples, signatures, near_duplicate, contact_sheet

SCHEMA=1


def probe_clip(path):
    payload=json.loads(subprocess.check_output(
        ["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(path)],
        timeout=15,text=True))
    stream=next((s for s in payload["streams"] if s.get("codec_type")=="video"),None)
    if stream is None:
        raise ValueError("No video stream")
    duration=float(payload["format"]["duration"])
    if not math.isfinite(duration) or duration<=0.5:
        raise ValueError("Invalid video duration")
    return {"duration_s":round(duration,6),"width":int(stream["width"]),
            "height":int(stream["height"]),"codec":stream.get("codec_name"),
            "has_audio":any(s.get("codec_type")=="audio" for s in payload["streams"])}


def measured_features(images):
    gray=[img.resize((32,32)).convert("L") for img in images]
    luminance=sum(ImageStat.Stat(img).mean[0] for img in gray)/len(gray)
    changes=[ImageStat.Stat(ImageChops.difference(a,b)).mean[0]
             for a,b in zip(gray,gray[1:])]
    # Sparse frame change is not optical flow, subject recognition or action timing.
    return {"mean_sample_luminance":round(luminance,2),
            "mean_sample_difference":round(sum(changes)/max(1,len(changes)),2)}


def build_catalogue(source,output):
    source,output=Path(source),Path(output)
    output.mkdir(parents=True,exist_ok=True)
    clips=sorted(p for p in source.glob("*.mp4") if p.is_file() and not p.is_symlink())
    if not clips:
        raise ValueError("No local MP4 clips")
    entries=[]
    sigs={}
    sheets=[]
    rejected=[]
    for path in clips:
        digest=file_digest(path)
        try:
            props=probe_clip(path)
            images=samples(path,props["duration_s"])
            sig=signatures(images)
            sigs[path.name]=sig
            row={"asset":path.name,"sha256":digest,"bytes":path.stat().st_size,
                 **props,**measured_features(images),
                 "filename_concepts":sorted(_concepts(path.stem)),
                 "sample_times_s":[round(props["duration_s"]*f,3) for f in (.12,.45,.78)],
                 "sample_dhashes":[f"{s[0]:016x}" for s in sig],
                 "visual_review":{"status":"pending","concepts":[],"description":None,
                                  "opening_approved":False},
                 "rights_status":"repository_declared_not_independently_verified"}
            entries.append(row)
            sheets.append((row,contact_sheet(images,["early","middle","late"])))
        except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as exc:
            rejected.append({"asset":path.name,"sha256":digest,"error_type":type(exc).__name__})
    if not entries:
        raise ValueError("All local clips failed inspection")
    pairs=[{"a":a["asset"],"b":b["asset"],
            "basis":"identical_bytes" if a["sha256"]==b["sha256"] else "sampled_frame_similarity"}
           for a,b in combinations(entries,2)
           if a["sha256"]==b["sha256"] or near_duplicate(sigs[a["asset"]],sigs[b["asset"]])]
    payload={"schema":SCHEMA,"basis":"local_sampled_frames_and_ffprobe",
             "semantic_review_complete":False,"entries":entries,
             "possible_duplicates":pairs,"rejected":rejected}
    (output/"catalogue.json").write_text(json.dumps(payload,indent=2,ensure_ascii=False),encoding="utf-8")
    # Review pages small enough for mobile; full names and hashes remain in JSON.
    for offset in range(0,len(sheets),5):
        group=sheets[offset:offset+5]
        page=Image.new("RGB",(768,310*len(group)), "#101010")
        draw=ImageDraw.Draw(page)
        for i,(row,sheet) in enumerate(group):
            y=i*310
            draw.text((6,y+5),f'{offset+i+1:02d} | {row["asset"][:85]}',fill="white")
            page.paste(sheet,(0,y+24))
        page.save(output/f"review-{offset//5+1:02d}.jpg",quality=87)
    template={"schema":SCHEMA,"instructions":"Human review only. Inspect frames/video before recording a description, approved concepts or opening eligibility. SHA256 must match source bytes. This is not rights clearance.",
              "reviews":[{"asset":r["asset"],"sha256":r["sha256"],"status":"pending",
                          "description":None,"concepts":[],"opening_approved":False}
                         for r in entries]}
    (output/"review-template.json").write_text(json.dumps(template,indent=2,ensure_ascii=False),encoding="utf-8")
    return payload


def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",default="assets/broll")
    parser.add_argument("--output",default="out/broll-catalogue")
    args=parser.parse_args()
    result=build_catalogue(args.source,args.output)
    print("Catalogue valid clips:",len(result["entries"]))
    print("Possible visual duplicate pairs:",len(result["possible_duplicates"]))
    print("Rejected files:",len(result["rejected"]))
    print("Semantic reviews: pending; no AI calls or publication")
    if result["rejected"]:
        raise SystemExit("One or more source clips require inspection")


if __name__=="__main__":
    main()
