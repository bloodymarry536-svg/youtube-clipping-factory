"""Fail-closed media and narration quality gates."""
from __future__ import annotations
import hashlib,io,re,subprocess
from pathlib import Path
from urllib.parse import urlparse
_BLOCKED=("news.google.com","lh3.googleusercontent.com")
def reject_google_news_image_url(url):
 h=(urlparse(str(url or "")).hostname or "").lower().rstrip(".")
 return any(h==x or h.endswith("."+x) for x in _BLOCKED)
def inspect_image_bytes(data,source_url=""):
 if reject_google_news_image_url(source_url):return {"ok":False,"reason":"blocked Google News image host"}
 try:
  from PIL import Image
  import numpy as np
  im=Image.open(io.BytesIO(data)).convert("RGB");im.thumbnail((256,256));p=np.asarray(im,dtype=np.uint8)
  var=float(p.mean(axis=2).astype("float32").var());bins=(p//32).reshape(-1,3);_,counts=np.unique(bins,axis=0,return_counts=True)
  unique=len(counts);dominant=float(counts.max()/counts.sum());blue=(p[:,:,2]>p[:,:,0]*1.25)&(p[:,:,2]>p[:,:,1]*1.10)&(p[:,:,2]>90)
  if var<150:return {"ok":False,"reason":f"low spatial variance ({var:.1f})"}
  if unique<=12 and dominant>.34:return {"ok":False,"reason":"flat icon histogram"}
  if float(blue.mean())>.28 and unique<48:return {"ok":False,"reason":"primary-blue logo histogram"}
  return {"ok":True,"variance":var,"unique_colors":unique}
 except Exception as e:return {"ok":False,"reason":f"image decode failure: {type(e).__name__}"}
def assert_distinct_static_images(paths):
 seen={}
 for raw in paths:
  p=Path(raw)
  if not p.is_file():raise ValueError(f"visual asset missing: {p}")
  h=hashlib.sha256(p.read_bytes()).hexdigest()
  if h in seen:raise ValueError(f"static image reused across shots: {p} duplicates {seen[h]}")
  seen[h]=p
def validate_story_script(text):
 value=re.sub(r"\s+"," ",str(text or "")).strip()
 if re.search(r"your next escape may depend on|the reveal loops to|the source detail about|could\s+\w+\s+matter more than|\{\s*(?:subject|object)\s*\}|alone\s+could",value,re.I):
  raise ValueError("script contains a rejected headline-fragment/fallback phrase")
 parts=[x.strip() for x in re.split(r"(?<=[.!?])\s+",value) if x.strip()]
 if len(parts)!=4:raise ValueError(f"script must contain four complete sentences; got {len(parts)}")
 return parts
def validate_video_pixels(path,ffmpeg="ffmpeg"):
 cmd=[ffmpeg,"-nostdin","-hide_banner","-loglevel","error","-i",str(path),"-vf","fps=1,scale=160:284:flags=area,format=rgb24","-frames:v","8","-f","rawvideo","pipe:1"]
 raw=subprocess.run(cmd,check=True,capture_output=True,timeout=45).stdout
 import numpy as np
 size=160*284*3;frames=[np.frombuffer(raw[i:i+size],dtype=np.uint8).reshape(284,160,3) for i in range(0,len(raw)-size+1,size)]
 if len(frames)<3:raise ValueError("pixel gate decoded fewer than three frames")
 hashes=[hashlib.sha256(x.tobytes()).hexdigest() for x in frames]
 if len(set(hashes))<3:raise ValueError("pixel gate detected repeated frames")
 variances=[float(x.astype("float32").var()) for x in frames]
 if min(variances)<120:raise ValueError("pixel gate detected flat/blank frame")
 return {"sampled_frames":len(frames),"unique_frames":len(set(hashes)),"minimum_pixel_variance":round(min(variances),2)}



def validate_video_visual_complexity(path, ffmpeg="ffmpeg"):
    """Reject blank/flat plates using edge density, regional color variance and scene diversity."""
    command=[ffmpeg,"-nostdin","-hide_banner","-loglevel","error","-i",str(path),
             "-vf","fps=2,scale=192:342:flags=area,format=rgb24","-frames:v","16",
             "-f","rawvideo","pipe:1"]
    raw=subprocess.run(command,check=True,capture_output=True,timeout=60).stdout
    import numpy as np
    frame_size=192*342*3
    frames=[np.frombuffer(raw[i:i+frame_size],dtype=np.uint8).reshape(342,192,3)
            for i in range(0,len(raw)-frame_size+1,frame_size)]
    if len(frames)<5:
        raise ValueError("visual complexity gate decoded fewer than five scene samples")
    edge_scores=[]; region_scores=[]; signatures=[]
    for frame in frames:
        gray=frame.astype("float32").mean(axis=2)
        edges=(np.abs(np.diff(gray,axis=0))>18).mean()*.5+(np.abs(np.diff(gray,axis=1))>18).mean()*.5
        edge_scores.append(float(edges))
        means=[]
        for y0,y1 in ((0,171),(171,342)):
            for x0,x1 in ((0,96),(96,192)):
                region=frame[y0:y1,x0:x1,:].astype("float32")
                means.append(region.mean(axis=(0,1)))
        region_scores.append(float(np.asarray(means).var()))
        signatures.append(tuple(np.asarray(frame.mean(axis=(0,1)),dtype=np.uint8).tolist()))
    min_edge=min(edge_scores)
    min_region=min(region_scores)
    distinct=len(set(signatures))
    if min_edge<0.012:
        raise ValueError(f"visual complexity gate detected insufficient edge density ({min_edge:.4f})")
    if min_region<180:
        raise ValueError(f"visual complexity gate detected insufficient multi-region color variance ({min_region:.1f})")
    if distinct<5:
        raise ValueError(f"visual complexity gate detected fewer than five distinct scene signatures ({distinct})")
    return {"sampled_frames":len(frames),"distinct_scene_signatures":distinct,
            "minimum_edge_density":round(min_edge,4),
            "minimum_region_color_variance":round(min_region,1)}
