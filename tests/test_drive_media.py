import hashlib
import json

import pytest

from app.drive_media import DriveMedia, eligible_media

PAYLOAD = b"example media"
DIGEST = hashlib.sha256(PAYLOAD).hexdigest()


def media(**overrides):
    return {"id": "test-id", "size": str(len(PAYLOAD)), "ownedByMe": True,
            "trashed": False, "mimeType": "video/mp4", "sha256Checksum": DIGEST,
            "appProperties": {"gta_next": "1", "kind": "media", "sha256": DIGEST,
                              "provenance_id": "test-approval", "protected": "1"},
            **overrides}


class FakeDrive:
    def __init__(self, items=(), usage=0, payload=PAYLOAD):
        self.items = list(items)
        self.usage = usage
        self.payload = payload
        self.posts = 0

    def __call__(self, url, *, method="GET", **kwargs):
        if method == "POST":
            self.posts += 1
            assert "uploadType=multipart" in url
            assert PAYLOAD in kwargs["data"]
            return json.dumps(media()).encode()
        if "alt=media" in url:
            return self.payload
        if "/about?" in url:
            return json.dumps({"storageQuota": {"limit": "15000000000",
                               "usage": str(self.usage)}}).encode()
        return json.dumps({"files": self.items}).encode()


def test_eligible_media_rejects_non_owned_and_mismatched_files():
    assert eligible_media(media())
    assert not eligible_media(media(ownedByMe=False))
    assert not eligible_media(media(trashed=True))
    assert not eligible_media(media(mimeType="text/plain"))
    assert not eligible_media(media(sha256Checksum="a" * 64))
    assert not eligible_media(media(appProperties={"gta_next": "1"}))


def test_upload_and_verified_download(tmp_path):
    path = tmp_path / "clip.mp4"
    path.write_bytes(PAYLOAD)
    api = FakeDrive()
    drive = DriveMedia("test-token", api)
    item, created = drive.upload_approved(path, approved_sha256=DIGEST, provenance_id="test-approval")
    assert created and api.posts == 1
    assert drive.download_verified(item) == PAYLOAD


def test_duplicate_reused_not_uploaded(tmp_path):
    path = tmp_path / "clip.mp4"
    path.write_bytes(PAYLOAD)
    api = FakeDrive([media()])
    item, created = DriveMedia("token", api).upload_approved(
        path, approved_sha256=DIGEST, provenance_id="test-approval")
    assert not created and item["id"] == "test-id" and api.posts == 0


def test_wrong_digest_and_full_account_block_before_upload(tmp_path):
    path = tmp_path / "clip.mp4"
    path.write_bytes(PAYLOAD)
    api = FakeDrive(usage=14_000_000_000)
    drive = DriveMedia("token", api)
    with pytest.raises(ValueError, match="Approved bytes"):
        drive.upload_approved(path, approved_sha256="wrong", provenance_id="test-approval")
    with pytest.raises(ValueError, match="Capacity exhausted"):
        drive.upload_approved(path, approved_sha256=DIGEST, provenance_id="test-approval")
    assert api.posts == 0


def test_corrupt_download_rejected():
    drive = DriveMedia("token", FakeDrive(payload=b"wrong"))
    with pytest.raises(ValueError, match="integrity"):
        drive.download_verified(media())
