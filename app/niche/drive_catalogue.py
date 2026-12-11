"""Review-only inventory of explicitly configured Drive media sources."""
import json
import os
import re
from pathlib import Path

BASE = "https://www.googleapis.com/drive/v3"
FIELDS = "nextPageToken,files(id,name,mimeType,size,md5Checksum,parents,capabilities(canDownload))"
FOLDER = "application/vnd.google-apps.folder"
MAX_BYTES = 40 * 1024 * 1024


def list_media(client, query):
    token = None
    for _ in range(20):
        params = {"q": query, "fields": FIELDS, "pageSize": 100,
                  "supportsAllDrives": "true", "includeItemsFromAllDrives": "true"}
        if token:
            params["pageToken"] = token
        response = client.get(BASE + "/files", params=params)
        if response.status_code != 200:
            raise RuntimeError(f"Drive list HTTP {response.status_code}")
        data = response.json()
        yield from data.get("files", [])
        token = data.get("nextPageToken")
        if not token:
            return
    raise RuntimeError("Drive page limit exceeded")


def folder_media(client, root):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", root):
        raise ValueError("Invalid media folder ID")
    response = client.get(BASE + "/files/" + root, params={
        "fields": "id,mimeType,trashed", "supportsAllDrives": "true"})
    if response.status_code != 200:
        raise RuntimeError(f"Drive root HTTP {response.status_code}")
    metadata = response.json()
    if metadata.get("mimeType") != FOLDER or metadata.get("trashed"):
        raise RuntimeError("Drive root is not an active folder")
    pending = [(root, "", 0)]
    visited = set()
    while pending:
        folder, category, depth = pending.pop(0)
        if folder in visited:
            continue
        if depth > 5 or len(visited) >= 60:
            raise RuntimeError("Drive traversal limit exceeded")
        visited.add(folder)
        for item in list_media(client, f"'{folder}' in parents and trashed = false"):
            if item.get("mimeType") == FOLDER:
                pending.append((item["id"], category or item["name"], depth + 1))
            elif item.get("mimeType") == "video/mp4":
                yield dict(item, category=category or "uncategorized")


def legacy_media(client):
    for item in list_media(client, "trashed = false and mimeType = 'video/mp4' and name contains 'gta-media-'"):
        if item.get("name", "").startswith("gta-media-") and item.get("mimeType") == "video/mp4":
            yield dict(item, category="legacy")


def build_catalogue(client, root, *, spooky_client=None):
    if spooky_client is None:
        spooky_client = client
    rows = {}
    sources = {}
    for name, discover in (("spooky", lambda: folder_media(spooky_client, root)),
                           ("legacy", lambda: legacy_media(client))):
        try:
            items = list(discover())
            sources[name] = {"status": "ok", "count": len(items)}
        except (RuntimeError, ValueError) as exc:
            sources[name] = {"status": "error", "reason": str(exc), "count": None}
            continue
        for item in items:
            key = item["id"]
            try:
                size = int(item.get("size") or 0)
            except (TypeError, ValueError):
                size = 0
            if key not in rows:
                rows[key] = {"id": key, "name": item.get("name", ""), "size": size,
                             "md5Checksum": item.get("md5Checksum"),
                             "locations": [], "rights_approved": False,
                             "download_verified": False,
                             "download_eligible": 0 < size <= MAX_BYTES and
                             item.get("capabilities", {}).get("canDownload") is not False}
            rows[key]["locations"].append({"source": name, "category": item["category"]})
    return {"schema_version": 1, "review_only": True, "sources": sources,
            "entries": sorted(rows.values(), key=lambda x: x["id"])}


def save_catalogue(report, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(report, indent=2), encoding="utf-8")
    os.replace(temporary, path)
