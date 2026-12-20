"""Read-only confirmation after publication and durable queue settlement."""
import json
import os
import re
import time
from pathlib import Path


def verify(service, video, channel, pause=time.sleep):
    if not channel or not re.fullmatch(r"[\w-]{11}", video, re.ASCII):
        return "missing identity"
    state = "unconfirmed"
    for delay in (0, 10, 20, 30, 30):
        pause(delay)
        try:
            items = service.videos().list(id=video, part="snippet,status").execute()["items"]
        except Exception:
            return "readback unavailable"
        if not items:
            continue
        item = items[0]
        if item.get("id") != video or item.get("snippet", {}).get("channelId") != channel:
            return "identity mismatch"
        status = item.get("status", {})
        if status.get("uploadStatus") in {"failed", "rejected", "deleted"}:
            return "upload failed"
        if status.get("uploadStatus") == "processed" and status.get("privacyStatus") == "public":
            return "verified"
        state = "processing or nonpublic"
    return state


if __name__ == "__main__":
    from app.youtube_publisher import _new_youtube_service
    root = Path("out/niche")
    result, = json.loads((root/"youtube-publish-results.json").read_text())
    video = result["video_id"]
    try:
        state = verify(_new_youtube_service(), video, os.environ["YOUTUBE_EXPECTED_CHANNEL_ID"])
    except Exception:
        state = "readback unavailable"
    record = dict(run=os.environ["GITHUB_RUN_ID"], video_id=video, state=state)
    (root/"scheduled-readback.json").write_text(json.dumps(record))
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
        print("Scheduled YouTube readback", state, video, file=summary)
    if state != "verified":
        print("::warning::Scheduled upload " + state + ". Reconcile before retrying.")
