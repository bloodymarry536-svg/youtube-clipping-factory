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
