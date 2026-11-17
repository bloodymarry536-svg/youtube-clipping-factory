import pytest

from app.render import RenderError, validate_manifest


def valid_manifest(tmp_path):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"placeholder")
    return {
        "job_id": "test-1",
        "source_file": str(source),
        "output_dir": str(tmp_path / "out"),
        "start_seconds": 5,
        "end_seconds": 35,
        "creator": "Channel owner",
        "evidence_reference": "permission-record-001",
        "rights": {
            "capture": True, "edit": True,
            "reupload": True, "monetize": True,
        },
    }


def test_manifest_requires_all_rights(tmp_path):
    manifest = valid_manifest(tmp_path)
    manifest["rights"]["monetize"] = False
    with pytest.raises(RenderError, match="Rights gate failed"):
        validate_manifest(manifest)


def test_manifest_requires_evidence(tmp_path):
    manifest = valid_manifest(tmp_path)
    manifest["evidence_reference"] = ""
    with pytest.raises(RenderError, match="evidence_reference"):
        validate_manifest(manifest)


def test_manifest_rejects_missing_local_source(tmp_path):
    manifest = valid_manifest(tmp_path)
    manifest["source_file"] = str(tmp_path / "missing.mp4")
    with pytest.raises(RenderError, match="does not exist"):
        validate_manifest(manifest)


@pytest.mark.parametrize("start,end", [(-1, 20), (10, 10), (0, 181)])
def test_manifest_rejects_invalid_clip_window(tmp_path, start, end):
    manifest = valid_manifest(tmp_path)
    manifest["start_seconds"] = start
    manifest["end_seconds"] = end
    with pytest.raises(RenderError, match="Clip window"):
        validate_manifest(manifest)


def test_valid_manifest_is_accepted(tmp_path):
    manifest = valid_manifest(tmp_path)
    source, output_dir, start, end = validate_manifest(manifest)
    assert source.name == "source.mp4"
    assert output_dir.name == "out"
    assert (start, end) == (5, 35)
