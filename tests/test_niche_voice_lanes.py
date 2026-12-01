import shutil, subprocess
from pathlib import Path
import pytest
from app.niche.captions import build_ass, word_timings
from app.niche.commentary import commentary
from app.niche.cards import Card
from app.niche.compose import probe
from app.niche.lanes import NEWS, STREAMER, evaluate, streamer_lane_status
from app.niche.splitscreen import render_split
from app.niche.voice import KokoroVoice, ToneVoice, VoiceError, wav_duration

def test_word_timings_cover_duration_in_order():
    w = word_timings("Heads up, GTA fans! Big news.", 10.0)
    assert w[0][1] == 0 and abs(w[-1][2] - 10.0) < 0.05 and all(a[2] <= b[1] + 1e-6 for a, b in zip(w, w[1:]))

def test_ass_highlights_one_word_per_event_and_strips_braces():
    ass = build_ass(word_timings("One {two} three four five", 5.0), 1080, 1920)
    events = [l for l in ass.splitlines() if l.startswith("Dialogue")]
    assert len(events) == 5 and all(e.count("\\fscx115") == 1 for e in events) and "{two}" not in ass.replace("{\\c", "")

def test_commentary_uses_only_card_facts_and_flags_rumor():
    c = Card("Reportedly GTA 6 leak: new city", "https://x.com/r", "X News", "2026-11-17", "rumor")
    t = " ".join(commentary(c))
    assert "unconfirmed report" in t and "X News" in t and "November 17" in t

def test_kokoro_missing_raises_clean_error(monkeypatch, tmp_path):
    import builtins; real = builtins.__import__
    monkeypatch.setattr(builtins, "__import__", lambda n, *a, **k: (_ for _ in ()).throw(ImportError("no")) if n in ("kokoro", "soundfile") else real(n, *a, **k))
    with pytest.raises(VoiceError): KokoroVoice().synth("hi", tmp_path / "a.wav")

def test_default_voice_is_fenrir_and_overridable(monkeypatch):
    monkeypatch.delenv("KOKORO_VOICE", raising=False); assert KokoroVoice().voice == "am_fenrir"
    monkeypatch.setenv("KOKORO_VOICE", "am_fenrir"); assert KokoroVoice().voice == "am_fenrir"

def test_transformative_check_rules():
    cinematic = {"cinematic_visuals": True, "renderer": "app.rendering.cinematic_news",
                 "highlighted_word_captions": True, "music_used": True}
    ok, _ = evaluate({"video_s": 20, "audio_s": 18, "caption_s": 18, **cinematic}, NEWS["requirements"]); assert ok
    ok, why = evaluate({"video_s": 20, "audio_s": 5, "caption_s": 5}, NEWS["requirements"]); assert not ok and "voiceover" in why[0]
    ok, why = evaluate({"video_s": 20, "audio_s": 18, "caption_s": 2}, NEWS["requirements"]); assert not ok and "captions" in why[0]
    base = {"video_s": 30, "audio_s": 25, "caption_s": 25, "layout": "split_5050", "longest_unmodified_source_s": 3}
    assert evaluate(base, STREAMER["requirements"])[0]
    assert not evaluate({**base, "layout": "full"}, STREAMER["requirements"])[0]
    assert not evaluate({**base, "longest_unmodified_source_s": 20}, STREAMER["requirements"])[0]

def test_streamer_lane_locked_until_d13(tmp_path):
    reg = tmp_path / "r.json"; reg.write_text('{"permitted": []}')
    assert not streamer_lane_status(reg, {})[0]
    assert not streamer_lane_status(reg, {"STREAMER_LANE_ENABLED": "true"})[0]
    assert streamer_lane_status(reg, {"STREAMER_LANE_ENABLED": "true", "D13_DECISION": "a"})[1] == "permission registry is empty"
    assert streamer_lane_status(reg, {"STREAMER_LANE_ENABLED": "true", "D13_DECISION": "b"})[0]
    reg.write_text('{"permitted": [{"name": "x"}]}')
    assert streamer_lane_status(reg, {"STREAMER_LANE_ENABLED": "true", "D13_DECISION": "a"})[0]

@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg unavailable")
def test_split_screen_is_1080x1920_with_audio(tmp_path):
    src = tmp_path / "src.mp4"
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=30:duration=4", "-pix_fmt", "yuv420p", str(src)], check=True)
    wav = tmp_path / "a.wav"; d = ToneVoice().synth("one two three four five six seven eight", wav)
    out = render_split(src, wav, build_ass(word_timings("one two three four five six seven eight", d), 1080, 1920), tmp_path / "o.mp4", d)
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(out)], capture_output=True, text=True, check=True)
    assert r.stdout.strip() == "1080,1920" and probe(out)["audio_s"] > 2

def test_tts_pronunciation_changes_only_spoken_text():
    from app.niche.tts_pronunciation import tts_text
    canonical = "Leonida is the setting, and Port Gellhorn is nearby."
    spoken = tts_text(canonical)
    assert "Lee-uh-nee-duh" in spoken
    assert "Port Gel-horn" in spoken
    assert "Leonida" in canonical and "Port Gellhorn" in canonical


def test_default_kokoro_voice_and_speed_are_fenrir_106(monkeypatch):
    monkeypatch.delenv("KOKORO_VOICE", raising=False)
    voice = KokoroVoice()
    assert voice.voice == "am_fenrir"
    assert voice.speed == 1.06

def test_word_caption_renderer_uses_single_centered_yellow_layer(tmp_path):
    from app.rendering import write_word_captions
    path = write_word_captions([{"word": "VICE", "start": 0, "end": 0.5}], tmp_path / "words.ass")
    text = path.read_text()
    assert "Alignment" in text and ",2,5,60,60,0,1" in text
    assert "&H0000C4FF" in text
    assert "VICE" in text and "Dialogue:" in text

def test_voice_audio_graph_has_clarity_eq_and_compression():
    from app.rendering import _audio_graph
    graph, _ = _audio_graph({"mute_source_audio": True}, True, Path("voice.wav"), None, 1, None)
    assert "highpass=f=75" in graph
    assert "lowpass=f=13500" in graph
    assert "acompressor=threshold=-18dB" in graph and "volume=1.0[voice]" in graph

def test_warm_sub_pad_is_mono_studio_midi_audio_file(tmp_path, monkeypatch):
    import wave
    from app.niche import synthwave
    from app.niche.compose import generate_sub_pad
    monkeypatch.setattr(synthwave.shutil, "which", lambda _name: None)
    path = generate_sub_pad(tmp_path / "warm.wav", 1.5)
    with wave.open(str(path), "rb") as audio:
        assert audio.getnchannels() == 1
        assert audio.getframerate() == 24000
        assert abs(audio.getnframes() / audio.getframerate() - 1.5) < 0.01
