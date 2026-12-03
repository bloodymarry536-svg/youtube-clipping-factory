"""Manual smoke test; retains one tiny app-created file; no deletion or publishing."""
import hashlib
import json
import os
import sys
import uuid
from urllib.error import HTTPError
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen

API = "https://www.googleapis.com/drive/v3"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
SCOPE = "https://www.googleapis.com/auth/drive.file"
CAP = 5_000_000_000
RESERVE = 2_000_000_000


def check_capacity(quota, project_bytes, incoming):
    if min(project_bytes, incoming) < 0:
        raise ValueError("Invalid size")
    if project_bytes + incoming > CAP:
        raise ValueError("Project storage cap reached")
    if int(quota["limit"]) - int(quota["usage"]) - incoming < RESERVE:
        raise ValueError("Account storage reserve would be breached")


def request(url, *, data=None, headers=None, method=None):
    with urlopen(Request(url, data=data, headers=headers or {}, method=method),
                 timeout=30) as response:
        return response.read(1_000_001)


def run():
    credentials = {key: os.environ.get("DRIVE_" + key.upper(), "").strip()
                   for key in ("client_id", "client_secret", "refresh_token")}
    for key, value in credentials.items():
        if not value or any(ch.isspace() for ch in value):
            print("Invalid or missing secret format: DRIVE_" + key.upper(), flush=True)
            raise ValueError("Missing or malformed credential")
    if not credentials["client_id"].endswith(".apps.googleusercontent.com"):
        print("Invalid DRIVE_CLIENT_ID suffix", flush=True)
        raise ValueError("Malformed client ID")
    print("Stage: OAuth access token renewal", flush=True)
    token = json.loads(request("https://oauth2.googleapis.com/token",
        data=urlencode({**credentials, "grant_type": "refresh_token"}).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded"}))
    if set(token.get("scope", "").split()) != {SCOPE}:
        raise ValueError("Expected only drive.file scope; use a dedicated OAuth client")
    auth = {"Authorization": "Bearer " + token["access_token"]}
    print("Stage: Drive account quota", flush=True)
    quota = json.loads(request(API + "/about?fields=storageQuota", headers=auth))["storageQuota"]
    # Count all files tagged by this dedicated app, including retained smoke files.
    print("Stage: Project inventory", flush=True)
    total = 0
    params = {"q": "appProperties has { key='gta_next' and value='1' }",
              "fields": "nextPageToken,files(size)", "pageSize": 100}
    for _ in range(100):
        page = json.loads(request(API + "/files?" + urlencode(params), headers=auth))
        total += sum(int(item.get("size", 0)) for item in page["files"])
        if not page.get("nextPageToken"):
            break
        params["pageToken"] = page["nextPageToken"]
    else:
        raise ValueError("Catalogue too large to validate safely")
    payload = ("GTA NEXT Drive test " + uuid.uuid4().hex).encode()
    check_capacity(quota, total, len(payload))
    boundary = uuid.uuid4().hex
    meta = json.dumps({"name": "gta-next-storage-test-" + boundary + ".txt",
                       "appProperties": {"gta_next": "1",
                                         "sha256": hashlib.sha256(payload).hexdigest()}}).encode()
    body = (("--" + boundary + "\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n").encode()
            + meta + ("\r\n--" + boundary + "\r\nContent-Type: text/plain\r\n\r\n").encode()
            + payload + ("\r\n--" + boundary + "--\r\n").encode())
    print("Stage: Tiny test upload", flush=True)
    file_id = json.loads(request(UPLOAD + "?uploadType=multipart&fields=id",
        data=body, headers={**auth, "Content-Type": "multipart/related; boundary=" + boundary}))["id"]
    print("Stage: Download and byte integrity", flush=True)
    downloaded = request(API + "/files/" + quote(file_id, safe="") + "?alt=media", headers=auth)
    if downloaded != payload:
        raise ValueError("Download integrity failure")
    print("PASS: OAuth refresh, quota check, upload, download and byte integrity.")
    print("One tiny test file retained; no files deleted.")


if __name__ == "__main__":
    try:
        run()
    except HTTPError as exc:
        # Only report known OAuth error identifiers, never response bodies.
        try:
            code = json.loads(exc.read(8192)).get("error")
        except (ValueError, OSError, AttributeError):
            code = None
        allowed = ("invalid_client", "invalid_grant", "unauthorized_client", "invalid_request", "access_denied", "invalid_scope")
        print("Drive smoke failed: HTTP", exc.code, code if code in allowed else "", file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        # Never print exception details that could contain credentials.
        print("Drive smoke failed:", type(exc).__name__, file=sys.stderr)
        sys.exit(1)
