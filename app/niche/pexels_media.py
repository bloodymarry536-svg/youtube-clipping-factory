"""Small adaptation of MoneyPrinterTurbo's Pexels material search.

Upstream: harry0703/MoneyPrinterTurbo app/services/material.py,
commit 7248b48f4ce89b1601f5aedc07b629792e0d5087 (MIT).
Copyright (c) 2024 Harry. See docs/third_party/MoneyPrinterTurbo-LICENSE.txt.
Only portrait rendition selection and source-record concepts reused.
No framework installation, no key rotation, no unauthenticated scraping.
"""
import json
import logging
import math
import re
import time
from urllib.parse import urlencode, urlsplit, urlunsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

from .local_visual_director import _concepts, is_illustrative_title

logger = logging.getLogger(__name__)
API = "https://api.pexels.com/v1/videos/search"
LICENSE = "https://www.pexels.com/legal-pages/license/"
DOWNLOAD_HOSTS = {"videos.pexels.com", "images.pexels.com"}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def public_url(value, hosts):
    if not isinstance(value,str):
        return None
    u=urlsplit(value)
    if u.scheme!="https" or u.netloc not in hosts or u.username or u.password:
        return None
    return urlunsplit((u.scheme,u.netloc,u.path,"",""))


def search_response(query, key, deadline):
    if time.monotonic()>=deadline:
        return []
    url=API+"?"+urlencode({"query":query,"orientation":"portrait","per_page":15})
    request=Request(url,headers={"Authorization":key,"User-Agent":"GTA-NEXT-media-integration/1.0"})
    # Never follow a redirect with Authorization.
    with build_opener(_NoRedirect()).open(request,timeout=min(15,max(1,deadline-time.monotonic()))) as response:
        data=response.read(1_000_001)
    if len(data)>1_000_000:
        raise ValueError("Pexels response too large")
    videos=json.loads(data).get("videos")
    if not isinstance(videos,list):
        raise ValueError("Unexpected Pexels response")
    return videos


def select_candidate(video, wanted):
    """Adapt upstream smallest-suitable-portrait policy to our 540px proxy."""
    if not isinstance(video,dict):
        return None
    duration=video.get("duration")
    if isinstance(duration,bool) or not isinstance(duration,(int,float)) or not math.isfinite(duration) or duration<3:
        return None
    asset_id=str(video.get("id",""))
    if not re.fullmatch(r"[0-9]{1,20}",asset_id):
        return None
    page=public_url(video.get("url"),{"www.pexels.com","pexels.com"})
    if not page:
        return None
    slug=urlsplit(page).path.strip("/").split("/")[-1]
    title=re.sub(r"-[0-9]+$","",slug).replace("-"," ")
    tags=_concepts(title)
    if not is_illustrative_title(title) or not wanted & tags:
        return None
    user=video.get("user")
    author=str(user.get("name","")).strip() if isinstance(user,dict) else ""
    if not author or len(author)>400:
        return None
    choices=[]
    for item in video.get("video_files") or []:
        if not isinstance(item,dict) or item.get("file_type")!="video/mp4":
            continue
        try:
            w,h=int(item["width"]),int(item["height"])
        except (KeyError,TypeError,ValueError):
            continue
        raw=item.get("link")
        if not public_url(raw,DOWNLOAD_HOSTS) or w<540 or h<960 or h<=w:
            continue
        # Keep download URL only in memory; public credit uses the source page.
        choices.append((w*h,w,h,raw))
    if not choices:
        return None
    _,w,h,url=min(choices)
    return {"provider":"pexels","source_id":"pexels-"+asset_id,
            "title":title,"page":page,"url":url,"author":author,
            "license":"Pexels License","license_url":LICENSE,
            "rights_basis":"Pexels API source and licence screened; independent rights review pending",
            "concepts":sorted(tags),"width":w,"height":h}


def candidates(text, queries, key, deadline):
    wanted=_concepts(text)
    seen=set()
    for query in queries[:3]:
        if time.monotonic()>=deadline:
            break
        try:
            videos=search_response(query,key,deadline)
        except (OSError,ValueError) as exc:
            # Never log request URL, body, header or key.
            logger.warning("Pexels search unavailable: %s",type(exc).__name__)
            return
        for video in videos:
            record=select_candidate(video,wanted)
            if record and record["source_id"] not in seen:
                seen.add(record["source_id"])
                yield record
