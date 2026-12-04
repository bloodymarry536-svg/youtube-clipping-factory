import pytest
from app.niche.checkpoints import CheckpointStore, fingerprint


def test_checkpoint_reuse_and_dependency_changes(tmp_path):
    store = CheckpointStore(tmp_path / "state")
    output = tmp_path / "voice.wav"
    output.write_bytes(b"test narration")
    inputs = {"script": "verified example", "dependency": "digest-1"}
    store.save("voice", inputs=inputs, version="1", outputs=[output])
    assert store.load("voice", inputs=inputs, version="1") is not None
    assert store.load("voice", inputs={**inputs, "dependency": "digest-2"}, version="1") is None
    assert store.load("voice", inputs=inputs, version="2") is None


def test_output_corruption_or_loss_invalidates(tmp_path):
    store = CheckpointStore(tmp_path / "state")
    output = tmp_path / "media.mp4"
    output.write_bytes(b"first")
    store.save("media", inputs={}, version="1", outputs=[output])
    output.write_bytes(b"other")
    assert store.load("media", inputs={}, version="1") is None
    output.unlink()
    assert store.load("media", inputs={}, version="1") is None


def test_corrupt_record_and_safe_invalidation(tmp_path):
    store = CheckpointStore(tmp_path / "state")
    output = tmp_path / "output"
    output.write_bytes(b"data")
    store.save("render", inputs={}, version="1", outputs=[output])
    (store.root / "render.json").write_text("not-json")
    assert store.load("render", inputs={}, version="1") is None
    store.invalidate("render")
    assert output.exists()
    assert store.load("render", inputs={}, version="1") is None


def test_invalid_stage_and_empty_output(tmp_path):
    store = CheckpointStore(tmp_path / "state")
    output = tmp_path / "empty"
    output.touch()
    with pytest.raises(ValueError):
        store.load("../outside", inputs={}, version="1")
    with pytest.raises(ValueError):
        store.save("voice", inputs={}, version="1", outputs=[output])


def test_fingerprint_independent_of_dictionary_order():
    assert fingerprint({"a": 1, "b": 2}) == fingerprint({"b": 2, "a": 1})
