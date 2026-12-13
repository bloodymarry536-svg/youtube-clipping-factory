import json

from app.niche.media_maintenance import write_media_report


def test_report_preserves_optional_and_blocking_gaps(tmp_path):
    manifest = {"date": "2026-12-12", "items": [
        {"card": {"id": "a", "title": "Story"}, "media_gaps": [
            {"kind": "sfx", "status": "anchor_unavailable", "cue": "door slam", "beat": 2, "blocking": False},
            {"kind": "bg_music", "status": "library_empty", "substitute": "generated music bed", "blocking": False},
            {"kind": "clip", "status": "weak_filename_match", "substitute": "street.mp4", "blocking": False},
        ]}], "rejected": [
        {"card": {"id": "b", "title": "Rejected"}, "media_gaps": [
            {"kind": "clip", "status": "selection_failed", "blocking": True},
        ]}]}
    result = write_media_report(tmp_path, manifest)
    assert result["counts_by_kind"] == {"sfx": 1, "bg_music": 1, "clip": 2}
    assert result["counts_by_status"]["anchor_unavailable"] == 1
    assert result["entries"][0]["cue"] == "door slam"
    assert result["entries"][0]["candidate_status"] == "rendered"
    assert result["entries"][-1]["candidate_status"] == "rejected"
    assert result["entries"][-1]["blocking"] is True
    assert result["publication"] is False and result["rights_approved"] is False
    assert json.loads((tmp_path / "media-maintenance.json").read_text()) == result


def test_empty_report_is_valid(tmp_path):
    result = write_media_report(tmp_path, {"items": [], "rejected": []})
    assert result["entries"] == []
    assert result["counts_by_kind"] == {}
    assert (tmp_path / "media-maintenance.json").is_file()
