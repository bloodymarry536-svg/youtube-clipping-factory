"""Cheap live vision control before heavy renderer setup. No stock downloads."""
import json
import logging
import os
import subprocess
import time
from pathlib import Path
from PIL import Image, ImageDraw
from app.niche.visual_review import (
    discover_free_models, samples, free_frame_review, ReviewRejected, ReviewUnavailable
)


def main():
    logging.basicConfig(level=logging.INFO)
    root=Path("out/experimental-media")
    root.mkdir(parents=True,exist_ok=True)
    report={"status":"failed","attempts":[]}
    try:
        candidates=sorted((root/"broll").glob("Muscle_car_drifting*.mp4"))
        if not candidates:
            raise ValueError("Existing car control clip missing")
        clip=candidates[0]
        duration=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration",
            "-of","default=noprint_wrappers=1:nokey=1",str(clip)],text=True,timeout=10))
        positive=samples(clip,duration)
        # Synthetic negative: no external rights uncertainty, clearly a text-heavy slide.
        bad=Image.new("RGB",(256,256),"white")
        draw=ImageDraw.Draw(bad)
        for y in range(20,240,20):
            draw.text((10,y),"WIKIPEDIA PRESENTATION",fill="black")
        narration="Cars driving and drifting on a road."
        deadline=time.monotonic()+75
        for model,_ in discover_free_models()[:2]:
            row={"model":model,"positive":"not_run","negative":"not_run"}
            report["attempts"].append(row)
            try:
                verdict=free_frame_review(positive,narration,model=model,deadline=deadline)
                row["positive"]="accepted"
                row["positive_kind"]=verdict["kind"]
                try:
                    free_frame_review([bad]*3,narration,model=model,deadline=deadline)
                    row["negative"]="incorrectly_accepted"
                    continue
                except ReviewRejected:
                    row["negative"]="rejected"
                report.update(status="passed",model=model,control_clip=clip.name)
                if os.environ.get("GITHUB_ENV"):
                    with open(os.environ["GITHUB_ENV"],"a",encoding="utf-8") as env:
                        env.write("NICHE_FREE_VISION_MODEL="+model+"\n")
                print("Vision preflight passed:",model)
                return
            except ReviewRejected:
                row["positive"]="rejected"
            except ReviewUnavailable:
                row["provider"]="unavailable"
        raise ValueError("No free vision model passed both live controls")
    finally:
        (root/"vision-preflight.json").write_text(json.dumps(report,indent=2),encoding="utf-8")


if __name__=="__main__":
    main()
