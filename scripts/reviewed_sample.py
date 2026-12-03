"""One private, supervised product sample. Reuse the actual Short V1 pipeline.

Only source/script and reviewed fresh-acquisition inputs are supplied explicitly;
voice, timing, captions, music, adaptive editing and output gates are real.
The isolated experimental checkout is never used to publish this sample.
"""
import json
import os
from datetime import date
from pathlib import Path
from unittest.mock import patch

from app.drive_media import DriveMedia, MAX_BYTES
from app.niche.cards import Card, validate_card
from app.niche.checkpoints import file_digest
from app.niche.fresh_media import attribution_text
from app.niche.local_visual_director import _concepts
from app.niche.story_quality import casino_structure_valid

ARTIFACT=Path("out/reviewed-fresh-input")
# Exact derivative bytes inspected in artifact 15602294471.
APPROVED={
    "918efce066535267661dcc973b79710c469298c3": {
        "sha256":"b9c7f3545dc52a3f8572cc042cf0dec472039624429eada17e4dabfb658d9500",
        "page":"https://commons.wikimedia.org/?curid=24403941",
        "concepts":["street","city"],
        "description":"Dusk highway traffic with illuminated city skyline."
    },
    "9d1a68e7f43465c47b8e0c192d336d83cb2446d4": {
        "sha256":"91acb96afa66a88b121a0983a36e92eb71ad9d36a16721419e4d779c06fe1eb7",
        "page":"https://commons.wikimedia.org/?curid=24404320",
        "concepts":["city","street"],
        "description":"Aerial city lights and a long illuminated road; initial focus transition."
    }
}
SOURCE="https://www.rockstargames.com/newswire/article/39akk424a9oo53/grand-theft-auto-vi-now-available"
SOURCE_SUMMARY=("Grand Theft Auto VI takes place in Vice City and the state of Leonida. "
                "Jason and Lucia become entangled in a criminal conspiracy across the state. "
                "This sample is a viewer's imagined drive, not a claim about a new game mechanic.")
BEATS=[
    "GTA six brings us back to the neon streets of Vice City.",
    "Jason and Lucia face a conspiracy across Leonida, far beyond a single city block.",
    "Imagine trading a crowded road for a midnight skyline, with every turn changing the mood of your drive.",
    "Would you spend your first evening cruising the streets in a sports car or exploring the coastline?"
]


def safe_mode():
    if (os.environ.get("NICHE_SUPERVISED_SAMPLE")!="1"
            or os.environ.get("YOUTUBE_UPLOAD_ENABLED","").lower()!="false"
            or os.environ.get("YOUTUBE_PUBLIC_AUTOPUBLISH_ENABLED","").lower()!="false"
            or os.environ.get("NICHE_REQUIRE_TWO_FRESH")!="1"
            or os.environ.get("NICHE_CONTEXT_VISUALS")!="1"):
        raise ValueError("Explicit non-publishing supervised context required")


def prepare_reviewed_pair(text,broll_dir,*,artifact=ARTIFACT,drive=None):
    safe_mode()
    from app.niche.cinematic import _probe_broll_asset
    broll_dir=Path(broll_dir)
    if broll_dir.resolve()!=Path("out/experimental-media/broll").resolve():
        raise ValueError("Only isolated scratch B-roll allowed")
    wanted=_concepts(text)
    payload=json.loads((artifact/"candidates.json").read_text(encoding="utf-8"))
    if payload.get("mode")!="review_only" or payload.get("approved_count")!=0:
        raise ValueError("Expected original review-only pack")
    candidates={r["source_sha1"]:r for r in payload["candidates"]}
    prepared=[]
    for source,review in APPROVED.items():
        r=dict(candidates[source])
        clip=artifact/"clips"/(source+".mp4")
        digest=file_digest(clip)
        if (digest!=review["sha256"] or r["derivative_sha256"]!=digest
                or r["page"]!=review["page"] or r["source_checksum_verified"] is not True
                or r["license"]!="CC-BY-3.0"
                or r["license_url"]!="https://creativecommons.org/licenses/by/3.0/"
                or not r["author"] or not wanted.intersection(review["concepts"])
                or not 0<clip.stat().st_size<=MAX_BYTES
                or not _probe_broll_asset(clip)[0]):
            raise ValueError("Reviewed source, relevance or exact byte validation failed")
        identity="commons-sha1-"+source
        r.update(asset_name="fresh_"+source[:16]+".mp4",
                 provenance_id=identity,visual_review={"approved":True,
                 "concepts":review["concepts"],"kind":"real_world",
                 "basis":"assistant_sampled_frame_review_15602294471",
                 "description":review["description"]},
                 status="supervised_private_sample_only",
                 rights_basis="Commons CC BY metadata screened; independent rights review pending")
        prepared.append((clip,identity,r))
    credits=attribution_text([r for _,_,r in prepared])
    drive=drive or DriveMedia.from_environment()
    inventory=drive.inventory()
    used_sources={(i.get("appProperties") or {}).get("provenance_id") for i in inventory}
    used_hashes={i.get("sha256Checksum") for i in inventory}
    used_hashes.update(file_digest(p) for p in broll_dir.glob("*.mp4"))
    if any(identity in used_sources or r["derivative_sha256"] in used_hashes for _,identity,r in prepared):
        raise ValueError("Previously acquired sources cannot count as fresh")
    records=[]
    for clip,identity,r in prepared:
        item,created=drive.upload_approved(clip,approved_sha256=r["derivative_sha256"],provenance_id=identity)
        if not created:
            raise ValueError("Expected new stored source")
        data=drive.download_verified(item)
        target=broll_dir/r["asset_name"]
        target.write_bytes(data)
        if file_digest(target)!=r["derivative_sha256"]:
            raise ValueError("Stored derivative integrity mismatch")
        r.update(drive_verified=True,uploaded_this_run=True,fresh_counted=False)
        records.append(r)
    (broll_dir.parent/"provenance.json").write_text(json.dumps({"assets":records},indent=2),encoding="utf-8")
    (broll_dir.parent/"credits.txt").write_text(credits,encoding="utf-8")
    print("Two newly stored reviewed derivatives verified; actual usage pending render",flush=True)
    return records


def main():
    safe_mode()
    from app.niche import run as runner
    if not casino_structure_valid(BEATS):
        raise ValueError("Supervised sample script fails existing script validation")
    # Actual launch date, not a fabricated recent feed item. Use a separate ledger.
    card=validate_card(Card("GTA 6: a night drive through Vice City",SOURCE,"Rockstar Games",
                            "2026-11-19","fact",SOURCE_SUMMARY))
    root=Path("out/experimental-short")
    # Explicitly supervised inputs for this one render; retain all production quality checks.
    with patch.object(runner,"collect",return_value=([card],[{"name":"official source, supervised sample","ok":True,"cards":1,"url":SOURCE}])), \
         patch.object(runner,"fetch_article_text",return_value=SOURCE_SUMMARY), \
         patch.object(runner,"gemini_script",return_value=BEATS), \
         patch.object(runner,"choose_archetype",return_value="in_game_experience_what_if"), \
         patch("app.niche.fresh_media.acquire_pair",side_effect=prepare_reviewed_pair):
        result=runner.run(Path("config/niche_sources.json"),root,root/"sample-ledger.json",
                          date.today(),count=1,season_ledger_path=root/"sample-season.json")
    if result["produced"]!=1:
        raise SystemExit("Supervised sample did not pass the real render gates")
    print("Supervised sample produced; no publishing",flush=True)


if __name__=="__main__":
    main()
