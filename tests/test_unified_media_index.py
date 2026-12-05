import hashlib
import json
from pathlib import Path
from PIL import Image

import pytest

from app.niche import unified_media_index as umi


@pytest.fixture
def index(tmp_path):
    return umi.UnifiedMediaIndex(tmp_path / "media-index.json")


def _record(digest, *, concepts=("car",), rights="approved", status="approved"):
    return {"sha256": digest, "description": "Reviewed city traffic clip", "concepts": list(concepts),
            "duration_s": 8.0, "width": 1920, "height": 1080, "has_audio": False,
            "frame_signatures": [], "action_windows": [],
            "review": {"status": status, "description": "Reviewed city traffic clip",
                       "concepts": list(concepts), "action_windows": [], "reviewer": "human",
                       "reviewed_at": 1},
            "locations": [{"kind": "local", "path": f"/fixture/{digest}",
                           "rights_status": rights, "provenance": "fixture",
                           "review": {"status": status, "concepts": list(concepts), "action_windows": []}}],
            "usage": []}


def test_1000_record_catalogue_uses_bounded_shortlist(index, tmp_path, monkeypatch):
    for i in range(1000):
        digest = hashlib.sha256(f"asset-{i}".encode()).hexdigest()
        index.data["records"][digest] = _record(digest, concepts=("car",) if i % 20 == 0 else ("boat",))
    for i, (digest, row) in enumerate(index.data["records"].items()):
        if "car" in row["concepts"]:
            path = tmp_path / f"{i}.mp4"
            path.write_bytes(f"asset-{i}".encode())
            row["locations"][0]["path"] = str(path)
            row["frame_signatures"] = [["0000000000000000", "00" * 768]]
    index.save()
    loaded = umi.UnifiedMediaIndex(index.path)
    results = loaded.retrieve("A car chase through the city", limit=12)
    assert len(results) == 12
    assert all("car" in row["matches"] for row in results)
    assert loaded.analysis_counts == {"ffprobe": 0, "frames": 0, "near_duplicate_pairs": 66}
    reloaded = umi.UnifiedMediaIndex(index.path)
    for row in reloaded.data["records"].values():
        row["usage"] = []
    assert len(reloaded.retrieve("A car chase through the city", limit=12)) == 12
    assert reloaded.analysis_counts == {"ffprobe": 0, "frames": 0, "near_duplicate_pairs": 0}


def test_unchanged_local_asset_has_zero_additional_analysis(index, tmp_path, monkeypatch):
    asset = tmp_path / "car.mp4"
    asset.write_bytes(b"fixture bytes")
    calls = {"probe": 0}

    def probe(_):
        calls["probe"] += 1
        return {"duration_s": 8.0, "width": 1280, "height": 720,
                "has_audio": False, "codec": "h264"}

    monkeypatch.setattr(umi, "probe_clip", probe)
    index.refresh_local([asset])
    index.refresh_local([asset])
    assert calls["probe"] == 1
    assert index.analysis_counts["ffprobe"] == 1


def test_modified_asset_revalidated_and_old_review_not_inherited(index, tmp_path, monkeypatch):
    asset = tmp_path / "car.mp4"
    asset.write_bytes(b"original")
    monkeypatch.setattr(umi, "probe_clip", lambda _: {"duration_s": 8.0, "width": 1280,
        "height": 720, "has_audio": False, "codec": "h264"})
    index.refresh_local([asset])
    old = umi.file_digest(asset)
    index.review_local(asset, description="Car driving", concepts=["car"], reviewer="human",
                       rights_approved=True)
    asset.write_bytes(b"changed bytes with a different size")
    index.refresh_local([asset])
    new = umi.file_digest(asset)
    assert old != new
    assert index.data["records"][new]["review"]["status"] == "pending"
    assert index.data["records"][old]["review"]["status"] == "approved"


