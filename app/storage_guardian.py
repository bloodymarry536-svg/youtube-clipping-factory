"""Provider-independent rotation planning. Never deletes or uploads by itself."""
from dataclasses import dataclass
from datetime import datetime

PROJECT_CAP = 5_000_000_000
ACCOUNT_RESERVE = 2_000_000_000


@dataclass(frozen=True)
class Asset:
    asset_id: str
    created_at: datetime
    size: int
    project_owned: bool = False
    replaceable_media: bool = False
    protected: bool = True
    active: bool = True


@dataclass(frozen=True)
class Incoming:
    sha256: str
    size: int
    verified: bool = False


@dataclass(frozen=True)
class Rotation:
    status: str
    evict_ids: tuple[str, ...] = ()
    reason: str = ""


def plan_rotation(assets, incoming, *, project_used, account_free, existing_hashes=(),
                  cap=PROJECT_CAP, reserve=ACCOUNT_RESERVE):
    """Plan exactly two evictions per batch; recheck live state before execution.

    Incoming media must already be staged, rights-cleared and validated.
    Caller must hold a single-writer lock and protect referenced assets.
    A plan is not permission to delete arbitrary cloud files.
    """
    assets, incoming = tuple(assets), tuple(incoming)
    sizes = [project_used, account_free, cap, reserve] + [a.size for a in assets] + [a.size for a in incoming]
    if any(type(n) is not int or n < 0 for n in sizes) or cap == 0:
        raise ValueError("Invalid quota or byte count")
    if len({a.asset_id for a in assets}) != len(assets) or any(not a.asset_id for a in assets):
        raise ValueError("Invalid or duplicate asset IDs")
    if any(a.created_at.tzinfo is None or a.created_at.utcoffset() is None for a in assets):
        raise ValueError("Creation times must be timezone aware")
    if sum(a.size for a in assets) > project_used:
        raise ValueError("Catalogue exceeds reported project usage")
    if len(incoming) != 2 or any(not a.verified or a.size <= 0 for a in incoming):
        return Rotation("blocked", reason="Two validated replacements required")
    hashes = [a.sha256.lower() for a in incoming]
    if any(len(h) != 64 or any(c not in "0123456789abcdef" for c in h) for h in hashes):
        return Rotation("blocked", reason="Invalid replacement digest")
    if len(set(hashes)) != 2 or set(hashes) & {h.lower() for h in existing_hashes}:
        return Rotation("blocked", reason="Duplicate replacement")
    needed = sum(a.size for a in incoming)
    if needed > cap:
        return Rotation("blocked", reason="Replacement pair exceeds project cap")
    if project_used * 10 < cap * 9 and project_used + needed <= cap and account_free - needed >= reserve:
        return Rotation("ready", reason="Capacity available; no eviction needed")
    eligible = sorted(
        (a for a in assets if a.project_owned and a.replaceable_media
         and not a.protected and not a.active and a.size > 0),
        key=lambda a: (a.created_at, a.asset_id),
    )
    if len(eligible) < 2:
        return Rotation("blocked", reason="Fewer than two eligible media assets")
    pair = eligible[:2]
    freed = sum(a.size for a in pair)
    if project_used - freed + needed > cap or account_free + freed - needed < reserve:
        return Rotation("blocked", reason="Oldest pair cannot free enough space; replan safely")
    return Rotation("rotation_planned", tuple(a.asset_id for a in pair),
                    "Oldest eligible pair selected; no deletion performed")
