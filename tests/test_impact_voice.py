import wave

from app.niche.impact_voice import sentence_plan, synth_impact


def test_question_pacing_and_pause():
    plan = sentence_plan("Here is the hook. What happens next? The facts matter. Think about it.")
    assert plan[1][1:] == ("-7%", "+6Hz", 550)
    assert plan[-1][-1] == 0


def test_synthesis_stitches_without_cutting_samples(tmp_path):
    output = tmp_path / "narration.wav"
    text = "Here is the hook. What happens next? The facts matter."
    sample = b"\x01\x00"
    def render(beat, rate, pitch, path):
        with wave.open(str(path), "wb") as audio:
            audio.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
            audio.writeframes(sample * 240)
    duration = synth_impact(text, output, render)
    assert abs(duration - 0.88) < 1e-8
    with wave.open(str(output), "rb") as audio:
        assert audio.readframes(audio.getnframes()) == (
            sample * 240 + b"\x00\x00" * 7200 +
            sample * 240 + b"\x00\x00" * 13200 + sample * 240)
