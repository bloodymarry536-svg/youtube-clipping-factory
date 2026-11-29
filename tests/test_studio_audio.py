import shutil
import wave

from app.niche.compose import generate_transition_sfx
from app.niche.synthwave import _soundfont


def test_transition_sfx_is_generated_locally_and_has_expected_duration(tmp_path):
    path = generate_transition_sfx(tmp_path / "transition.wav", 6.0)
    with wave.open(str(path), "rb") as audio:
        assert audio.getnchannels() == 1
        assert audio.getframerate() == 48000
        assert abs(audio.getnframes() / audio.getframerate() - 6.0) < 0.001
        samples = audio.readframes(audio.getnframes())
    if shutil.which("fluidsynth") and _soundfont():
        assert any(samples)
    else:
        # Minimal CI/unit-test environments remain safe without a SoundFont install.
        assert not any(samples)
