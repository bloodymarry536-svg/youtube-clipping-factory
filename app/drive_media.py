"""Bounded Drive media adapter for explicitly approved project-owned MP4s.

No delete or trash operation is exposed. Small uploads only in this MVP;
large/resumable transfers and live rotation are separate follow-ups.
"""
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from uuid import uuid4

from .storage_guardian import PROJECT_CAP, ACCOUNT_RESERVE

API = "https://www.googleapis.com/drive/v3"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
SCOPE = "https://www.googleapis.com/auth/drive.file"
MAX_BYTES = 5_000_000
FIELDS = "id,name,size,quotaBytesUsed,mimeType,ownedByMe,trashed,createdTime,sha256Checksum,appProperties,capabilities(canDelete)"


def request(url, *, method="GET", headers=None, data=None, limit=1_000_000):
    with urlopen(Request(url, headers=headers or {}, data=data, method=method), timeout=30) as response:
        body = response.read(limit + 1)
    if len(body) > limit:
        raise ValueError("Response exceeds configured byte limit")
    return body


def eligible_media(item):
    """Only explicit app-owned media with verified server checksum is eligible."""
    props = item.get("appProperties") or {}
    digest = item.get("sha256Checksum")
    return (item.get("ownedByMe") is True and item.get("trashed") is False
            and item.get("mimeType") == "video/mp4"
            and props.get("gta_next") == "1" and props.get("kind") == "media"
            and isinstance(digest, str) and len(digest) == 64
            and digest == props.get("sha256"))


class DriveMedia:
    def __init__(self, token, transport=request):
        if not token:
            raise ValueError("Missing access token")
        self._auth = {"Authorization": "Bearer " + token}
        self._transport = transport

    @classmethod
    def from_environment(cls, transport=request):
        credentials = {k: os.environ.get("DRIVE_" + k.upper(), "").strip()
                       for k in ("client_id", "client_secret", "refresh_token")}
        if not all(credentials.values()):
            raise ValueError("Missing Drive credentials")
        token = json.loads(transport("https://oauth2.googleapis.com/token", method="POST",
            data=urlencode({**credentials, "grant_type": "refresh_token"}).encode(),
            headers={"Content-Type": "application/x-www-form-urlencoded"}))
        if set(token.get("scope", "").split()) != {SCOPE}:
            raise ValueError("Unexpected OAuth scope")
        return cls(token["access_token"], transport)

    def _call(self, url, *, method="GET", data=None, headers=None, limit=1_000_000):
        return self._transport(url, method=method, data=data,
                               headers={**self._auth, **(headers or {})}, limit=limit)

    def inventory(self):
        # Include tagged trash in quota accounting; never return it as active media.
        params = {"q": "appProperties has { key='gta_next' and value='1' }",
                  "fields": "nextPageToken,files(" + FIELDS + ")",
                  "pageSize": 100}
        items = []
        for _ in range(100):
            page = json.loads(self._call(API + "/files?" + urlencode(params)))
            items.extend(page["files"])
            if not page.get("nextPageToken"):
                if len({i["id"] for i in items}) != len(items):
                    raise ValueError("Duplicate inventory IDs")
                return items
            params["pageToken"] = page["nextPageToken"]
        raise ValueError("Inventory exceeds page budget")

    def quota(self):
        return json.loads(self._call(API + "/about?fields=storageQuota"))["storageQuota"]

    def upload_approved(self, path, *, approved_sha256, provenance_id):
        """Caller must establish rights and validate MP4 before approving its exact bytes.

        provenance_id points to a separately maintained approval record; it is
        not proof of rights by itself. No eviction occurs when capacity is low.
        """
        path = Path(path)
        if path.suffix.lower() != ".mp4" or not provenance_id or len(provenance_id.encode()) > 100:
            raise ValueError("MP4 and provenance record required")
        with path.open("rb") as f:
            payload = f.read(MAX_BYTES + 1)
        if not payload or len(payload) > MAX_BYTES:
            raise ValueError("Small-media upload limit exceeded")
        digest = hashlib.sha256(payload).hexdigest()
        if digest != approved_sha256:
            raise ValueError("Approved bytes do not match input")
        items = self.inventory()
        duplicates = [i for i in items if (i.get("appProperties") or {}).get("sha256") == digest]
        if duplicates:
            if len(duplicates) == 1 and eligible_media(duplicates[0]):
                return duplicates[0], False
            raise ValueError("Duplicate or incomplete upload requires reconciliation")
        used = sum(int(i["quotaBytesUsed"]) for i in items)
        quota = self.quota()
        if used + len(payload) > PROJECT_CAP or int(quota["limit"]) - int(quota["usage"]) - len(payload) < ACCOUNT_RESERVE:
            raise ValueError("Capacity exhausted; no files removed")
        props = {"gta_next": "1", "kind": "media", "sha256": digest,
                 "provenance_id": provenance_id, "protected": "1"}
        boundary = uuid4().hex
        meta = json.dumps({"name": "gta-media-" + digest[:24] + ".mp4", "mimeType": "video/mp4",
                           "appProperties": props}).encode()
        body = (("--" + boundary + "\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n").encode()
                + meta + ("\r\n--" + boundary + "\r\nContent-Type: video/mp4\r\n\r\n").encode()
                + payload + ("\r\n--" + boundary + "--\r\n").encode())
        result = json.loads(self._call(UPLOAD + "?" + urlencode({"uploadType": "multipart", "fields": FIELDS}),
                          method="POST", data=body,
                          headers={"Content-Type": "multipart/related; boundary=" + boundary}))
        if not eligible_media(result) or result["sha256Checksum"] != digest or int(result["size"]) != len(payload):
            raise ValueError("Upload integrity unverified; retain for reconciliation")
        return result, True

    def download_verified(self, item):
        if not eligible_media(item) or not 0 < int(item["size"]) <= MAX_BYTES:
            raise ValueError("Unverified or oversized media")
        data = self._call(API + "/files/" + quote(item["id"], safe="") + "?alt=media", limit=MAX_BYTES)
        if len(data) != int(item["size"]) or hashlib.sha256(data).hexdigest() != item["sha256Checksum"]:
            raise ValueError("Download integrity failure")
        return data
