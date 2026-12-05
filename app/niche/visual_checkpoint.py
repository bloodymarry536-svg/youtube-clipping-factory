"""Opt-in local background reuse. No new network calls or persistent runner storage."""
from math import isfinite
from pathlib import Path

from .checkpoints import CheckpointStore, file_digest


def render_or_reuse(store, output, *, inputs, version, render, validate, sidecars=()):
    output = Path(output).resolve()
    outputs = [output, *(Path(path).resolve() for path in sidecars)]
    record = store.load("background", inputs=inputs, version=version)
    if record is not None and set(record["outputs"]) == {str(path) for path in outputs}:
        if validate(output):
            return output, True
    store.invalidate("background")
    result = Path(render())
    if result.resolve() != output or not validate(result):
        raise ValueError("Background output did not pass checkpoint validation")
    store.save("background", inputs=inputs, version=version, outputs=outputs)
    return result, False


def duration_matches(info, expected):
    """Both streams must be present and match the requested duration."""
    try:
        expected = float(expected)
        durations = [float(info[k]) for k in ("video_s", "audio_s")]
        return isfinite(expected) and expected > 0 and all(
            isfinite(d) and d > 0 and abs(d - expected) <= 0.5 for d in durations)
    except (KeyError, ValueError, TypeError):
        return False


def render_inputs(script, clips, marker, beat_bpm):
    return {"script": script, "beat_bpm": beat_bpm,
            "rights_marker": file_digest(marker),
            "clips": {str(Path(p).resolve()): file_digest(p) for p in sorted(clips)}}
