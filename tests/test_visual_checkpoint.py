from pathlib import Path

import pytest

from app.niche.checkpoints import CheckpointStore
from app.niche.visual_checkpoint import duration_matches, render_or_reuse


def test_background_reused_only_when_inputs_and_output_match(tmp_path):
    store = CheckpointStore(tmp_path / "state")
    output = tmp_path / "background.mp4"
    calls = []

    def render():
        calls.append(True)
        output.write_bytes(b"example media")
        return output

    def run(inputs):
        return render_or_reuse(
            store, output, inputs=inputs, version="renderer-v1",
            render=render, validate=lambda p: p.read_bytes() == b"example media")

    assert run({"script": "one"}) == (output, False)
    assert run({"script": "one"}) == (output, True)
    assert len(calls) == 1
    output.write_bytes(b"corrupted media")
    assert run({"script": "one"}) == (output, False)
    assert run({"script": "two"}) == (output, False)
    assert len(calls) == 3


def test_invalid_render_never_checkpointed(tmp_path):
    store = CheckpointStore(tmp_path / "state")
    output = tmp_path / "background.mp4"

    def render():
        output.write_bytes(b"invalid media")
        return output

    with pytest.raises(ValueError):
        render_or_reuse(store, output, inputs={}, version="v1",
                        render=render, validate=lambda p: False)
    assert store.load("background", inputs={}, version="v1") is None


def test_duration_checks_require_both_streams():
    assert duration_matches({"video_s": 12, "audio_s": 12.1}, 12)
    assert not duration_matches({"video_s": 12, "audio_s": 0}, 12)
    assert not duration_matches({"video_s": 13, "audio_s": 12}, 12)
    assert not duration_matches({"video_s": float("nan"), "audio_s": 12}, 12)
    assert not duration_matches({}, 12)


def test_adaptive_checkpoint_rebuilds_after_shot_report_changes(tmp_path):
    from app.niche.checkpoints import CheckpointStore
    from app.niche.visual_checkpoint import render_or_reuse

    output = tmp_path / "background.mp4"
    sidecar = tmp_path / "background.shots.json"
    store = CheckpointStore(tmp_path / "checkpoints")

    def render():
        output.write_bytes(b"video")
        sidecar.write_text('{"shots": ["original"]}')
        return output

    def run():
        return render_or_reuse(store, output, inputs={"script": "one"},
                               version="one", render=render,
                               validate=lambda path: path.is_file(), sidecars=(sidecar,))

    assert run() == (output, False)
    assert run() == (output, True)
    sidecar.write_text('{"shots": ["different"]}')
    assert run() == (output, False)
