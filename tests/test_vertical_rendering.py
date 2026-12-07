import pytest

from app.rendering import LAYOUTS, _audio_graph, _escape_ass, write_word_captions


def test_render_layouts_and_ass_caption_timing(tmp_path):
    assert {"streamer_split", "cinematic_news"}.issubset(LAYOUTS)
    captions = write_word_captions([
        {"word": "hello", "start": 0.1, "end": 0.5},
        {"word": "world", "start": 0.5, "end": 0.9},
        {"word": "bad", "start": 2, "end": 1},
    ], tmp_path / "captions.ass", center_y=1390)
    text = captions.read_text(encoding="utf-8")
    assert "PlayResX: 1080" in text
    assert "Dialogue: 0,0:00:00.10,0:00:00.50" in text
    assert r"\pos(540,1390)" in text
    assert "HELLO" in text and "WORLD" in text
    assert "bad" not in text


def test_caption_text_is_escaped():
    assert _escape_ass("{hello}") == r"\{hello\}"


def test_voiceover_is_foreground_with_quiet_music_and_broll_ambience(tmp_path):
    graph, label = _audio_graph({}, True, tmp_path / "voice.wav", tmp_path / "music.mp3", 1, 2)
    assert "sidechaincompress" not in graph
    assert "volume=1.0[voice]" in graph
    assert "volume=0.12[musicbase]" in graph
    assert "volume='1+min(max(t-0.000" in graph
    assert "volume=0.15[ambient]" in graph
    assert "amix=inputs=3:duration=longest:dropout_transition=2:normalize=0" in graph
    assert "loudnorm" not in graph
    assert label == "[aout]"


def test_ffmpeg_audio_verification_accepts_audible_track_and_rejects_silence(tmp_path):
    import subprocess
    from app.rendering import verify_audio_track

    source = tmp_path / "broll.mp4"
    voice = tmp_path / "voice.wav"
    music = tmp_path / "music.wav"
    audible = tmp_path / "audible-mix.mp4"
    subprocess.run([
        "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", "color=c=black:s=360x640:d=1:r=25",
        "-f", "lavfi", "-i", "sine=frequency=330:sample_rate=48000:duration=1",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(source),
    ], check=True, capture_output=True)
    subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", "sine=frequency=880:sample_rate=48000:duration=1",
                    "-c:a", "pcm_s16le", str(voice)], check=True, capture_output=True)
    subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", "sine=frequency=220:sample_rate=48000:duration=1",
                    "-c:a", "pcm_s16le", str(music)], check=True, capture_output=True)
    graph, label = _audio_graph({}, True, voice, music, 1, 2)
    assert label == "[aout]"
    subprocess.run([
        "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(source), "-i", str(voice), "-i", str(music),
        "-filter_complex", graph, "-map", "0:v", "-map", label, "-t", "1",
        "-c:v", "copy", "-c:a", "aac", str(audible),
    ], check=True, capture_output=True)
    report = verify_audio_track(audible)
    assert report["mean_volume_db"] > -28.0

    silent = tmp_path / "silent.mp4"
    subprocess.run([
        "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", "color=c=black:s=360x640:d=1:r=25",
        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
        "-t", "1", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(silent),
    ], check=True, capture_output=True)
    with pytest.raises(RuntimeError, match="silent or too quiet"):
        verify_audio_track(silent)


def test_invalid_caption_center_rejected(tmp_path):
    with pytest.raises(ValueError, match="inside"):
        write_word_captions([], tmp_path / "captions.ass", center_y=1920)