def test_same_bytes_merge_locations_without_rights_inheritance(index, tmp_path, monkeypatch):
    asset = tmp_path / "local.mp4"
    payload = b"same exact media bytes"
    asset.write_bytes(payload)
    monkeypatch.setattr(umi, "probe_clip", lambda _: {"duration_s": 8.0, "width": 1280,
        "height": 720, "has_audio": False, "codec": "h264"})
    index.refresh_local([asset])
    digest = hashlib.sha256(payload).hexdigest()

    class FakeDrive:
        def inventory(self):
            return [{"id": "drive-1", "sha256Checksum": digest, "size": len(payload),
                     "ownedByMe": True, "trashed": False, "mimeType": "video/mp4",
                     "appProperties": {"gta_next": "1", "kind": "media", "sha256": digest,
                                        "provenance_id": "pexels-123"}}]

    index.refresh_drive(FakeDrive(), {"schema": 1, "entries": [
        {"provenance_id": "pexels-123", "sha256": digest, "status": "approved",
         "rights_reviewed": True, "visual_reviewed": True, "description": "Car driving",
         "concepts": ["car"]}]})
    record = index.data["records"][digest]
    assert len(record["locations"]) == 2
    drive_location = next(x for x in record["locations"] if x["kind"] == "drive")
    assert drive_location["rights_status"] == "approved"
    local_location = next(x for x in record["locations"] if x["kind"] == "local")
    assert local_location["rights_status"] == "unverified"


def test_excluded_unverified_and_unreviewed_assets_never_selected(index):
    for i, (rights, status) in enumerate((("excluded", "approved"), ("unverified", "approved"),
                                         ("approved", "pending"))):
        digest = hashlib.sha256(str(i).encode()).hexdigest()
        index.data["records"][digest] = _record(digest, rights=rights, status=status)
    assert index.retrieve("Car driving") == []


def test_irrelevant_assets_are_not_selected_to_fill_limit(index):
    digest = hashlib.sha256(b"boat").hexdigest()
    index.data["records"][digest] = _record(digest, concepts=("boat",))
    assert index.retrieve("Police helicopter pursuit", limit=12) == []


def test_sampling_and_duplicate_comparisons_are_bounded_to_shortlist(index, monkeypatch, tmp_path):
    for i in range(100):
        digest = hashlib.sha256(f"sample-{i}".encode()).hexdigest()
        path = tmp_path / f"{i}.mp4"
        path.write_bytes(f"sample-{i}".encode())
        row = _record(digest)
        row["locations"][0]["path"] = str(path)
        index.data["records"][digest] = row
    monkeypatch.setattr(umi, "samples", lambda path, duration: [object(), object(), object()])
    monkeypatch.setattr(umi, "signatures", lambda images: [(0, Image.new("RGB", (16, 16)))] * 3)
    monkeypatch.setattr(umi, "near_duplicate", lambda a, b: False)
    first = index.retrieve("Car", limit=12)
    assert len(first) == 12
    assert index.analysis_counts["frames"] == 12
    assert index.analysis_counts["near_duplicate_pairs"] == 66
    index.analysis_counts.update({"frames": 0, "near_duplicate_pairs": 0})
    for row in index.data["records"].values():
        row["usage"] = []
    index.retrieve("Car", limit=12)
    assert index.analysis_counts["frames"] == 0
    assert index.analysis_counts["near_duplicate_pairs"] == 0


def test_corrupt_catalogue_fails_closed(index):
    index.path.write_text('{not json', encoding="utf-8")
    recovered = umi.UnifiedMediaIndex(index.path)
    assert recovered.data == {"schema": umi.SCHEMA, "records": {}}
    assert recovered.retrieve("Car") == []


def test_drive_downloads_never_exceed_three(index, monkeypatch, tmp_path):
    for i in range(12):
        digest = hashlib.sha256(f"drive-{i}".encode()).hexdigest()
        row = _record(digest)
        row["locations"] = [{"kind": "drive", "id": str(i), "rights_status": "approved",
                             "provenance": f"p-{i}", "item": {"id": str(i)}, "review": dict(row["review"])}]
        index.data["records"][digest] = row
    class FakeDrive:
        calls = 0
        def download_verified(self, item):
            self.calls += 1
            return f"drive-{item['id']}".encode()
    drive = FakeDrive()
    monkeypatch.setattr(umi, "probe_clip", lambda _: {"duration_s": 8.0, "width": 1280,
        "height": 720, "has_audio": False, "codec": "h264"})
    monkeypatch.setattr(umi, "samples", lambda path, duration: [object()] * 3)
    monkeypatch.setattr(umi, "signatures", lambda images: [(0, Image.new("RGB", (16, 16)))] * 3)
    monkeypatch.setattr(umi, "near_duplicate", lambda a, b: False)
    result = index.retrieve("Car", limit=12, drive=drive)
    assert len(result) == 3
    assert drive.calls == 3
    assert all(row["fresh"] is False for row in result)


