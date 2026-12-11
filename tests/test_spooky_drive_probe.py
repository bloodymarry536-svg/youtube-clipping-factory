import hashlib
import httpx
import pytest
from app.niche.spooky_drive_probe import inventory, choose, download, authenticate

FOLDER = "application/vnd.google-apps.folder"

def test_inventory_recursive_and_selects_suspense_only():
    from app.niche.spooky_drive_probe import ROOT_ID
    tree = {
        ROOT_ID: [{"id":"s","name":"suspense","mimeType":FOLDER},
                  {"id":"c","name":"chase","mimeType":FOLDER}],
        "s": [{"id":"nested","name":"more","mimeType":FOLDER},
              {"id":"a","name":"a.mp4","mimeType":"video/mp4","size":"10"}],
        "nested": [{"id":"b","name":"b.mp4","mimeType":"video/mp4","size":"12"}],
        "c": [{"id":"c1","name":"c.mp4","mimeType":"video/mp4","size":"13"}],
    }
    def handler(req):
        folder = req.url.params["q"].split("'")[1]
        return httpx.Response(200, json={"files":tree[folder]})
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        entries = inventory(client)
    assert len(entries) == 3
    assert [e["id"] for e in choose(entries)] == ["a","b"]
    with pytest.raises(RuntimeError, match="no local fallback"):
        choose([entries[0]])

def test_download_integrity_and_fail_closed(tmp_path):
    payload = b"sample"
    entry = {"id":"a","size":str(len(payload)),
             "md5Checksum":hashlib.md5(payload, usedforsecurity=False).hexdigest()}
    target = tmp_path / "clip.mp4"
    with httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200,content=payload))) as client:
        assert download(client,entry,target) == hashlib.sha256(payload).hexdigest()
        assert target.read_bytes() == payload
        with pytest.raises(RuntimeError, match="checksum mismatch"):
            download(client,dict(entry,md5Checksum="wrong"),tmp_path/"bad.mp4")
    assert not (tmp_path/"bad.mp4").exists()
    assert not (tmp_path/"bad.partial").exists()

def test_auth_failure_does_not_disclose_response(monkeypatch):
    for name in ("DRIVE_CLIENT_ID","DRIVE_CLIENT_SECRET","DRIVE_REFRESH_TOKEN"):
        monkeypatch.setenv(name,"private-value")
    with httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(400,text="private-value"))) as client:
        with pytest.raises(RuntimeError,match="^Drive token refresh failed: HTTP 400$"):
            authenticate(client)


def test_direct_access_diagnostics_distinguish_listing_from_permission():
    from app.niche.spooky_drive_probe import access_diagnostics, ROOT_ID, SUSPENSE_ID, KNOWN_CLIPS
    def handler(req):
        file_id = req.url.path.rsplit("/", 1)[-1]
        if file_id == "files":
            return httpx.Response(200, json={"files":[]})
        if file_id == ROOT_ID:
            return httpx.Response(200, json={"mimeType":FOLDER,"trashed":False})
        if file_id == SUSPENSE_ID:
            return httpx.Response(200, json={"mimeType":FOLDER,"parents":[ROOT_ID],"trashed":False})
        if file_id == KNOWN_CLIPS[0]:
            return httpx.Response(200, json={"mimeType":"video/mp4","parents":[SUSPENSE_ID],
                "capabilities":{"canDownload":True},"trashed":False})
        return httpx.Response(404, json={"error":{"message":"private response"}})
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = access_diagnostics(client)
    assert result["library"]["http"] == 200
    assert result["suspense"]["expected_parent"] is True
    assert result["clip_1"]["can_download"] is True
    assert result["clip_2"] == {"http":404}
    assert result["suspense_children"]["mp4_count"] == 0
    assert "private response" not in str(result)


def test_account_diagnostics_masks_email():
    from app.niche.spooky_drive_probe import account_diagnostics
    def handler(req):
        assert req.url.path.endswith("/about")
        assert req.url.params["fields"] == "user(emailAddress)"
        return httpx.Response(200, json={"user":{"emailAddress":"example@gmail.com"}})
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = account_diagnostics(client)
    assert result == {"http":200,"masked_email":"ex***@gmail.com"}
    assert "example@gmail.com" not in str(result)

def test_account_diagnostics_handles_denied_access():
    from app.niche.spooky_drive_probe import account_diagnostics
    with httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(403,text="private"))) as client:
        assert account_diagnostics(client) == {"http":403}


