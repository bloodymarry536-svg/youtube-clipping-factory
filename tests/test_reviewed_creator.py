import pytest

from app.niche.reviewed_creator import _caption_words


def test_zero_width_asr_token_joins_next_measured_word():
    measured = [{"word": "Rocket", "start": 0.2, "end": 0.2},
                {"word": "stage.", "start": 0.2, "end": 0.52}]
    assert _caption_words("Rocket stage.", measured, 1.0) == [
        {"word": "Rocket stage.", "start": 0.2, "end": 0.52}
    ]


def test_missing_speech_is_rejected():
    with pytest.raises(ValueError, match="Could not align every script word"):
        _caption_words("These are the actual spoken words.",
                       [{"word": "These", "start": 0.0, "end": 0.2}], 1.0)


def test_caption_alignment_preserves_script_hyphenation_with_measured_bounds():
    script = "A snow-themed event changes how the city looks in December."
    words = script.replace("snow-themed", "snow themed").split()
    measured = [{"word": word, "start": n / 4, "end": (n+1) / 4}
                for n, word in enumerate(words)]
    captions = _caption_words(script, measured, 5)
    assert captions[1] == {"word": "snow-themed", "start": 0.25, "end": 0.75}


def test_creator_audio_master_preserves_video_stream(tmp_path):
    import shutil
    import subprocess

    import pytest
    from app.niche.creator_loudness import master_preview_audio

    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("FFmpeg and ffprobe required")
    source = tmp_path / "source.mp4"
    mastered = tmp_path / "mastered.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=120x214:r=30:d=4",
        "-f", "lavfi", "-i", "sine=duration=4:sample_rate=48000",
        "-c:v", "libx264", "-c:a", "aac", str(source),
    ], check=True, timeout=30)

    def video_digest(path):
        return subprocess.check_output([
            "ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0",
            "-c:v", "copy", "-f", "hash", "-hash", "SHA256", "-",
        ], timeout=20)

    original = video_digest(source)
    report = master_preview_audio(source, mastered)
    assert video_digest(source) == video_digest(mastered) == original
    assert abs(report["integrated_lufs"] + 14) <= 1.5
    assert report["true_peak_dbtp"] <= -1


def test_caption_alignment_accepts_the_measured_cluckenbell_name_variant():
    from app.niche.reviewed_creator import _caption_words

    script = "The Cluckin’ Bell Farm Raid lets the player control a freight train."
    spoken = "The Cluckenbell Farm Raid lets the player control a freight train."
    measured = [{"word": word, "start": i * 0.4, "end": i * 0.4 + 0.3}
                for i, word in enumerate(spoken.split())]
    captions = _caption_words(script, measured, 5)
    assert captions[1] == {"word": "Cluckin’ Bell", "start": 0.4, "end": 0.7}
