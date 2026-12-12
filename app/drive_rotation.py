"""Read-only rotation preflight. No file deletion or metadata mutation.

The caller must provide a complete current pin set under a single-writer lock.
A plan never authorizes deletion; stage and verify replacements, then recheck.
"""
from datetime import datetime
from dataclasses import dataclass

from .drive_media import eligible_media
from .storage_guardian import Asset, Rotation, plan_rotation, PROJECT_CAP, ACCOUNT_RESERVE


@dataclass(frozen=True)
class Preflight:
    plan: Rotation
    project_used: int
    account_free: int
    staging_possible: bool


def preflight(drive, incoming, *, active_ids, cap=PROJECT_CAP, reserve=ACCOUNT_RESERVE):
    if active_ids is None or isinstance(active_ids, (str, bytes)):
        raise ValueError("Complete active pin set required")
    pins = set(active_ids)
    incoming = tuple(incoming)
    items = drive.inventory()
    quota = drive.quota()
    used = sum(int(item["quotaBytesUsed"]) for item in items)
    free = int(quota["limit"]) - int(quota["usage"])
    if free < 0 or any(int(item["quotaBytesUsed"]) < 0 for item in items):
        raise ValueError("Invalid Drive quota")
    assets = []
    existing_hashes = []
    for item in items:
        props = item.get("appProperties") or {}
        if props.get("sha256"):
            existing_hashes.append(props["sha256"])
        if not eligible_media(item):
            continue
        # Missing flags are NOT consent. Synthetic smoke tests remain protected.
        explicit = (props.get("replaceable") == "1" and props.get("protected") == "0"
                    and props.get("active") == "0"
                    and bool(props.get("provenance_id"))
                    and not props["provenance_id"].startswith("original-synthetic-smoke-")
                    and (item.get("capabilities") or {}).get("canDelete") is True)
        assets.append(Asset(
            asset_id=item["id"], created_at=datetime.fromisoformat(item["createdTime"].replace("Z", "+00:00")),
            size=int(item["quotaBytesUsed"]), project_owned=True, replaceable_media=explicit,
            protected=not explicit, active=not explicit or item["id"] in pins))
    plan = plan_rotation(assets, incoming, project_used=used, account_free=free,
                         existing_hashes=existing_hashes, cap=cap, reserve=reserve)
    needed = sum(a.size for a in incoming)
    # Never delete to make space for an unverified upload. Strict caps during staging.
    can_stage = (plan.status in {"ready", "rotation_planned"}
                 and used + needed <= cap and free - needed >= reserve)
    if plan.status == "rotation_planned" and not can_stage:
        plan = Rotation("blocked", reason="Insufficient temporary headroom for both replacements; no eviction")
    return Preflight(plan, used, free, can_stage)