def test_legacy_control_downloads_only_matching_media(tmp_path, monkeypatch):
    from app.niche import spooky_drive_probe as module
    payload = b"legacy"
    def handler(req):
        if req.url.path.endswith("/files"):
            assert "gta-media-" in req.url.params["q"]
            return httpx.Response(200, json={"files":[
                {"id":"wrong","name":"private.mp4","mimeType":"video/mp4","size":"6"},
                {"id":"legacy","name":"gta-media-test.mp4","mimeType":"video/mp4","size":"6"}]})
        assert req.url.path.endswith("/legacy")
        assert req.url.params["alt"] == "media"
        return httpx.Response(200, content=payload)
    monkeypatch.setattr(module, "probe", lambda path: {"duration": 3})
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = module.legacy_control(client, tmp_path)
    assert result["visible_count"] == 1
    assert result["download_verified"] is True
    assert result["sha256"] == hashlib.sha256(payload).hexdigest()
    assert not (tmp_path / "legacy-control.mp4").exists()


def test_legacy_control_empty_inventory(tmp_path):
    from app.niche.spooky_drive_probe import legacy_control
    with httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200,json={"files":[]}))) as client:
        result = legacy_control(client, tmp_path)
    assert result["visible_count"] == 0
    assert result["download_verified"] is False


def test_service_account_auth_uses_readonly_scope(monkeypatch):
    import json
    from types import SimpleNamespace
    from google.oauth2 import service_account
    from app.niche.spooky_drive_probe import authenticate_service_account
    info = {"type":"service_account","client_email":"gta-media-reader@mindful-coder-516504-t3.iam.gserviceaccount.com","token_uri":"https://oauth2.googleapis.com/token","private_key":"-----BEGIN PRIVATE KEY-----\nmock\n-----END PRIVATE KEY-----\n"}
    monkeypatch.setenv("DRIVE_SERVICE_ACCOUNT_JSON",json.dumps(info))
    def create(value, *, scopes):
        assert value == info
        assert scopes == ["https://www.googleapis.com/auth/drive.readonly"]
        return SimpleNamespace(token="test-token",refresh=lambda request: None)
    monkeypatch.setattr(service_account.Credentials,"from_service_account_info",create)
    with httpx.Client() as client:
        authenticate_service_account(client)
        assert client.headers["Authorization"] == "Bearer test-token"


def test_service_account_invalid_secret_is_redacted(monkeypatch):
    from app.niche.spooky_drive_probe import authenticate_service_account
    monkeypatch.setenv("DRIVE_SERVICE_ACCOUNT_JSON","private-value")
    with httpx.Client() as client:
        with pytest.raises(RuntimeError,match="^Service account authentication failed: INVALID_JSON$"):
            authenticate_service_account(client)
        assert "Authorization" not in client.headers


@pytest.mark.parametrize("value,code", [
    ("", "SECRET_MISSING"),
    ("not-json", "INVALID_JSON"),
    ("[]", "JSON_NOT_OBJECT"),
    ('{"web":{}}', "WRONG_CREDENTIAL_TYPE"),
    ('{"type":"service_account"}', "READER_EMAIL_MISMATCH"),
    ('{"type":"service_account","client_email":"gta-media-reader@mindful-coder-516504-t3.iam.gserviceaccount.com"}', "TOKEN_URI_MISMATCH"),
])
def test_service_account_preflight_failure_categories(monkeypatch, value, code):
    from app.niche.spooky_drive_probe import authenticate_service_account
    monkeypatch.setenv("DRIVE_SERVICE_ACCOUNT_JSON", value)
    with httpx.Client() as client:
        with pytest.raises(RuntimeError, match="^Service account authentication failed: " + code + "$"):
            authenticate_service_account(client)
        assert "Authorization" not in client.headers


def test_service_account_refresh_failure_redacts_description(monkeypatch):
    import json
    from types import SimpleNamespace
    from google.oauth2 import service_account
    from google.auth.exceptions import RefreshError
    from app.niche.spooky_drive_probe import authenticate_service_account
    info = {"type":"service_account","client_email":"gta-media-reader@mindful-coder-516504-t3.iam.gserviceaccount.com","token_uri":"https://oauth2.googleapis.com/token","private_key":"-----BEGIN PRIVATE KEY-----\nmock\n-----END PRIVATE KEY-----\n"}
    monkeypatch.setenv("DRIVE_SERVICE_ACCOUNT_JSON", json.dumps(info))
    def refresh(request):
        raise RefreshError("sensitive details", {"error":"invalid_grant","error_description":"private material"})
    monkeypatch.setattr(service_account.Credentials,"from_service_account_info",lambda *a,**k: SimpleNamespace(refresh=refresh))
    with httpx.Client() as client:
        with pytest.raises(RuntimeError,match="^Service account authentication failed: TOKEN_REJECTED_invalid_grant$"):
            authenticate_service_account(client)
        assert "Authorization" not in client.headers
