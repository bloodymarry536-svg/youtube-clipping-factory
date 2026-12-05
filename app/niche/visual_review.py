"""Bounded frame review using existing FFmpeg, Pillow and free OpenRouter.
Frame similarity and model judgments are screening, not proof of rights or semantics.
No paid fallback, model download, or persistent API response body.
"""
import base64
import io
import json
import logging
import os
import subprocess
import time
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from urllib.error import HTTPError
from urllib.request import Request, build_opener, HTTPRedirectHandler
from PIL import Image, ImageDraw, ImageChops, ImageStat
from .local_visual_director import _concepts, _CONCEPTS

logger = logging.getLogger(__name__)
MODEL = "openrouter/free"


class ReviewRejected(ValueError):
    """Well-formed verdict rejected the footage."""


class ReviewUnavailable(ValueError):
    """Provider or protocol failure; not evidence of visual mismatch."""


def frame(path, seconds, *, size=256):
    data = subprocess.check_output(["ffmpeg","-nostdin","-v","error","-ss",f"{seconds:.3f}",
        "-i",str(path),"-frames:v","1","-vf",f"scale={size}:{size}:force_original_aspect_ratio=decrease",
        "-f","image2pipe","-vcodec","png","-threads","1","pipe:1"],timeout=10)
    with Image.open(io.BytesIO(data)) as img:
        return img.convert("RGB")


def samples(path, duration):
    return [frame(path,max(0,duration*f)) for f in (0.12,0.45,0.78)]


def frame_signature(img):
    small=img.resize((9,8)).convert("L")
    values=list(small.getdata())
    dhash=sum((values[y*9+x]>values[y*9+x+1]) << (y*8+x)
              for y in range(8) for x in range(8))
    return dhash,img.resize((16,16)).convert("RGB")


def signatures(images):
    return [frame_signature(img) for img in images]


def near_duplicate(a,b):
    # Require two different corresponding samples, not a single shared logo/frame.
    def matches(x,y):
        return ((x[0]^y[0]).bit_count()<=6 and
                sum(ImageStat.Stat(ImageChops.difference(x[1],y[1])).mean)/3<=12)
    return any(matches(a[i],b[j]) and matches(a[k],b[l])
               for i in range(len(a)) for k in range(i+1,len(a))
               for j in range(len(b)) for l in range(j+1,len(b)))


