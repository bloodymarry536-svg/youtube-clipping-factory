import pytest
from app.drive_rotation import preflight
from app.storage_guardian import Incoming


class Drive:
    def __init__(self, items, free=100):
        self.items = items
        self.free = free

    def inventory(self):
        return self.items

    def quota(self):
        return {"limit": "1000", "usage": str(1000 - self.free)}


def asset(i, *, protected="0", active="0", provenance="approved", replaceable="1"):
    digest = str(i) * 64
    return {"id": str(i), "ownedByMe": True, "trashed": False,
            "mimeType": "video/mp4", "createdTime": f"2026-01-0{i}T00:00:00Z",
            "quotaBytesUsed": "23", "size": "20", "sha256Checksum": digest,
            "capabilities": {"canDelete": True},
            "appProperties": {"gta_next": "1", "kind": "media",
                "sha256": digest, "protected": protected, "active": active,
                "replaceable": replaceable, "provenance_id": provenance}}


INCOMING = [Incoming("a" * 64, 3, True), Incoming("b" * 64, 3, True)]


def test_oldest_eligible_pair_excludes_pin_and_smoke():
    drive = Drive([asset(1), asset(2, provenance="original-synthetic-smoke-v1-red"),
                   asset(3), asset(4)])
    result = preflight(drive, INCOMING, active_ids={"1"}, cap=100, reserve=10)
    assert result.plan.status == "rotation_planned"
    assert result.plan.evict_ids == ("3", "4")
    assert result.staging_possible
    assert result.project_used == 92


def test_no_rotation_when_space_available():
    result = preflight(Drive([asset(1)]), INCOMING, active_ids=set(), cap=100, reserve=10)
    assert result.plan.status == "ready"
    assert not result.plan.evict_ids


def test_block_when_staging_cannot_fit():
    drive = Drive([asset(1), asset(2), asset(3), asset(4)])
    result = preflight(drive, INCOMING, active_ids=set(), cap=95, reserve=10)
    assert result.plan.status == "blocked"
    assert not result.staging_possible
    assert not result.plan.evict_ids


def test_missing_flags_and_protected_assets_never_selected():
    first = asset(1)
    del first["appProperties"]["active"]
    drive = Drive([first, asset(2, protected="1"), asset(3, active="1"), asset(4)])
    result = preflight(drive, INCOMING, active_ids=set(), cap=100, reserve=10)
    assert result.plan.status == "blocked"


def test_incomplete_quota_or_pin_state_fails_closed():
    with pytest.raises(ValueError):
        preflight(Drive([]), INCOMING, active_ids=None, cap=100, reserve=10)
    item = asset(1)
    del item["quotaBytesUsed"]
    with pytest.raises(KeyError):
        preflight(Drive([item]), INCOMING, active_ids=set(), cap=100, reserve=10)
