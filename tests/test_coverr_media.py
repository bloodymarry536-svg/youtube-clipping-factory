import json
import pytest
from app.niche import coverr_media as media


@pytest.fixture(autouse=True)
def no_publish(monkeypatch):
    monkeypatch.setenv("YOUTUBE_UPLOAD_ENABLED", "false")
    monkeypatch.setenv("YOUTUBE_PUBLIC_AUTOPUBLISH_ENABLED", "false")


def row(id, **overrides):
    return dict(id=id, title="Night traffic", is_vertical=True,
                is_premium=False, is_ai_generated=False,
                urls={"mp4_download": "https://storage.coverr.co/videos/" + id + "/download"},
                **overrides)


def test_publish_mode_refused(monkeypatch, tmp_path):
    monkeypatch.setenv("YOUTUBE_UPLOAD_ENABLED", "true")
    with pytest.raises(ValueError, match="non-publishing"):
        media.stage(["traffic"], tmp_path, "test")


def test_stage_bounded_and_no_false_approval(tmp_path):
    calls = []
    def fetch(url, **kwargs):
        calls.append((url, kwargs))
        if url.startswith(media.API):
            return json.dumps({"hits": [row(str(i)) for i in range(8)]}).encode()
        assert "key" not in kwargs
        return url.encode()
    def probe(path):
        return {"streams": [{"codec_type": "video", "width": 1080, "height": 1920}],
                "format": {"duration": 5}}
    records = media.stage(["traffic"], tmp_path, "test", fetch=fetch, probe=probe)
    assert len(records) == 3
    assert len(calls) == 4
    assert all(r["drive_verified"] is False and r["illustrative_only"] for r in records)
    assert all(r["status"] == "pending_visual_and_asset_rights_review" for r in records)
    assert json.loads((tmp_path / "review.json").read_text()) == records


def test_rejected_downloads_still_count_against_budget(tmp_path):
    calls = []
    def fetch(url, **kwargs):
        if url.startswith(media.API):
            return json.dumps({"hits": [row(str(i)) for i in range(8)]}).encode()
        calls.append(url)
        return b"same bytes"
    def probe(path):
        return {"streams": [{"codec_type": "video", "width": 320, "height": 240}],
                "format": {"duration": 1}}
    assert media.stage(["traffic"], tmp_path, "test", fetch=fetch, probe=probe) == []
    assert len(calls) == 3
    assert not list(tmp_path.glob("*.mp4"))


def test_search_rejects_premium_and_unapproved_hosts():
    good = row("good")
    premium = dict(row("premium"), is_premium=True)
    ai = dict(row("ai"), is_ai_generated=True)
    unknown = dict(row("unknown"), is_premium=None)
    sponsored = dict(row("sponsored"), is_sponsored=True)
    bad = dict(row("bad"), urls={"mp4_download": "https://example.invalid/video"})
    def fetch(*args, **kwargs):
        return json.dumps({"hits": [premium, ai, unknown, sponsored, bad, good, good]}).encode()
    assert [r[0]["id"] for r in media.candidates(["traffic"], "test", fetch=fetch)] == ["good"]


def test_search_budget():
    calls = []
    def fetch(*args, **kwargs):
        calls.append(args[0])
        return b'{"hits":[]}'
    assert list(media.candidates([str(i) for i in range(20)], "test", fetch=fetch)) == []
    assert len(calls) == 6

def test_reviewed_handoff(monkeypatch, tmp_path):
    import hashlib
    monkeypatch.chdir(tmp_path)
    for k in ("NICHE_COVERR_REVIEWED", "NICHE_ADAPTIVE_EDIT", "NICHE_CONTEXT_VISUALS"):
        monkeypatch.setenv(k, "1")
    monkeypatch.delenv("NICHE_REQUIRE_TWO_FRESH", raising=False)
    root = tmp_path / "stage"
    root.mkdir()
    source = root / "night.mp4"
    source.write_bytes(b"synthetic test fixture, not real footage")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    (root / "review.json").write_text(json.dumps([dict(provider="coverr", source_id="night",
        asset_name="night.mp4", sha256=digest, title="Night car")]))
    review = tmp_path / "approvals.json"
    approval = dict(sha256=digest, visual_approved=True, asset_rights_reviewed=True,
        reviewer="test fixture", concepts=["car"], creator="Not listed",
        page="https://coverr.co/videos/night")
    review.write_text(json.dumps(dict(mode="human_review", assets={"night": approval})))
    monkeypatch.setenv("NICHE_COVERR_STAGE_DIR", str(root))
    monkeypatch.setenv("NICHE_COVERR_APPROVALS", str(review))
    pool = tmp_path / "out" / "sample" / "broll"
    records = media.prepare_for_render("A car driving down the street.", pool)
    assert len(records) == 1
    record = records[0]
    clip = pool / record["asset_name"]
    assert media.verified_local_record(clip, record, pool)
    assert record["drive_verified"] is False and record["uploaded_this_run"] is False
    assert json.loads((pool.parent / "provenance.json").read_text())["assets"] == records
    clip.write_bytes(b"changed")
    assert not media.verified_local_record(clip, record, pool)
    approval["asset_rights_reviewed"] = False
    review.write_text(json.dumps(dict(mode="human_review", assets={"night": approval})))
    with pytest.raises(ValueError, match="Invalid or stale"):
        media.prepare_for_render("A car driving down the street.", pool)
    assert not clip.exists()
    assert not (pool.parent / "provenance.json").exists()


def test_integration_guard(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    for k in ("NICHE_COVERR_REVIEWED", "NICHE_ADAPTIVE_EDIT", "NICHE_CONTEXT_VISUALS"):
        monkeypatch.setenv(k, "1")
    monkeypatch.delenv("NICHE_REQUIRE_TWO_FRESH", raising=False)
    with pytest.raises(ValueError, match="isolated"):
        media.integration_guard(tmp_path / "assets" / "broll")
    monkeypatch.setenv("NICHE_REQUIRE_TWO_FRESH", "1")
    with pytest.raises(ValueError, match="mandatory fresh quota"):
        media.integration_guard(tmp_path / "out" / "broll")
