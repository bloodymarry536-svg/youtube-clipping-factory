import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

SPEC = importlib.util.spec_from_file_location(
    "wan_benchmark", Path(__file__).resolve().parents[1] / "kaggle/wan21_t2v_worker.py"
)
worker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(worker)


def test_native_portrait_target():
    assert (worker.PORTRAIT_WIDTH, worker.PORTRAIT_HEIGHT) == (480, 832)


@pytest.mark.parametrize("revision", ["", "main", "a" * 39, "g" * 40])
def test_unpinned_revision_is_rejected(revision):
    with pytest.raises(ValueError):
        worker.benchmark_revision(revision)


def test_exact_revision_is_accepted():
    assert worker.benchmark_revision("a" * 40) == "a" * 40


def test_probe_records_actual_dimensions_fps_and_hash(tmp_path):
    video = tmp_path / "fixture.mp4"
    video.write_bytes(b"fixture")
    response = {"streams": [{"width": 480, "height": 832, "avg_frame_rate": "16/1"}],
                "format": {"duration": "2.0625"}}
    with patch.object(worker.subprocess, "run", return_value=SimpleNamespace(stdout=json.dumps(response))):
        result = worker.probe_video(video)
    assert result == {"width": 480, "height": 832, "fps": "16/1",
                      "duration": 2.0625, "sha256": hashlib.sha256(b"fixture").hexdigest()}


def test_default_disabled_without_gpu(tmp_path, monkeypatch):
    monkeypatch.delenv("WAN21_ENABLE", raising=False)
    monkeypatch.setenv("WAN21_OUTPUT_DIR", str(tmp_path))
    assert worker.main() == 0
    assert json.loads((tmp_path / "worker_status.json").read_text())["status"] == "disabled"