def test_schema_invalidation_and_atomic_save(index, tmp_path):
    index.data["schema"] = 999
    index.save()
    assert json.loads(index.path.read_text())["schema"] == 999
    assert not list(tmp_path.glob("*.tmp"))
    assert Path(index.path).exists()


def test_replaced_local_asset_not_returned_even_without_refresh(index, tmp_path):
    path = tmp_path / "clip.mp4"
    path.write_bytes(b"original")
    digest = umi.file_digest(path)
    row = _record(digest)
    row["locations"][0]["path"] = str(path)
    row["frame_signatures"] = [["0000000000000000", "00" * 768]]
    index.data["records"][digest] = row
    path.write_bytes(b"replacement")
    assert index.retrieve("Car") == []
    assert row["locations"][0]["rights_status"] == "unverified"


def test_failed_drive_attempts_count_towards_budget(index):
    for i in range(12):
        digest = hashlib.sha256(str(i).encode()).hexdigest()
        row = _record(digest)
        row["locations"] = [{"kind": "drive", "id": str(i), "rights_status": "approved",
                             "provenance": "fixture", "item": {"id": str(i)}, "review": dict(row["review"])}]
        index.data["records"][digest] = row
    class BrokenDrive:
        calls = 0
        def download_verified(self, item):
            self.calls += 1
            raise ValueError("Integrity failure")
    drive = BrokenDrive()
    assert index.retrieve("Car", drive=drive) == []
    assert drive.calls == 3


@pytest.mark.parametrize("windows", [[[-1, 2]], [[2, 1]], [[0, 9]], [[0, float("nan")]], [[True, 2]]])
def test_invalid_action_windows_rejected(index, tmp_path, monkeypatch, windows):
    path = tmp_path / "car.mp4"
    path.write_bytes(b"car")
    monkeypatch.setattr(umi, "probe_clip", lambda _: {"duration_s": 8.0, "width": 1280, "height": 720, "has_audio": False})
    index.refresh_local([path])
    with pytest.raises(ValueError):
        index.review_local(path, description="Car", concepts=["car"], reviewer="human", rights_approved=True, action_windows=windows)
    assert index.retrieve("Car") == []


def test_source_reviews_do_not_cross_locations(index, tmp_path):
    path = tmp_path / "car.mp4"
    path.write_bytes(b"car")
    digest = umi.file_digest(path)
    row = _record(digest)
    row["locations"][0]["path"] = str(path)
    row["locations"][0]["review"]["concepts"] = ["boat"]
    row["frame_signatures"] = [["0000000000000000", "00" * 768]]
    index.data["records"][digest] = row
    assert index.retrieve("Car") == []
    assert len(index.retrieve("Boat")) == 1

def test_new_footage_is_compared_to_warm_approved_footage(index, monkeypatch, tmp_path):
    def add(content):
        path = tmp_path / f"{content}.mp4"
        path.write_bytes(content.encode())
        digest = hashlib.sha256(content.encode()).hexdigest()
        row = _record(digest)
        row["locations"][0]["path"] = str(path)
        index.data["records"][digest] = row
        return digest

    monkeypatch.setattr(umi, "samples", lambda path, duration: [object()] * 3)
    monkeypatch.setattr(umi, "signatures", lambda images: [(0, Image.new("RGB", (16, 16)))] * 3)
    first = add("first")
    index.retrieve("Car")
    second = add("reencoded")
    index.retrieve("Car")
    pair = ":".join(sorted((first, second)))
    assert index.data["similarity_warnings"][pair] is True
    assert index.analysis_counts["near_duplicate_pairs"] == 1
    index.retrieve("Car")
    assert index.analysis_counts["near_duplicate_pairs"] == 1
