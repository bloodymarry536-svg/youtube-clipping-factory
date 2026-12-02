import wave

from app.niche.impact_voice import sentence_plan, synth_impact


def test_question_pacing_and_pause():
    plan = sentence_plan("Here is the hook. What happens next? The facts matter. Think about it.")
    assert plan[1][1:] == ("+2%", "+10Hz", 350)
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
    assert abs(duration - 0.48) < 1e-8
    with wave.open(str(output), "rb") as audio:
        assert audio.readframes(audio.getnframes()) == (
            sample * 240 + b"\x00\x00" * 2400 +
            sample * 240 + b"\x00\x00" * 8400 + sample * 240)


def test_comma_delivery_keeps_numeric_punctuation():
    plan=sentence_plan("Look, this is huge. There are 1,000 cars. What happens next?")
    assert plan[0][0]=="Look this is huge."
    assert "1,000" in plan[1][0]
    assert plan[0][3]==100
