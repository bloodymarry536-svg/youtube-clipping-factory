"""YouTube Analytics learner with Data API fallback when Analytics scope is unavailable."""
from __future__ import annotations
from datetime import date, timedelta
import os

def _services():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    required=("YOUTUBE_CLIENT_ID","YOUTUBE_CLIENT_SECRET","YOUTUBE_REFRESH_TOKEN")
    # Backward-compatible secret names used by the current workflow.
    client=os.environ.get("YOUTUBE_CLIENT_ID") or os.environ.get("YOUTUBE_OAUTH_CLIENT_ID")
    secret=os.environ.get("YOUTUBE_CLIENT_SECRET") or os.environ.get("YOUTUBE_OAUTH_CLIENT_SECRET")
    refresh=os.environ.get("YOUTUBE_REFRESH_TOKEN") or os.environ.get("YOUTUBE_REFRESH_TOKEN")
    if not (client and secret and refresh): return None,None
    creds=Credentials(None,refresh_token=refresh,token_uri="https://oauth2.googleapis.com/token",
        client_id=client,client_secret=secret,
        scopes=["https://www.googleapis.com/auth/youtube.readonly","https://www.googleapis.com/auth/yt-analytics.readonly"])
    youtube=build("youtube","v3",credentials=creds,cache_discovery=False)
    try: analytics=build("youtubeAnalytics","v2",credentials=creds,cache_discovery=False)
    except Exception: analytics=None
    return youtube,analytics

def refresh_consumer_learning(weights, *, youtube=None, analytics=None, today=None):
    """Update per-hook/music/topic/pacing weights; never fail production on missing scope."""
    today=today or date.today()
    try:
        if youtube is None and analytics is None:
            youtube,analytics=_services()
        if youtube is None: return {"enabled":False,"mode":"offline","reason":"YouTube OAuth credentials unavailable"}
        features=weights.setdefault("video_features",{})
        ids=list(features)[-50:]
        rows=[]; mode="youtube_data_api"
        if analytics is not None and ids:
            try:
                response=analytics.reports().query(ids="channel==MINE",
                    startDate=(today-timedelta(days=90)).isoformat(),endDate=today.isoformat(),
                    metrics="views,likes,comments,subscribersGained,averageViewPercentage,averageViewDuration",
                    dimensions="video",filters="video=="+",".join(ids)).execute()
                headers=[h.get("name") for h in response.get("columnHeaders",[])]
                rows=[dict(zip(headers,row)) for row in response.get("rows",[])]
                mode="youtube_analytics"
            except Exception as exc:
                weights["analytics_scope_fallback"]=f"{type(exc).__name__}: {str(exc)[:180]}"
        if not rows and ids:
            for offset in range(0,len(ids),50):
                batch=ids[offset:offset+50]
                response=youtube.videos().list(part="statistics,snippet",id=",".join(batch)).execute()
                rows.extend({"video":item.get("id"),**item.get("statistics",{}),
                             "title":item.get("snippet",{}).get("title","")} for item in response.get("items",[]))
            channel=os.environ.get("YOUTUBE_EXPECTED_CHANNEL_ID")
            subs=0
            if channel:
                info=youtube.channels().list(part="statistics",id=channel).execute().get("items",[])
                if info: subs=int(info[0].get("statistics",{}).get("subscriberCount",0))
            previous=int(weights.get("subscriber_count_snapshot",subs))
            delta=max(0,subs-previous); weights["subscriber_count_snapshot"]=subs
            total_views=sum(int(r.get("views",r.get("viewCount",0)) or 0) for r in rows) or 1
            for row in rows:
                views=int(row.get("views",row.get("viewCount",0)) or 0)
                row["subscribersGained_estimated"]=round(delta*views/total_views,3)
        changed=0
        for row in rows:
            video=str(row.get("video") or row.get("videoId") or "")
            feature=features.get(video)
            if not feature: continue
            views=float(row.get("views",row.get("viewCount",0)) or 0)
            likes=float(row.get("likes",row.get("likeCount",0)) or 0)
            comments=float(row.get("comments",row.get("commentCount",0)) or 0)
            retention=float(row.get("averageViewPercentage",0) or 0)
            subs=float(row.get("subscribersGained",row.get("subscribersGained_estimated",0)) or 0)
            score=(retention*0.45 + (likes/max(1,views))*100*0.20 +
                   (comments/max(1,views))*100*0.10 + (subs/max(1,views))*100*0.25)
            for dimension in ("hook_style","music_track","topic_angle","pacing"):
                key=str(feature.get(dimension,"unknown"))
                table=weights.setdefault("weights",{}).setdefault(dimension,{})
                old=float(table.get(key,1.0))
                table[key]=round(old*0.7+max(0.05,score)*0.3,4)
            changed+=1
        weights["last_analytics"]={"date":today.isoformat(),"mode":mode,"videos_scored":changed}
        return {"enabled":True,"mode":mode,"videos_scored":changed,"rows":len(rows)}
    except Exception as exc:
        return {"enabled":False,"mode":"fallback","reason":f"{type(exc).__name__}: {str(exc)[:180]}"}
