from __future__ import annotations

import subprocess
import sys
import types
from pathlib import Path

import numpy as np

from app import rendering


def test_transcribe_words_passes_float32_16khz_array_to_faster_whisper(tmp_path: Path, monkeypatch) -> None:
    model_dir = tmp_path / "whisper-model"
    model_dir.mkdir()
    samples = np.linspace(-0.5, 0.5, 16000, dtype=np.float32)
    calls: list[list[str]] = []

    def fake_run(command, **kwargs):
        calls.append(command)
        assert command[0] == "ffmpeg"
        assert command[-1] == "pipe:1"
        assert kwargs["capture_output"] is True
        return subprocess.CompletedProcess(command, 0, stdout=samples.tobytes(), stderr=b"")

    class FakeModel:
        def __init__(self, *args, **kwargs):
            pass

        def transcribe(self, audio, *, word_timestamps, vad_filter):
            assert isinstance(audio, np.ndarray)
            assert audio.dtype == np.float32
            assert audio.ndim == 1
            assert audio.size == 16000
            assert word_timestamps is True
            assert vad_filter is True
            return ([types.SimpleNamespace(words=[
                types.SimpleNamespace(word="hello", start=0.0, end=0.5)
            ])], None)

    monkeypatch.setattr(rendering.subprocess, "run", fake_run)
    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=FakeModel))

    words = rendering._transcribe_words(tmp_path / "voice.wav", str(model_dir))

    assert words == [{"word": "hello", "start": 0.0, "end": 0.5}]
    assert len(calls) == 1
    assert "-ar" in calls[0] and calls[0][calls[0].index("-ar") + 1] == "16000"
    assert "-ac" in calls[0] and calls[0][calls[0].index("-ac") + 1] == "1"
