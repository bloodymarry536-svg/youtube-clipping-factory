import json
import pytest
from scripts import fresh_candidate_review as stage


def test_previously_acquired_never_downloaded(tmp_path,monkeypatch):
    digest="a"*40
    monkeypatch.setattr(stage,"discover",lambda *args:[{"source_sha1":digest,"title":"Road video"}])
    def no_download(*args):
        raise AssertionError("Previously acquired source must not be downloaded")
    monkeypatch.setattr(stage,"get_bytes",no_download)
    with pytest.raises(ValueError,match="Fewer than two"):
        stage.stage(tmp_path,{"commons-sha1-"+digest},set())
    report=json.loads((tmp_path/"candidates.json").read_text())
    assert report["approved_count"]==report["fresh_count"]==0
    assert report["rejected"][0]["reason"]=="previously_acquired"


def test_candidate_metadata_is_not_approval(tmp_path,monkeypatch):
    monkeypatch.setattr(stage,"discover",lambda *args:[])
    with pytest.raises(ValueError,match="Fewer than two"):
        stage.stage(tmp_path,set(),set())
    report=json.loads((tmp_path/"candidates.json").read_text())
    assert report["mode"]=="review_only" and report["approved_count"]==0
