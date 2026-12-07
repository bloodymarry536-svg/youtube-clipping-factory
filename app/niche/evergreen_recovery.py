"""Use existing publication history to protect dated evergreen opportunities."""
from hashlib import sha256
import json
from pathlib import Path

from .cards import Card
from .planner import canonical_url
from .publication_history import PROTECTED_STATUSES


def candidate_state(journal, card):
    url = canonical_url(card.source_url)
    for entry in journal["entries"]:
        if entry["status"] in PROTECTED_STATUSES and any(
            canonical_url(value) == url for value in (entry["source_url"], entry.get("discovery_source_url")) if value
        ):
            if entry["status"] == "succeeded" and entry.get("upload_status") in {"uploaded", "processed"}:
                return "published"
            return "reserved"
    return journal.get("story_recovery", {}).get(card.id, {}).get("status", "available")


def eligible_evergreen(journal, approved_assets, path=Path("config/evergreen_topics.json")):
    by_name = {asset.name: asset for asset in approved_assets}
    for entry in json.loads(path.read_text()):
        names = entry["footage_plan"]["assets"]
        if not names or any(name not in by_name for name in names):
            continue
        card = Card(entry["title"], entry["source_url"], "Rockstar Games",
                    entry["published"], "fact", " ".join(entry["facts"]))
        if candidate_state(journal, card) not in {"reserved", "published"}:
            assets = [by_name[name] for name in names]
            yield card, entry, assets


def input_fingerprint(evidence, assets=()):
    digest = sha256(evidence.encode())
    for asset in assets:
        digest.update(b"\0" + asset.name.encode() + b"\0")
        with asset.open("rb") as stream:
            while block := stream.read(1024 * 1024):
                digest.update(block)
    return digest.hexdigest()