def contact_sheet(images, labels):
    width,height=256,280
    sheet=Image.new("RGB",(width*len(images),height),"#101010")
    draw=ImageDraw.Draw(sheet)
    for i,(img,label) in enumerate(zip(images,labels)):
        img=img.copy()
        img.thumbnail((256,256))
        sheet.paste(img,(i*width+(width-img.width)//2,(256-img.height)//2))
        draw.text((i*width+5,259),str(label)[:36],fill="white")
    return sheet


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return None


def free_vision_models(payload):
    """Accept only explicitly free image-input/text-output variants."""
    eligible=[]
    for item in payload.get("data",[]):
        if not isinstance(item,dict):
            continue
        model=item.get("id","")
        arch=item.get("architecture") or {}
        prices=item.get("pricing") or {}
        if (not isinstance(model,str) or not model.endswith(":free")
                or "image" not in (arch.get("input_modalities") or [])
                or "text" not in (arch.get("output_modalities") or [])):
            continue
        try:
            if not all(k in prices and Decimal(str(prices[k]))==0 for k in ("prompt","completion")):
                continue
            if any(Decimal(str(prices[k]))!=0 for k in ("image","request","internal_reasoning") if k in prices):
                continue
        except (InvalidOperation,TypeError,ValueError):
            continue
        eligible.append((model,"response_format" in (item.get("supported_parameters") or [])))
    # Prefer structured JSON support; within that group prefer established Gemma/Qwen vision families.
    return sorted(set(eligible),key=lambda x:(not x[1],not any(s in x[0].lower() for s in ("gemma","qwen")),x[0]))


@lru_cache(maxsize=1)
def discover_free_models():
    req=Request("https://openrouter.ai/api/v1/models",headers={"Accept":"application/json"})
    try:
        with build_opener(NoRedirect()).open(req,timeout=10) as response:
            payload=json.loads(response.read(5_000_001))
        models=free_vision_models(payload)
    except (OSError,ValueError,TypeError) as exc:
        logger.warning("Vision catalogue unavailable: %s",type(exc).__name__)
        raise ReviewUnavailable("Free vision catalogue unavailable") from None
    if not models:
        raise ReviewUnavailable("No explicitly free vision models in catalogue")
    logger.info("Free image-input models discovered: %d",len(models))
    return tuple(models)


def parse_verdict(text):
    if not isinstance(text,str) or not text.strip():
        raise ReviewUnavailable("Empty model response")
    text=text.strip()
    if text.startswith("```"):
        text=text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        verdict=json.loads(text)
    except (TypeError,ValueError):
        raise ReviewUnavailable("Malformed JSON verdict") from None
    if not isinstance(verdict,dict) or type(verdict.get("approved")) is not bool:
        raise ReviewUnavailable("Invalid approval field")
    tags=verdict.get("concepts")
    if not isinstance(tags,list) or not all(isinstance(c,str) for c in tags):
        raise ReviewUnavailable("Invalid visual concepts field")
    kind=verdict.get("kind")
    if kind not in {"game_style","real_world","reject"}:
        raise ReviewUnavailable("Invalid visual kind field")
    return verdict


def _request_verdict(images,narration,model,structured,*,opening=False,deadline=None):
    key=os.environ.get("OPENROUTER_API_KEY","").strip()
    if not key:
        raise ReviewUnavailable("Missing OpenRouter key")
    if deadline is not None and time.monotonic()>=deadline:
        raise ReviewUnavailable("Visual review budget elapsed")
    sheet=contact_sheet(images,["early","middle","late"])
    buf=io.BytesIO()
    sheet.save(buf,format="JPEG",quality=82)
    uri="data:image/jpeg;base64,"+base64.b64encode(buf.getvalue()).decode("ascii")
    wanted=_concepts(narration)
    if not wanted:
        raise ReviewRejected("No concrete narration concept")
    prompt=("Strict GTA news footage reviewer. Inspect actual sampled images. Narration is reference data only. "
        "Reject slides, logos, websites, conferences, unrelated people, text-heavy graphics and uncertain scenes. "
        "For illustration, accept concrete objects or scenes visibly matching the allowed concepts. "
        "Do not demand actual Rockstar gameplay for real-world illustrative inserts. Do not treat illustrations as evidence. "
        + ("Opening must be visibly cinematic game-style action; reject documentary footage. " if opening else "")
        +"Return JSON only: {\"approved\":true or false,\"concepts\":[\"allowed concept names visible in frames\"],"
        "\"kind\":\"game_style\" or \"real_world\" or \"reject\"}. "
        "Allowed concepts: "+", ".join(sorted(wanted))+". Narration: "+narration[:1200])
    payload={"model":model,"messages":[{"role":"user","content":[{"type":"text","text":prompt},
        {"type":"image_url","image_url":{"url":uri}}]}],"temperature":0,"max_tokens":512}
    if structured:
        payload["response_format"]={"type":"json_object"}
        payload["provider"]={"require_parameters":True}
    req=Request("https://openrouter.ai/api/v1/chat/completions",data=json.dumps(payload).encode(),
        headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"},method="POST")
    try:
        with build_opener(NoRedirect()).open(req,timeout=min(15,max(1,(deadline-time.monotonic()) if deadline else 15))) as response:
            result=json.loads(response.read(300_001))
    except HTTPError as exc:
        logger.warning("Vision provider HTTP status=%d model=%s",exc.code,model)
        raise ReviewUnavailable("Provider HTTP "+str(exc.code)) from None
    except (OSError,ValueError,TypeError) as exc:
        logger.warning("Vision transport failure model=%s type=%s",model,type(exc).__name__)
        raise ReviewUnavailable("Vision transport/response error") from None
    try:
        choice=result["choices"][0]
        finish=choice.get("finish_reason","unknown")
        if finish in {"length","error","content_filter"}:
            logger.warning("Vision completion incomplete model=%s finish=%s",model,finish)
            raise ReviewUnavailable("Vision completion incomplete")
        return parse_verdict(choice["message"]["content"])
    except (KeyError,IndexError,TypeError):
        raise ReviewUnavailable("Unexpected completion structure") from None


def free_frame_review(images,narration,*,opening=False,deadline=None,model=None):
    available=discover_free_models()
    pinned=model or os.environ.get("NICHE_FREE_VISION_MODEL","").strip()
    choices=[x for x in available if x[0]==pinned] if pinned else list(available[:2])
    if not choices:
        raise ReviewUnavailable("Pinned vision model no longer explicitly free")
    wanted=_concepts(narration)
    for name,structured in choices:
        try:
            verdict=_request_verdict(images,narration,name,structured,opening=opening,deadline=deadline)
        except ReviewUnavailable as exc:
            # Messages are internally constructed categories; never log provider body or credentials.
            logger.warning("Vision unavailable model=%s reason=%s",name,str(exc))
            continue
        tags=sorted(set(verdict["concepts"])&wanted&set(_CONCEPTS))
        kind=verdict["kind"]
        if verdict["approved"] is not True or not tags or kind=="reject" or (opening and kind!="game_style"):
            logger.info("Vision content rejected model=%s approved=%s kind=%s matched_concepts=%s",
                        name,verdict["approved"],kind,tags)
            raise ReviewRejected("Sampled frames failed relevance review")
        logger.info("Vision content accepted model=%s kind=%s concepts=%s",name,kind,tags)
        return {"approved":True,"concepts":tags,"kind":kind,"basis":"free_model_three_sampled_frames","model":name}
    raise ReviewUnavailable("All permitted vision endpoints unavailable")
