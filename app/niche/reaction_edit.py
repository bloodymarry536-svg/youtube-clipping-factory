"""Original vector reaction animations; no third-party GIF downloads."""
import json
import math
import re
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw
from .emotional_media import Asset, Decision
from .emotional_compositor import composite, digest

CUES = {
    "celebration": r"\b(?:won|wins|winning|finished|completed|achievement|victory|success|record)\b",
    "shock": r"\b(?:crash|crashed|shocking|surprise|unexpected|explosion|impossible)\b",
    "focus": r"\b(?:chase|escape|escaped|race|racing|driving|steal|stolen|heist)\b",
    "curiosity": r"\b(?:secret|hidden|discover|discovered|rare|question|wonder)\b",
}

def make_reaction(path, emotion):
    frames=[]
    for i in range(24):
        frame=Image.new("RGBA",(256,256),(0,0,0,0))
        d=ImageDraw.Draw(frame)
        pulse=0.86+0.12*math.sin(i*math.pi/12)
        def xy(x,y):
            return (round(128+(x-128)*pulse),round(128+(y-128)*pulse))
        def line(points, fill, width):
            d.line([xy(*p) for p in points],fill=fill,width=width,joint="curve")
        gold=(255,212,55,255); white=(255,255,255,255); dark=(20,28,44,255)
        if emotion=="celebration":
            for j in range(8):
                angle=j*math.pi/4+i*.035
                line([(128+70*math.cos(angle),128+70*math.sin(angle)),
                      (128+108*math.cos(angle),128+108*math.sin(angle))],gold,8)
            d.ellipse([xy(53,53),xy(203,203)],fill=dark,outline=gold,width=6)
            line([(83,130),(116,164),(176,91)],white,16)
        elif emotion=="focus":
            d.ellipse([xy(42,42),xy(214,214)],outline=(50,220,255,255),width=10)
            for j in range(4):
                angle=j*math.pi/2+i*.06
                line([(128+53*math.cos(angle),128+53*math.sin(angle)),
                      (128+108*math.cos(angle),128+108*math.sin(angle))],white,8)
            d.ellipse([xy(116,116),xy(140,140)],fill=gold)
        elif emotion=="shock":
            points=[(128,20),(150,91),(224,64),(180,128),(236,184),(158,170),(128,236),(99,170),(20,184),(76,128),(32,64),(106,91)]
            d.polygon([xy(*p) for p in points],fill=gold,outline=dark,width=5)
            line([(128,77),(128,137)],dark,18)
            d.ellipse([xy(117,155),xy(139,177)],fill=dark)
        else:
            d.ellipse([xy(57,40),xy(180,163)],outline=white,width=15)
            line([(165,150),(216,211)],gold,20)
        frames.append(frame)
    frames[0].save(path,save_all=True,append_images=frames[1:],duration=60,loop=0,disposal=2)

def apply_reactions(background, shots, words, directory):
    """Overlay only cue-matched moments with clear spacing, never authentic clips."""
    directory=Path(directory)
    directory.mkdir(parents=True,exist_ok=True)
    source=Path(background)
    duration=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(source)],timeout=15))
    report=[]
    used=set()
    for shot in shots:
        if shot.get("external_source") or shot.get("authentic_event"):
            continue
        start=float(shot.get("timeline_start",0))
        end=start+float(shot.get("duration",0))
        if end-start<1.5: continue
        text=" ".join(str(w.get("word","")) for w in words if start<=float(w.get("start",0))<end)
        emotion=next((key for key,pattern in CUES.items() if key not in used and re.search(pattern,text,re.I)),None)
        if not emotion or (report and start-report[-1]["start"]<4): continue
        at=start+0.1
        if at+1.4>min(end,duration): continue
        gif=directory/(emotion+".gif")
        make_reaction(gif,emotion)
        target=directory/("reaction-%02d.mp4"%len(report))
        base=Asset("local-illustrative-background",digest(source),"video",1.0,True,"existing rights-cleared local cinematic render",duration=duration)
        overlay=Asset(emotion,digest(gif),"gif",1.0,True,"original procedural vector animation",emotion=emotion,duration=1.44)
        composite(Decision(base,overlay,"illustrative_background_with_reaction",0.15,1.4),source,gif,target,start=at,position="left" if len(report)%2==0 else "right")
        source=target
        used.add(emotion)
        report.append({"emotion":emotion,"start":at,"seconds":1.4,"area_max":0.15,"sha256":digest(gif),"origin":"original_procedural_gif"})
        if len(report)>=2: break
    return source,report
