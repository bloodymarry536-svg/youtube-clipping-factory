"""Experimental portrait geometry and crop planning; no network or model calls."""
from dataclasses import dataclass
from math import isfinite

@dataclass(frozen=True)
class Crop:
    width: int
    height: int
    x: int
    y: int

def portrait_crop(width: int, height: int, focus=(0.5, 0.5), anchor=(0.5, 0.5)) -> Crop:
    """Largest exact 9:16 even-pixel crop, with normalized subject and target anchors."""
    if width < 18 or height < 32:
        raise ValueError("Source too small")
    if any(not isfinite(v) or not 0 <= v <= 1 for v in (*focus, *anchor)):
        raise ValueError("Invalid normalized coordinates")
    k = min(width // 18, height // 32)
    w, h = 18*k, 32*k
    x = max(0, min(width-w, round((focus[0]*width-anchor[0]*w)/2)*2))
    y = max(0, min(height-h, round((focus[1]*height-anchor[1]*h)/2)*2))
    return Crop(w,h,x//2*2,y//2*2)

def crop_filter(crop: Crop) -> str:
    """Aspect-preserving full-screen output; no padding or stabilization."""
    return f"crop={crop.width}:{crop.height}:{crop.x}:{crop.y},scale=1080:1920:flags=lanczos,setsar=1"

def subject_fits(crop: Crop, box: tuple[float,float,float,float]) -> bool:
    """Check a supplied subject bounding box in source pixel coordinates."""
    x1,y1,x2,y2=box
    return (all(isfinite(v) for v in box) and
            crop.x <= x1 < x2 <= crop.x+crop.width and
            crop.y <= y1 < y2 <= crop.y+crop.height)

def plan_static_portrait(width, height, boxes):
    """Conservative static crop for reviewed subject boxes across a shot.
    Reject when a stable crop cannot contain the supplied motion envelope.
    Does not detect subjects; caller must supply verified boxes.
    """
    boxes=list(boxes)
    if not boxes or any(not (len(b)==4 and all(isfinite(v) for v in b)
        and 0 <= b[0] < b[2] <= width and 0 <= b[1] < b[3] <= height) for b in boxes):
        raise ValueError("Missing or invalid subject evidence")
    envelope=(min(b[0] for b in boxes),min(b[1] for b in boxes),
              max(b[2] for b in boxes),max(b[3] for b in boxes))
    focus=((envelope[0]+envelope[2])/(2*width),(envelope[1]+envelope[3])/(2*height))
    crop=portrait_crop(width,height,focus)
    if not subject_fits(crop,envelope):
        raise ValueError("Static crop cannot retain subject; tracking or replacement required")
    return crop
