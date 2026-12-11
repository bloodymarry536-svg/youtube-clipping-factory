"""Bounded, review-only Drive download and playback probe. Never grants media rights."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

import httpx

ROOT_ID = "1HOwLf9dvXQ9OxybI76cgfwHpL8Uf1cae"
CATEGORIES = ("openers", "investigation", "chase", "suspense", "reveals", "transitions")
BASE = "https://www.googleapis.com/drive/v3"
MAX_BYTES = 40 * 1024 * 1024
SUSPENSE_ID = "18s4s2NNm55jCInxQgr3IgM_W9CFcsx1G"
KNOWN_CLIPS = ("1B84T3aPp_cx4LNqFmP1e6nlpRJnebOkT", "1DEnO9muffKAH-9_54M9GseK5VH4LoT9P")


def authenticate(client):
    names = ("DRIVE_CLIENT_ID", "DRIVE_CLIENT_SECRET", "DRIVE_REFRESH_TOKEN")
    if not all(os.environ.get(n) for n in names):
        raise RuntimeError("Drive OAuth credentials are missing")
    response = client.post("https://oauth2.googleapis.com/token", data={
        "client_id": os.environ[names[0]], "client_secret": os.environ[names[1]],
        "refresh_token": os.environ[names[2]], "grant_type": "refresh_token"})
    if response.status_code != 200:
        raise RuntimeError(f"Drive token refresh failed: HTTP {response.status_code}")
    token = response.json().get("access_token")
    if not token:
        raise RuntimeError("Drive token refresh returned no access token")
    client.headers["Authorization"] = "Bearer " + token
    # Report only known Drive scope names, not the token or account identity.
    scope = response.json().get("scope", "")
    allowed = {"drive", "drive.readonly", "drive.file", "drive.metadata", "drive.metadata.readonly"}
    scopes = [x.rsplit("/", 1)[-1] for x in scope.split() if x.startswith("https://www.googleapis.com/auth/")]
    print("Granted Drive scopes:", sorted(set(scopes) & allowed) or "not reported")


def authenticate_service_account(client):
    """Report safe, actionable failure categories without logging credential values."""
    from google.oauth2 import service_account
    from google.auth.transport.requests import Request
    from google.auth.exceptions import RefreshError, TransportError

    def fail(code):
        raise RuntimeError("Service account authentication failed: " + code) from None

    raw = os.environ.get("DRIVE_SERVICE_ACCOUNT_JSON", "").strip()
    if not raw:
        fail("SECRET_MISSING")
    try:
        info = json.loads(raw)
    except (ValueError, TypeError):
        fail("INVALID_JSON")
    if not isinstance(info, dict):
        fail("JSON_NOT_OBJECT")
    if info.get("type") != "service_account":
        fail("WRONG_CREDENTIAL_TYPE")
    if info.get("client_email") != "gta-media-reader@mindful-coder-516504-t3.iam.gserviceaccount.com":
        fail("READER_EMAIL_MISMATCH")
    if info.get("token_uri") != "https://oauth2.googleapis.com/token":
        fail("TOKEN_URI_MISMATCH")
    if not isinstance(info.get("private_key"), str) or not info["private_key"].strip():
        fail("PRIVATE_KEY_MISSING")
    if not info["private_key"].startswith("-----BEGIN PRIVATE KEY-----") or "-----END PRIVATE KEY-----" not in info["private_key"]:
        fail("PRIVATE_KEY_FORMAT")
    try:
        credentials = service_account.Credentials.from_service_account_info(
            info, scopes=["https://www.googleapis.com/auth/drive.readonly"])
    except (ValueError, TypeError, KeyError):
        fail("PRIVATE_KEY_OR_CREDENTIAL_FIELDS_INVALID")
    except Exception:
        fail("CREDENTIAL_CONSTRUCTION_FAILED")
    try:
        credentials.refresh(Request())
    except RefreshError as exc:
        # Allowlist OAuth error identifiers only, never descriptions or raw payloads.
        known = {"invalid_grant", "invalid_client", "unauthorized_client", "invalid_scope",
                 "access_denied", "disabled_client", "invalid_request", "temporarily_unavailable"}
        code = next((a.get("error") for a in exc.args
                     if isinstance(a, dict) and isinstance(a.get("error"), str)
                     and a["error"] in known), None)
        fail("TOKEN_REJECTED_" + code if code else "TOKEN_REJECTED")
    except TransportError:
        fail("TOKEN_TRANSPORT_FAILED")
    except Exception:
        fail("TOKEN_REFRESH_FAILED")
    if not credentials.token:
        fail("TOKEN_MISSING")
    client.headers["Authorization"] = "Bearer " + credentials.token
    print("Spooky authentication: dedicated service account (drive.readonly)", flush=True)


def children(client, folder):
    token = None
    for _ in range(20):
        params = {"q": f"'{folder}' in parents and trashed = false",
                  "fields": "nextPageToken,files(id,name,mimeType,size,md5Checksum)",
                  "pageSize": 100, "supportsAllDrives": "true",
                  "includeItemsFromAllDrives": "true"}
        if token:
            params["pageToken"] = token
        response = client.get(BASE + "/files", params=params)
        if response.status_code != 200:
            raise RuntimeError(f"Drive listing failed: HTTP {response.status_code}")
        data = response.json()
        yield from data.get("files", [])
        token = data.get("nextPageToken")
        if not token:
            return
    raise RuntimeError("Drive listing exceeded bounded page limit")


def inventory(client, root=ROOT_ID):
    result = []
    pending = [(root, "", 0)]
    visited = set()
    while pending:
        folder, category, depth = pending.pop(0)
        if folder in visited:
            continue
        visited.add(folder)
        if len(visited) > 60 or depth > 5:
            raise RuntimeError("Drive folder traversal exceeded limit")
        for entry in children(client, folder):
            if entry["mimeType"] == "application/vnd.google-apps.folder":
                if category or entry["name"] in CATEGORIES:
                    pending.append((entry["id"], category or entry["name"], depth + 1))
            elif category and entry["mimeType"] == "video/mp4":
                result.append(dict(entry, category=category))
    return sorted(result, key=lambda x: (x["category"], x["name"], x["id"]))


def account_diagnostics(client):
    """Return a masked identity hint; do not print full account addresses."""
    response = client.get(BASE + "/about", params={"fields": "user(emailAddress)"})
    result = {"http": response.status_code}
    if response.status_code == 200:
        email = response.json().get("user", {}).get("emailAddress", "")
        local, sep, domain = email.partition("@")
        result["masked_email"] = (local[:2] + "***@" + domain
                                  if sep and local and domain else "not reported")
    return result


def access_diagnostics(client):
    """Probe only the known library and clips; never expose account email or tokens."""
    results = {}
    for label, file_id in (("library", ROOT_ID), ("suspense", SUSPENSE_ID),
                           ("clip_1", KNOWN_CLIPS[0]), ("clip_2", KNOWN_CLIPS[1])):
        response = client.get(BASE + "/files/" + file_id, params={
            "supportsAllDrives": "true",
            "fields": "id,mimeType,parents,trashed,size,capabilities(canDownload)"})
        item = {"http": response.status_code}
        if response.status_code == 200:
            data = response.json()
            item.update(mime_type=data.get("mimeType"), trashed=data.get("trashed"),
                        expected_parent=(ROOT_ID if label == "suspense" else SUSPENSE_ID)
                        in data.get("parents", []) if label != "library" else None,
                        can_download=data.get("capabilities", {}).get("canDownload"))
        results[label] = item
    # Compare parent listing to direct metadata access.
    for label, folder in (("library_children", ROOT_ID), ("suspense_children", SUSPENSE_ID)):
        try:
            entries = list(children(client, folder))
            results[label] = {"count": len(entries),
                              "mp4_count": sum(x.get("mimeType") == "video/mp4" for x in entries),
                              "folder_count": sum(x.get("mimeType") == "application/vnd.google-apps.folder" for x in entries)}
        except RuntimeError as exc:
            results[label] = {"error": str(exc)}
    print("Drive access diagnostics:", json.dumps(results, sort_keys=True), flush=True)
    return results


def choose(entries):
    eligible = [x for x in entries if x.get("category") == "suspense"
                and 0 < int(x.get("size") or 0) <= MAX_BYTES]
    if len(eligible) < 2:
        raise RuntimeError("Need two bounded suspense MP4s; no local fallback")
    return eligible[:2]


def download(client, entry, target):
    partial = target.with_suffix(".partial")
    digest = hashlib.sha256()
    md5 = hashlib.md5(usedforsecurity=False)
    size = 0
    try:
        with client.stream("GET", BASE + "/files/" + entry["id"],
                           params={"alt": "media", "supportsAllDrives": "true"}) as response:
            if response.status_code != 200:
                raise RuntimeError(f"Drive download failed: HTTP {response.status_code}")
            with partial.open("wb") as out:
                for block in response.iter_bytes():
                    size += len(block)
                    if size > MAX_BYTES:
                        raise RuntimeError("Download exceeded byte limit")
                    digest.update(block)
                    md5.update(block)
                    out.write(block)
        if size != int(entry["size"]):
            raise RuntimeError("Drive size mismatch")
        if entry.get("md5Checksum") and md5.hexdigest() != entry["md5Checksum"]:
            raise RuntimeError("Drive checksum mismatch")
        partial.replace(target)
        return digest.hexdigest()
    finally:
        partial.unlink(missing_ok=True)


def legacy_control(client, out):
    """Test app-visible legacy media independently of the spooky folder."""
    response = client.get(BASE + "/files", params={
        "q": "trashed = false and mimeType = 'video/mp4' and name contains 'gta-media-'",
        "fields": "nextPageToken,files(id,name,mimeType,size,md5Checksum)",
        "pageSize": 100, "supportsAllDrives": "true", "includeItemsFromAllDrives": "true"})
    result = {"http": response.status_code, "download_verified": False}
    if response.status_code != 200:
        return result
    data = response.json()
    entries = [e for e in data.get("files", []) if e.get("name", "").startswith("gta-media-")
               and e.get("mimeType") == "video/mp4"]
    result.update(visible_count=len(entries), more_pages=bool(data.get("nextPageToken")))
    eligible = [e for e in entries if 0 < int(e.get("size") or 0) <= MAX_BYTES]
    if not eligible:
        return result
    target = out / "legacy-control.mp4"
    try:
        sha = download(client, eligible[0], target)
        result.update(download_verified=True, sha256=sha)
        result["video"] = probe(target)
    except (RuntimeError, subprocess.SubprocessError, ValueError, KeyError, httpx.HTTPError) as exc:
        result["error_type"] = type(exc).__name__
    finally:
        target.unlink(missing_ok=True)
    return result


def probe(path):
    result = subprocess.run(["ffprobe", "-v", "error", "-show_streams",
                             "-show_format", "-of", "json", str(path)],
                            capture_output=True, text=True, check=True, timeout=20)
    data = json.loads(result.stdout)
    video = next((s for s in data["streams"] if s["codec_type"] == "video"), None)
    if not video or float(data["format"]["duration"]) < 2:
        raise RuntimeError("Invalid or too short video")
    return {"width": video["width"], "height": video["height"],
            "duration": float(data["format"]["duration"]),
            "fps": video["avg_frame_rate"]}


def run(out):
    out.mkdir(parents=True, exist_ok=True)
    records = []
    root = os.environ.get("SPOOKY_DRIVE_ROOT_ID") or ROOT_ID
    from app.niche.drive_catalogue import build_catalogue, save_catalogue
    with httpx.Client(timeout=httpx.Timeout(45, connect=15)) as legacy, httpx.Client(
            timeout=httpx.Timeout(45, connect=15)) as spooky:
        authenticate(legacy)
        diagnostics = {"legacy_account": account_diagnostics(legacy),
                       "legacy_control": legacy_control(legacy, out)}
        save_catalogue(diagnostics, out / "access-diagnostics.json")
        try:
            authenticate_service_account(spooky)
        except RuntimeError as exc:
            diagnostics["spooky_auth"] = {"status": "error", "reason": str(exc)}
            save_catalogue(diagnostics, out / "access-diagnostics.json")
            raise
        diagnostics["spooky_auth"] = "service_account"
        diagnostics["spooky_access"] = access_diagnostics(spooky)
        save_catalogue(diagnostics, out / "access-diagnostics.json")
        catalogue = build_catalogue(legacy, root, spooky_client=spooky)
        save_catalogue(catalogue, out / "drive-catalogue.json")
        print("Drive catalogue sources:", json.dumps(catalogue["sources"]), flush=True)
        entries = inventory(spooky, root=root)
        print("Drive MP4 inventory:", len(entries), flush=True)
        for index, entry in enumerate(choose(entries)):
            path = out / f"source-{index}.mp4"
            sha = download(spooky, entry, path)
            records.append({"id": entry["id"], "name": entry["name"],
                            "category": entry["category"], "sha256": sha,
                            "source": path.name, **probe(path)})
    # A playback proof, not a publication candidate or rights approval.
    result = out / "drive-playback-proof.mp4"
    subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                    "-i", str(out / "source-0.mp4"), "-i", str(out / "source-1.mp4"),
                    "-filter_complex",
                    "[0:v]trim=duration=2,setpts=PTS-STARTPTS,scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,setsar=1,fps=30,format=yuv420p[a];"
                    "[1:v]trim=duration=2,setpts=PTS-STARTPTS,scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,setsar=1,fps=30,format=yuv420p[b];"
                    "[a][b]concat=n=2:v=1:a=0[v]",
                    "-map", "[v]", "-an", "-c:v", "libx264", "-threads", "2",
                    "-preset", "fast", str(result)], check=True, timeout=120)
    report = {"mode": "review_only", "root_id": root, "inventory_count": len(entries),
              "selected": records, "output": probe(result), "rights_approved": False,
              "publication": False}
    (out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    run(parser.parse_args().out)
