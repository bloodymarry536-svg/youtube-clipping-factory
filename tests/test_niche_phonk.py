import hashlib
import inspect
import shutil
import struct
import wave
from pathlib import Path

import pytest

from app.niche import synthwave
from app.niche.compose import _music_graph, find_cc0_sfx, generate_transition_sfx
from app.rendering import _audio_graph


def test_seeded_dark_trap_midi_is_deterministic_and_minor_key_tempo_bounded():
    first, bpm = synthwave.build_dark_trap_midi("short-alpha", 24)
    second, _ = synthwave.build_dark_trap_midi("short-alpha", 24)
    other, _ = synthwave.build_dark_trap_midi("short-beta", 24)
    assert 132 <= bpm <= 140
    assert first.startswith(b"MThd") and first == second
    assert hashlib.sha256(first).digest() != hashlib.sha256(other).digest()
    # Four tracks after the MIDI header: bass, pad, lead, and channel-10 drums.
    assert struct.unpack(">H", first[10:12])[0] == 5


def test_midi_builder_rejects_invalid_duration():
    with pytest.raises(ValueError):
        synthwave.build_dark_trap_midi("bad", 0.5)


def test_fluidsynth_cli_invocation_and_soundfont_render(tmp_path, monkeypatch):
    soundfont = tmp_path / "FluidR3_GM.sf2"
    soundfont.write_bytes(b"soundfont")
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)
        output = Path(command[command.index("-F") + 1])
        with wave.open(str(output), "wb") as wav:
            wav.setnchannels(2)
            wav.setsampwidth(2)
            wav.setframerate(24000)
            wav.writeframes(b"\x01\x00\x02\x00" * 2400)

    monkeypatch.setattr(synthwave.shutil, "which", lambda name: "/usr/bin/fluidsynth" if name == "fluidsynth" else None)
    monkeypatch.setattr(synthwave, "_soundfont", lambda: soundfont)
    monkeypatch.setattr(synthwave.subprocess, "run", fake_run)
    output = tmp_path / "studio.wav"
    result = synthwave.render_midi(b"MThd-test", output, 1.0, normalize=False)
    assert result == output and output.is_file()
    assert calls and calls[0][0] == "/usr/bin/fluidsynth"
    assert "-F" in calls[0] and str(soundfont) in calls[0]


def test_missing_fluidsynth_has_test_safe_silent_wav_fallback(tmp_path, monkeypatch):
    monkeypatch.setattr(synthwave.shutil, "which", lambda _name: None)
    output = synthwave.generate_synthwave_loop(tmp_path / "fallback.wav", 1.0, seed="test")
    with wave.open(str(output), "rb") as audio:
        assert audio.getnchannels() == 2
        assert audio.getframerate() == 24000
        assert audio.getnframes() == 24000
        assert not any(audio.readframes(audio.getnframes()))


def test_generator_uses_midi_not_procedural_oscillators():
    source = inspect.getsource(synthwave.generate_synthwave_loop)
    assert "build_dark_trap_midi" in source
    assert "fluidsynth" in source.lower()
    assert "aevalsrc" not in source and "sin(" not in source


def test_standalone_compositor_uses_steady_minus14db_bed_and_three_second_swell():
    graph = _music_graph(27.0)
    with pytest.raises(ValueError):
        _music_graph(27.0, 2.0)
    assert "volume=0.1995" in graph
    assert "sidechaincompress" not in graph
    assert "volume='1+min(max(t-27.000,0)*1.336675,4.012531)'" in graph


def test_shared_renderer_keeps_music_low_under_voice_and_swell_at_close():
    graph, output = _audio_graph(
        {"mute_source_audio": True, "music_gain": 0.1995, "music_post_gain": 1.0,
         "music_release_ms": 500, "music_cta_swell_start": 24.0, "music_cta_swell": 1.2},
        False, Path("voice.wav"), Path("music.wav"), 1, 2,
    )
    assert "sidechaincompress" not in graph
    assert "volume=0.199500[musicbase]" in graph
    assert "volume='1+min(max(t-0.000,0)*1.336675,4.012531)'" in graph
    assert output == "[aout]"


def test_transition_gain_is_minus9db_and_music_bed_is_steady():
    graph, output = _audio_graph(
        {"mute_source_audio": True, "music_gain": 0.1995, "music_post_gain": 1.0,
         "music_release_ms": 500}, True, Path("voice.wav"), Path("music.wav"), 1, 2,
        transition_input=3)
    assert "volume=0.1995" in graph and "sidechaincompress" not in graph
    assert "volume=0.3548[transition]" in graph and output == "[aout]"


def test_cc0_sfx_loader_requires_license_marker_and_supported_regular_files(tmp_path):
    folder = tmp_path / "sfx"
    folder.mkdir()
    (folder / "whoosh.wav").write_bytes(b"audio")
    (folder / "impact.mp3").write_bytes(b"audio")
    (folder / "ignore.ogg").write_bytes(b"audio")
    assert find_cc0_sfx(folder) == []
    (folder / "CC0_LICENSE.txt").write_text("CC0 1.0 Universal")
    assert [p.name for p in find_cc0_sfx(folder)] == ["impact.mp3", "whoosh.wav"]


def test_transition_effect_generator_uses_fluid_midi_stems_not_white_noise(tmp_path, monkeypatch):
    from app.niche import synthwave
    monkeypatch.setattr(synthwave.shutil, "which", lambda _name: None)
    output = generate_transition_sfx(tmp_path / "cuts.wav", 4.2, sfx_dir=tmp_path / "empty")
    with wave.open(str(output), "rb") as audio:
        assert audio.getnchannels() == 1
        assert audio.getframerate() == 48000
        assert abs(audio.getnframes() / audio.getframerate() - 4.2) < 0.02
    impact, cymbal = synthwave.build_transition_midis()
    assert impact.startswith(b"MThd") and cymbal.startswith(b"MThd")
