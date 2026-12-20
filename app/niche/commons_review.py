"""Bounded Wikimedia Commons insert search. Files never enter the approved pool."""
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler


class Direct(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def read(url, limit):
    req = Request(url, headers={"User-Agent": "ShortsReview/1.0 (https://github.com/bloodymarry536-svg/youtube-clipping-factory)"})
    with build_opener(Direct()).open(req, timeout=20) as response:
        data = response.read(limit + 1)
        if len(data) > limit:
            raise ValueError("oversize response")
        return data


def insert(row):
    action = row["prompt"].partition("Show this visible action: ")[2].split(" Keep subject")[0].lower()
    for word, query in (("chopper", "helicopter takeoff"), ("stretcher", "ambulance stretcher"),
                        ("tow truck", "tow truck"), ("red light", "traffic light"),
                        ("wrench", "mechanic wrench"), ("siren", "ambulance siren"),
                        ("helipad", "helicopter landing"), ("engine", "car engine")):
        if word in action:
            return query


def eligible(info):
    meta = info.get("extmetadata", {})
    name = meta.get("LicenseShortName", {}).get("value")
    return (name in ("CC0", "Public domain") and
            meta.get("Artist", {}).get("value") and
            not meta.get("Restrictions", {}).get("value") and
            info.get("mime") in ("video/webm", "video/ogg") and
            0 < info.get("size", 0) <= 50000000 and
            urlsplit(info["url"]).netloc == "upload.wikimedia.org" and
            info["url"].startswith("https://upload.wikimedia.org/wikipedia/commons/"))


def subject_matches(query, page, info):
    description = info.get("extmetadata", {}).get("ImageDescription", {}).get("value", "")
    text = (page["title"] + " " + description).lower().replace("_", " ")
    if query.startswith("helicopter"):
        return ("helicopter" in page["title"].lower()
                and any(word in text for word in (("takeoff", "take off", "takes off", "taking off", "lift off", "lifts off", "lifting off", "take-off", "departing", "departs")
                                                 if query.endswith("takeoff") else ("landing", "lands")))
                and not any(word in text for word in ("drone", "quadcopter", "unmanned", "ingenuity", "mars helicopter", "model helicopter")))
    return all(word in text for word in query.split())


def acquire(row, out):
    query = insert(row)
    search = {
        "helicopter takeoff": 'intitle:helicopter (takeoff OR "takes off" OR "taking off" OR "take off" OR "lifts off" OR "lifting off" OR departing OR departs)',
        "helicopter landing": 'intitle:helicopter (landing OR lands)',
    }.get(query, query)
    params = dict(action="query", format="json", generator="search", gsrnamespace=6,
                  gsrsearch=search+" filetype:video", gsrlimit=50, prop="imageinfo",
                  iiprop="url|mime|size|extmetadata|sha1", maxlag=5)
    for delay in (0, 8, 20):
        time.sleep(delay)
        result = json.loads(read("https://commons.wikimedia.org/w/api.php?"+urlencode(params), 4000000))
        if result.get("error", {}).get("code") not in {"maxlag", "cirrussearch-too-busy-error"}:
            break
    if "error" in result:
        raise RuntimeError(result["error"]["code"])
    report = dict(query=query, story_id=row["story_id"], beat=row["beat"], approved=False, clips=[])
    print("Search hits", len(result.get("query", {}).get("pages", {})))
    attempts = 0
    for page in result.get("query", {}).get("pages", {}).values():
        info = page.get("imageinfo", [{}])[0]
        if not eligible(info) or not subject_matches(query, page, info):
            continue
        attempts += 1
        data = read(info["url"], info["size"])
        if len(data) != info["size"]:
            raise ValueError("incomplete download")
        digest = hashlib.sha256(data).hexdigest()
        source = out / (digest+".source")
        preview = out / (digest+".mp4")
        source.write_bytes(data)
        try:
            subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-protocol_whitelist", "file",
                            "-f", "webm" if info["mime"] == "video/webm" else "ogg",
                            "-i", str(source), "-map", "0:v:0", "-an", "-t", "6", "-vf",
                            "scale=-2:540", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                            "-y", str(preview)], timeout=35, check=True)
            duration = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                "format=duration", "-of", "csv=p=0", str(preview)], timeout=8))
            if duration >= 2.5:
                report["clips"].append(dict(page=page["title"], sha256=digest, evidence=info,
                                            seconds=duration))
                break
        finally:
            source.unlink(missing_ok=True)
            if not report["clips"]:
                preview.unlink(missing_ok=True)
        if attempts >= 3:
            break
    (out/"review.json").write_text(json.dumps(report, indent=2))
    print(query, "review previews", len(report["clips"]))


if __name__ == "__main__":
    root = Path(sys.argv[1])
    rows = [row for path in sorted(root.glob("review-wan-*.json"))
            for row in json.loads(path.read_text())["requests"] if insert(row)]
    if rows:
        from datetime import date
        out = root/"commons"
        out.mkdir(exist_ok=True)
        row = rows[date.today().toordinal() % len(rows)]
        cache = out/"review.json"
        if cache.exists():
            prior = json.loads(cache.read_text())
            if (prior["query"], prior["story_id"], prior["beat"]) == (insert(row), row["story_id"], row["beat"]):
                print("Reusing today's review")
                sys.exit(0)
            cache.unlink()
            for clip in out.glob("*.mp4"):
                clip.unlink()
        acquire(row, out)
