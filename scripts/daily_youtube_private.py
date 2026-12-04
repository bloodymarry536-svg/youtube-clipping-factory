"""Daily private discovery-to-render trial. YouTube metadata is not footage permission."""
import os, json, html, re, hashlib, shutil, urllib.request, urllib.parse
from pathlib import Path
from datetime import date
from unittest.mock import patch
from app.niche.creator_hygiene import clean_creator_description, has_promotion

def exclusions():
    return json.loads(Path("config/creator_preview_exclusions.json").read_text()) if os.environ.get("NICHE_NEW_STORY_ONLY")=="1" else {}

def eligible_story(row, history):
    if not history:
        return True
    snippet=row["snippet"]
    if row["id"] in history["previous_sources"] or snippet.get("channelTitle","").casefold() in history["exclude_channels"]:
        return False
    return not re.search(r"\b(?:mechanics|tips and tricks|beginner guide|wish i knew|hidden features)\b",snippet.get("title",""),re.I)

def prepare_different_pool(root, history, runner):
    original=Path("assets/broll")
    pool=root/"different-broll"
    pool.mkdir(exist_ok=False)
    if not (original/"RIGHTS_CONFIRMED.txt").is_file():
        raise RuntimeError("Existing media approval marker missing")
    shutil.copy2(original/"RIGHTS_CONFIRMED.txt",pool/"RIGHTS_CONFIRMED.txt")
    excluded=set(history["previous_assets"])
    retained=[]
    for clip in runner._assets(original):
        with clip.open("rb") as source:
            sha=hashlib.file_digest(source,"sha256").hexdigest()
        if sha in excluded:
            continue
        shutil.copy2(clip,pool/clip.name)
        retained.append({"asset":clip.name,"sha256":sha})
    if len({x["sha256"] for x in retained})<4:
        raise RuntimeError("Insufficient distinct unused local clips")
    (root/"different-media-pool.json").write_text(json.dumps(retained,indent=2))
    os.environ["NICHE_EXPERIMENTAL_BROLL_DIR"]=str(pool)
    return pool

def request(url, params=None, body=None, headers=None):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=headers or {}), timeout=20) as response:
        return json.load(response)

def discover():
    token = request("https://oauth2.googleapis.com/token", body=urllib.parse.urlencode({
        "client_id": os.environ["YOUTUBE_CLIENT_ID"],
        "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"],
        "refresh_token": os.environ["YOUTUBE_REFRESH_TOKEN"],
        "grant_type": "refresh_token"}).encode(),
        headers={"Content-Type":"application/x-www-form-urlencoded"})["access_token"]
    headers={"Authorization":"Bearer "+token}
    queries=["GTA 6 streamer speedrun achievement","GTA 6 rare cars gameplay","GTA 6 streamer stunt escape"]
    if exclusions():
        queries=["GTA 6 streamer police chase escape gameplay","GTA 6 streamer aircraft stunt gameplay","GTA 6 funny multiplayer gameplay moments","GTA 6 streamer boat racing challenge"]
    ids={}
    for q in queries:
        data=request("https://www.googleapis.com/youtube/v3/search",{
            "part":"snippet","type":"video","q":q,"maxResults":8},headers=headers)
        for item in data.get("items",[]):
            vid=item.get("id",{}).get("videoId","")
            if re.fullmatch(r"[A-Za-z0-9_-]{11}",vid):
                ids[vid]=q
    if not ids:
        raise RuntimeError("No discovery results")
    data=request("https://www.googleapis.com/youtube/v3/videos",{
        "part":"snippet,status,statistics,contentDetails","id":",".join(ids)},headers=headers)
    return [{"id":v["id"],"query":ids[v["id"]],"snippet":v["snippet"],
             "license":v.get("status",{}).get("license"),
             "views":v.get("statistics",{}).get("viewCount"),
             "duration":v.get("contentDetails",{}).get("duration"),
             "footage_permission_verified":False} for v in data.get("items",[]) if v["id"] in ids]

