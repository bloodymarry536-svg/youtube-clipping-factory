"""Review-only Ryan synthesis using the individually directed audition method."""
from __future__ import annotations
import logging
import os
from pathlib import Path
import tempfile
import time

from .screenplay import validate_screenplay
from .voice import VoiceError, wav_duration
from .tts_pronunciation import tts_text

MODEL = "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice"
BASE_DIRECTION = ("Perform as one consistent Ryan narrator. Speak exactly the supplied text. "
                  "Do not speak emotional directions or add words. Keep natural transitions and clear diction.")


class DirectedRyan:
    """Load once; no pitch shifting, per-segment gain changes or mixed speaker identities."""
    def __init__(self, fallback, *, model=None):
        self.fallback = fallback
        self.model = model
        self.name = "qwen3-tts:Ryan"
        self.report = {}

    def _load(self):
        if self.model is None:
            import torch
            from qwen_tts import Qwen3TTSModel
            torch.set_num_threads(min(4, os.cpu_count() or 1))
            self.model = Qwen3TTSModel.from_pretrained(
                MODEL, device_map="cpu", dtype=torch.float32, attn_implementation="sdpa")
        return self.model

    def synth_screenplay(self, screenplay, out_wav):
        script, _, clean = validate_screenplay(screenplay)
        out_wav = Path(out_wav)
        self.report = {}
        self.name = "qwen3-tts:Ryan"
        start = time.monotonic()
        try:
            import numpy as np
            import soundfile as sf
            import torch
            model = self._load()
            segments, chunks, offset = [], [], 0.0
            rate = None
            for beat_index, beat in enumerate(clean, 1):
                for segment_index, segment in enumerate(beat, 1):
                    # Same native directions and gap as the accepted directed audition.
                    direction = BASE_DIRECTION + " Emotion: " + segment["emotion"] + ". " + segment["direction"]
                    torch.manual_seed(42 + len(segments) + 1)
                    wavs, sr = model.generate_custom_voice(
                        text=tts_text(segment["text"]), language="English",
                        speaker="Ryan", instruct=direction)
                    audio = np.asarray(wavs[0], dtype=np.float32)
                    if audio.ndim != 1 or sr != 24000 or not np.isfinite(audio).all() or not .4 <= len(audio)/sr <= 25:
                        raise VoiceError("Invalid Ryan segment")
                    peak = float(np.max(np.abs(audio)))
                    if not .0001 < peak < 1:
                        raise VoiceError("Silent or clipped Ryan segment")
                    rate = sr
                    if chunks:
                        gap = np.zeros(round(sr*.18), dtype=np.float32)
                        chunks.append(gap)
                        offset += len(gap)/sr
                    seconds = len(audio)/sr
                    segments.append(dict(beat=beat_index, segment=segment_index, text=segment["text"],
                                         emotion=segment["emotion"], start=offset, end=offset+seconds))
                    chunks.append(audio)
                    offset += seconds
            if not 11.7 <= offset <= 57.7:
                raise VoiceError("Directed narration outside existing duration gate")
            # Existing downstream readers expect PCM WAV, not IEEE-float WAV.
            with tempfile.TemporaryDirectory(dir=out_wav.parent) as tmp:
                path = Path(tmp)/"directed.wav"
                sf.write(path, np.concatenate(chunks), rate, subtype="PCM_16")
                duration = wav_duration(path)
                os.replace(path, out_wav)
            self.report = dict(engine=self.name, fallback=False, segments=segments,
                               generation_seconds=round(time.monotonic()-start, 3))
            return duration
        except Exception as exc:
            logging.getLogger(__name__).warning("Ryan failed; using whole-story legacy fallback: %s", type(exc).__name__)
            out_wav.unlink(missing_ok=True)
            duration = self.fallback.synth(tts_text(script), out_wav)
            self.name = self.fallback.name
            self.report = dict(engine=self.name, fallback=True, reason=type(exc).__name__,
                               segments=[], generation_seconds=round(time.monotonic()-start, 3))
            return duration
