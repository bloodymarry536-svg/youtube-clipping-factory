"""YouTube trend radar and channel hook learner (read-only Data API)."""
from __future__ import annotations
import os, re, hashlib
from datetime import datetime, timedelta, timezone
from collections import Counter

HOOKS = {
    "urgency": "GTA FANS, THIS DETAIL MATTERS.",
    "reveal": "THIS GTA 6 DETAIL CHANGES THE STORY.",
    "question": "WHAT DOES THIS MEAN FOR GTA 6?",
    "challenge": "GTA FANS, LOOK CLOSER.",
}

def _tokens(text):
    stop={"the","and","for","with","from","this","that","gta","grand","theft","auto","rockstar","games","game","new","what","when","why","how","about","your"}
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(w)>2 and w not in stop}

def _service():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    required=("YOUTUBE_OAUTH_CLIENT_ID","YOUTUBE_OAUTH_CLIENT_SECRET","YOUTUBE_REFRESH_TOKEN","YOUTUBE_EXPECTED_CHANNEL_ID")
    if not all(os.environ.get(k) for k in required):
        return None
    creds=Credentials(token=None, refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_OAUTH_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_OAUTH_CLIENT_SECRET"],
        scopes=["https://www.googleapis.com/auth/youtube.readonly"])
    return build("youtube","v3",credentials=creds,cache_discovery=False)

def _video_stats(service, ids):
    if not ids: return []
    result=service.videos().list(part="snippet,statistics,contentDetails",id=",".join(ids[:50])).execute()
    return result.get("items",[])

def refresh_learning(ledger, service=None, now=None):
    """Refresh 48h GTA Shorts trends and own-channel hook performance; fail soft."""
    service=service or _service()
    if service is None:
        return {"enabled":False,"reason":"YouTube read-only OAuth credentials unavailable"}
    now=now or datetime.now(timezone.utc)
    channel=os.environ.get("YOUTUBE_EXPECTED_CHANNEL_ID")
    since=(now-timedelta(hours=48)).isoformat(timespec="seconds").replace("+00:00","Z")
    search=service.search().list(part="id,snippet",q="GTA 6",type="video",videoDuration="short",
        order="viewCount",publishedAfter=since,maxResults=50).execute()
    ids=[x.get("id",{}).get("videoId") for x in search.get("items",[]) if x.get("id",{}).get("videoId")]
    trend_items=_video_stats(service,ids)
    trend_terms=Counter()
    trend_rows=[]
    for item in trend_items:
        snippet=item.get("snippet",{})
        duration=item.get("contentDetails",{}).get("duration","")
        parts=re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?",duration)
        if not parts: continue
        seconds=int(parts.group(1) or 0)*3600+int(parts.group(2) or 0)*60+int(parts.group(3) or 0)
        if seconds>180: continue
        title=snippet.get("title","")
        views=int(item.get("statistics",{}).get("viewCount",0))
        trend_terms.update(_tokens(title))
        trend_rows.append({"title":title[:160],"views":views,"id":item.get("id")})
    channel_info=service.channels().list(part="contentDetails",id=channel).execute()
    own=[]
    items=channel_info.get("items",[])
    if items:
        uploads=items[0].get("contentDetails",{}).get("relatedPlaylists",{}).get("uploads")
        if uploads:
            page=service.playlistItems().list(part="contentDetails",playlistId=uploads,maxResults=50).execute()
            own_ids=[x.get("contentDetails",{}).get("videoId") for x in page.get("items",[]) if x.get("contentDetails",{}).get("videoId")]
            own=_video_stats(service,own_ids)
    weights=ledger.setdefault("learning",{}).setdefault("hook_weights",{k:1.0 for k in HOOKS})
    observations=Counter(); totals=Counter()
    for item in own:
        stats=item.get("statistics",{}); snippet=item.get("snippet",{})
        title=snippet.get("title","")
        duration=item.get("contentDetails",{}).get("duration","")
        parts=re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?",duration)
        if not parts: continue
        seconds=int(parts.group(1) or 0)*3600+int(parts.group(2) or 0)*60+int(parts.group(3) or 0)
        if seconds>180: continue
        try:
            published=datetime.fromisoformat(snippet.get("publishedAt","").replace("Z","+00:00"))
            age_hours=max(1.0,(now-published).total_seconds()/3600)
        except (TypeError,ValueError):
            continue
        if age_hours>30*24: continue
        views=int(stats.get("viewCount",0)); likes=int(stats.get("likeCount",0))
        lower=title.lower()
        archetype=("question" if "?" in title else "reveal" if any(w in lower for w in ("reveal","secret","detail")) else "challenge" if any(w in lower for w in ("fans","look","think")) else "urgency")
        observations[archetype]+=1
        totals[archetype]+=(views + 20*likes)/age_hours
    if totals:
        max_score=max(totals.values()) or 1
        for key in HOOKS:
            if observations[key]:
                weights[key]=round(0.7*float(weights.get(key,1.0))+0.3*(totals[key]/max_score),4)
    learning=ledger.setdefault("learning",{})
    learning["trends"]={"updated_at":now.isoformat(),"terms":dict(trend_terms.most_common(40)),
        "videos":trend_rows[:30]}
    learning["hook_weights"]=weights
    learning["own_channel_sampled"]=sum(observations.values())
    return {"enabled":True,"trend_videos":len(trend_items),"own_shorts":sum(observations.values()),"trend_terms":len(trend_terms)}

def trend_score(card, ledger):
    terms=ledger.get("learning",{}).get("trends",{}).get("terms",{})
    tokens=_tokens(card.title+" "+card.summary)
    return sum(min(5,int(terms.get(t,0))) for t in tokens)

def choose_hook(ledger, day_key):
    """80% exploit the best observed template; 20% deterministic exploration."""
    weights=ledger.get("learning",{}).get("hook_weights",{})
    explore=int(hashlib.sha256(str(day_key).encode()).hexdigest()[:2],16)<51
    if explore:
        keys=sorted(HOOKS)
        key=keys[int(hashlib.sha256((str(day_key)+"explore").encode()).hexdigest()[:8],16)%len(keys)]
    else:
        key=max(HOOKS,key=lambda k:float(weights.get(k,1.0)))
    return HOOKS[key],key