def main():
    if any(os.environ.get(k)!="false" for k in ("YOUTUBE_UPLOAD_ENABLED","YOUTUBE_PUBLIC_AUTOPUBLISH_ENABLED")):
        raise RuntimeError("Private trial only")
    root=Path("out/daily-private")
    root.mkdir(parents=True,exist_ok=True)
    reuse=os.environ.get("NICHE_REUSE_VALIDATED_SCRIPTS")=="1"
    rows=json.loads((root/"youtube-discovery.json").read_text()) if reuse else discover()
    (root/"youtube-discovery.json").write_text(json.dumps(rows,indent=2))
    print("Discovered",len(rows),"videos; no download authorization inferred")
    from app.niche.cards import Card, validate_card, CardError
    from app.niche import run as runner
    cards=[]
    history=exclusions()
    # The creator description is attributed metadata, not independent event evidence.
    for row in rows:
        if not eligible_story(row,history):
            continue
        s=row["snippet"]
        title=html.unescape(s.get("title",""))
        # Only report what the upload metadata establishes; no invented world records.
        if re.search(r"\b(world record|first ever|fastest|longest)\b",title,re.I):
            continue
        summary=("The YouTube channel "+s.get("channelTitle","")+" published a video titled "+title+
                 ". The title describes the creator's upload, not independently verified gameplay results. "
                 "No world record or first achievement is established by this metadata.")
        description=clean_creator_description(s.get("description",""))
        if description:
            summary += " Creator-supplied description: " + description
        try:
            cards.append(validate_card(Card(title,"https://youtu.be/"+row["id"],s["channelTitle"],
                s["publishedAt"][:10],"fact",summary,"CREATOR_STORY")))
        except (CardError,KeyError):
            continue
    if not cards:
        raise RuntimeError("No usable metadata-backed creator stories")
    if os.environ.get("NICHE_SCRIPT_PROBE")=="1":
        from app.niche.gemini_writer import gemini_script, get_script_status, _valid_script
        results=[]
        for card in cards:
            try:
                parts=gemini_script(card,source_text=card.summary)
                script=" ".join(parts or [])
                valid=not has_promotion(script) and bool(_valid_script(script,source_text=card.summary))
                results.append({"title":card.title,"source_url":card.source_url,
                    "script":script,"valid":valid,"provider":get_script_status()})
            except Exception as exc:
                results.append({"title":card.title,"valid":False,"error":type(exc).__name__})
            if sum(x["valid"] for x in results)>=3:
                break
        (root/"script-probe.json").write_text(json.dumps(results,indent=2))
        count=sum(x["valid"] for x in results)
        print(f"Validated scripts: {count}; attempted: {len(results)}")
        if count<3:
            raise RuntimeError("Script probe did not produce three validated scripts")
        return
    from contextlib import ExitStack
    if reuse:
        from app.niche.gemini_writer import _valid_script
        probe=json.loads((root/"script-probe.json").read_text())
        saved={x["source_url"]:x["script"] for x in probe if x.get("valid") and x.get("source_url") and x.get("script")}
        approved={}
        for card in cards:
            parts=_valid_script(saved.get(card.source_url,""),source_text=card.summary)
            if parts and not has_promotion(" ".join(parts)):
                approved[card.source_url]=parts
        cards=[card for card in cards if card.source_url in approved]
        if not cards:
            raise RuntimeError("No previously validated scripts survived source revalidation")
        print("Revalidated saved scripts:",len(cards))
    # No raw YouTube video download and no unreviewed stock assets inserted.
    # Existing repository B-roll and actual V1 voice/render stack only.
    if history:
        prepare_different_pool(root,history,runner)
    with ExitStack() as stack:
        stack.enter_context(patch.object(runner,"collect",return_value=(cards,[{"name":"YouTube metadata","ok":True,"cards":len(cards)}])))
        stack.enter_context(patch.object(runner,"fetch_article_text",side_effect=lambda card:card.summary))
        if reuse:
            stack.enter_context(patch.object(runner,"gemini_script",side_effect=lambda card,**kwargs:approved.get(card.source_url)))
        result=runner.run(Path("config/niche_sources.json"),root,root/"ledger.json",date.today(),
                          count=1,season_ledger_path=root/"season.json")
    if result.get("produced")!=1:
        raise RuntimeError("No Short passed existing render gates")
    if history:
        item=result["items"][0]
        shots=item.get("visual_edit_report",{}).get("shots",[])
        hashes={s.get("asset_sha256") for s in shots}
        if not shots or None in hashes or hashes.intersection(history["previous_assets"]):
            raise RuntimeError("Prior footage or missing source identity detected")
        if item["card"]["source_url"].rsplit("/",1)[-1] in history["previous_sources"]:
            raise RuntimeError("Prior source selected")
        if len(hashes)<4:
            raise RuntimeError("Insufficient distinct source clips in final Short")
        (root/"originality-check.json").write_text(json.dumps({"previous_source_run":history["source_run"],"source_url":item["card"]["source_url"],"prior_clip_overlap":0,"distinct_clips":len(hashes)},indent=2))
    print("Private Short produced; no upload authorized")

if __name__=="__main__":
    main()
