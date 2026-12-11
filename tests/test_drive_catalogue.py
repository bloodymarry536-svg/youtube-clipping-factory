import httpx
from app.niche.drive_catalogue import build_catalogue, FOLDER, save_catalogue
import json


def test_inaccessible_spooky_does_not_hide_paginated_legacy(tmp_path):
    def handler(req):
        if req.url.path.endswith("/root"):
            return httpx.Response(404)
        item = {"id": "a", "name": "gta-media-a.mp4", "mimeType": "video/mp4", "size": "10"}
        if req.url.params.get("pageToken"):
            return httpx.Response(200, json={"files": [dict(item, id="b")]})
        return httpx.Response(200, json={"files": [item], "nextPageToken": "next"})
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = build_catalogue(client, "root")
    assert result["sources"]["spooky"]["status"] == "error"
    assert result["sources"]["legacy"]["count"] == 2
    assert len(result["entries"]) == 2
    assert all(not e["rights_approved"] and not e["download_verified"] for e in result["entries"])
    save_catalogue(result, tmp_path / "catalogue.json")
    assert json.loads((tmp_path / "catalogue.json").read_text()) == result


def test_flexible_folder_and_duplicate_location():
    clip = {"id": "clip", "name": "gta-media-clip.mp4", "mimeType": "video/mp4", "size": "20",
            "capabilities": {"canDownload": False}}
    def handler(req):
        if req.url.path.endswith("/root"):
            return httpx.Response(200, json={"mimeType": FOLDER})
        q = req.url.params["q"]
        if q.startswith("'root'"):
            return httpx.Response(200, json={"files": [{"id": "new", "name": "new-category", "mimeType": FOLDER}]})
        return httpx.Response(200, json={"files": [clip]})
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = build_catalogue(client, "root")
    assert len(result["entries"]) == 1
    entry = result["entries"][0]
    assert entry["locations"] == [{"source":"spooky","category":"new-category"},
                                  {"source":"legacy","category":"legacy"}]
    assert not entry["download_eligible"]


def test_separate_identities_for_each_source():
    def legacy_handler(req):
        assert "gta-media-" in req.url.params["q"]
        assert req.headers["Authorization"] == "Bearer legacy"
        return httpx.Response(200, json={"files":[{"id":"old","name":"gta-media-old.mp4","mimeType":"video/mp4","size":"10"}]})
    def spooky_handler(req):
        assert req.headers["Authorization"] == "Bearer reader"
        if req.url.path.endswith("/root"):
            return httpx.Response(200,json={"mimeType":FOLDER})
        assert req.url.params["q"].startswith("'root'")
        return httpx.Response(200,json={"files":[{"id":"new","name":"spooky.mp4","mimeType":"video/mp4","size":"20"}]})
    with httpx.Client(transport=httpx.MockTransport(legacy_handler),headers={"Authorization":"Bearer legacy"}) as legacy, httpx.Client(transport=httpx.MockTransport(spooky_handler),headers={"Authorization":"Bearer reader"}) as spooky:
        result = build_catalogue(legacy,"root",spooky_client=spooky)
    assert result["sources"] == {"spooky":{"status":"ok","count":1},"legacy":{"status":"ok","count":1}}
    assert all(not item["rights_approved"] for item in result["entries"])
