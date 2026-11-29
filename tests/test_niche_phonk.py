import hashlib
import time
import wave

from app.niche.synthwave import generate_synthwave_loop
from app.niche.compose import _music_graph
from app.rendering import _audio_graph
from pathlib import Path


def test_seeded_phonk_is_stereo_varied_and_fast(tmp_path: Path):
    first = tmp_path / "first.wav"
    second = tmp_path / "second.wav"
    started = time.monotonic()
    generate_synthwave_loop(first, 2.0, seed="short-alpha")
    elapsed = time.monotonic() - started
    generate_synthwave_loop(second, 2.0, seed="short-beta")
    assert elapsed <= 3.0
    with wave.open(str(first), "rb") as audio:
        assert audio.getnchannels() == 2
        assert audio.getframerate() == 24000
        assert abs(audio.getnframes() / audio.getframerate() - 2.0) < 0.02
        samples = audio.readframes(audio.getnframes())
    assert any(samples)
    assert hashlib.sha256(first.read_bytes()).digest() != hashlib.sha256(second.read_bytes()).digest()


def test_phonk_generator_rejects_invalid_duration(tmp_path: Path):
    import pytest
    with pytest.raises(ValueError):
        generate_synthwave_loop(tmp_path / "bad.wav", 0.5, seed="bad")


def test_standalone_compositor_keeps_voice_sidechain_and_cta_swell():
    graph = _music_graph(27.0)
    assert "sidechaincompress" in graph
    assert "0.23" in graph and "0.276" in graph
    assert "gte(t,24.000)" in graph


def test_shared_renderer_keeps_music_low_under_voice_and_swell_at_close():
    graph, output = _audio_graph(
        {"mute_source_audio": True, "music_gain": 0.35, "music_post_gain": 0.43,
         "music_release_ms": 500, "music_cta_swell_start": 24.0, "music_cta_swell": 1.2},
        False, Path("voice.wav"), Path("music.wav"), 1, 2,
    )
    assert "sidechaincompress" in graph
    assert "volume=0.43" in graph
    assert "volume='if(gte(t,24.000),1.200,1)'" in graph
    assert output == "[aout]"



def test_dark_trap_generator_has_warm_sub_and_no_cowbell_tone():
    import inspect
    from app.niche import synthwave
    source = inspect.getsource(synthwave.generate_synthwave_loop)
    assert "cowbell" not in source.lower()
    assert "7200" in source and "root_hz" in source


def test_voice_music_and_transition_gains_are_audible_and_sidechained():
    graph, output = _audio_graph(
        {"mute_source_audio": True, "music_gain": 0.1778, "music_post_gain": 1.0,
         "music_release_ms": 500}, True, Path("voice.wav"), Path("music.wav"), 1, 2,
        transition_input=3)
    assert "volume=0.1778" in graph and "sidechaincompress" in graph
    assert "volume=0.2512" in graph and output == "[aout]"



def test_transition_sfx_has_audible_whoosh_and_sub_hit(tmp_path):
    import struct
    from app.niche.compose import generate_transition_sfx
    path = generate_transition_sfx(tmp_path / "cuts.wav", 4.2)
    with wave.open(str(path), "rb") as audio:
        assert audio.getnchannels() == 1
        assert audio.getframerate() == 48000
        frames = audio.readframes(audio.getnframes())
    values = struct.unpack("<" + "h" * (len(frames) // 2), frames)
    assert max(abs(value) for value in values) > 12000
    # The first whoosh/sub-hit is placed at the first 2-second visual cut.
    start = int(2.0 * 48000)
    assert any(values[start:start + 3000])
