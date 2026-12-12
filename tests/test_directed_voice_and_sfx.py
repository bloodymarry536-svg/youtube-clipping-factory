import json
import sys
import types
import wave
from datetime import date

import numpy as np
import pytest

from app.niche.directed_voice import DirectedRyan
from app.niche.drive_sfx_probe import catalogue_rows, match_catalogues, _safe_path
from app.niche.fiction import generate_fiction_cards, reserved_screenplay
from app.niche.run import _fit_voiceover, run
from app.niche.voice import ToneVoice
from test_directed_screenplay import example


def test_catalogue_matches_by_identity_not_folder_name():
    kit = {"license":"CC0-1.0","sounds":[{"file":"sounds/impacts/hit.wav","category":"impacts","sha256":"a"*64}]}
    starter = {"format_version":1,"assets":[{"path":"impacts/deep_hit.wav","category":"impacts","sha256":"b"*64}]}
    rows = catalogue_rows(kit, starter)
    inventory = [{"id":"1","category":"impacts","name":"hit.wav"}, {"id":"2","category":"impacts","name":"deep_hit.wav"}]
    assert [r["status"] for r in match_catalogues(rows, inventory)] == ["matched","matched"]
    inventory.append({"id":"3","category":"impacts","name":"hit.wav"})
    assert match_catalogues(rows, inventory)[0]["status"] == "ambiguous"


@pytest.mark.parametrize("path", ["../hit.wav", "sounds/../hit.wav", "/sounds/impacts/hit.wav", "sounds/impacts/../../hit.wav"])
def test_catalogue_path_rejects_traversal(path):
    with pytest.raises(ValueError):
        _safe_path(path, kit=True)


def install_fake_audio(monkeypatch):
    def write(path, audio, rate, subtype):
        assert subtype == "PCM_16"
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes((audio*32767).astype("<i2").tobytes())
    monkeypatch.setitem(sys.modules, "torch", types.SimpleNamespace(manual_seed=lambda seed: None))
    monkeypatch.setitem(sys.modules, "soundfile", types.SimpleNamespace(write=write))


class FakeModel:
    def __init__(self, fail=False):
        self.calls = []
        self.fail = fail
    def generate_custom_voice(self, **kwargs):
        self.calls.append(kwargs)
        if self.fail and len(self.calls) == 2:
            raise RuntimeError("simulated segment failure")
        return [np.full(24000*3, .1, dtype=np.float32)], 24000


def test_directed_voice_reads_only_spoken_text_and_tracks_segments(monkeypatch, tmp_path):
    install_fake_audio(monkeypatch)
    model = FakeModel()
    voice = DirectedRyan(ToneVoice(), model=model)
    duration = voice.synth_screenplay(example(), tmp_path/"voice.wav")
    assert 15 < duration < 16
    assert len(model.calls) == 5
    assert all(c["speaker"] == "Ryan" for c in model.calls)
    assert "Hushed confidential delivery." in model.calls[1]["instruct"]
    assert "Hushed confidential delivery." not in model.calls[1]["text"]
    assert voice.report["segments"][1]["start"] == pytest.approx(3.18)
    assert not voice.report["fallback"]


def test_ryan_failure_regenerates_entire_story(monkeypatch, tmp_path):
    install_fake_audio(monkeypatch)
    voice = DirectedRyan(ToneVoice(), model=FakeModel(fail=True))
    voice.synth_screenplay(example(), tmp_path/"voice.wav")
    assert voice.name == "test-tone"
    assert voice.report["fallback"]
    assert voice.report["segments"] == []


def test_reserved_screenplay_and_four_beat_voice_path(monkeypatch, tmp_path):
    install_fake_audio(monkeypatch)
    journal = tmp_path/"fiction.json"
    card = generate_fiction_cards(date(2026,12,12), [], history_path=journal,
        provider=lambda _: json.dumps(dict(title="The car that stole names", beats=example())),
        emotional_screenplay=True)[0]
    script, beats, directions = reserved_screenplay(card, history_path=journal)
    assert len(beats) == 4
    voice = DirectedRyan(ToneVoice(), model=FakeModel())
    spoken, duration = _fit_voiceover(card, voice, tmp_path/"voice.wav", fictional=True,
                                     writer_status={}, screenplay=directions)
    assert spoken == script
    assert duration > 15


def test_directed_mode_cannot_publish(tmp_path):
    with pytest.raises(ValueError, match="non-public Drive fiction previews"):
        run(tmp_path/"sources", tmp_path/"out", tmp_path/"ledger", date(2026,12,12),
            publication=True, fiction_preview=True, drive_preview=True, directed_preview=True)
