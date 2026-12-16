import sys
from types import SimpleNamespace

from app.niche.voice import StudioVoice, _clean_edge_text


def test_edge_no_audio_received_falls_back_to_kokoro_with_plain_text(monkeypatch, tmp_path):
    calls = []

    class NoAudioReceived(Exception):
        pass

    class BrokenCommunicate:
        def __init__(self, text, voice, *, rate, pitch):
            calls.append((text, voice, rate, pitch))
            self.text = text

        async def save(self, destination):
            raise NoAudioReceived("No audio was received")

    fake_edge = SimpleNamespace(
        Communicate=BrokenCommunicate,
        exceptions=SimpleNamespace(NoAudioReceived=NoAudioReceived),
    )
    monkeypatch.setitem(sys.modules, "edge_tts", fake_edge)

    voice = StudioVoice(voices=["en-US-AndrewNeural"], kokoro_voice="am_fenrir")
    fallback = {}

    def fake_kokoro_synth(text, destination):
        fallback["text"] = text
        fallback["voice"] = voice.kokoro.voice
        fallback["destination"] = destination
        return 12.5

    monkeypatch.setattr(voice.kokoro, "synth", fake_kokoro_synth)
    source = (
        '<speak><prosody rate="+7%" pitch="+2Hz">Big reveal!</prosody>'
        '<break time="140ms"/> And that changes everything.</speak>'
    )
    output = tmp_path / "voice.wav"

    duration = voice.synth(source, output)

    assert duration == 12.5
    assert calls == [("Big reveal! And that changes everything.", "en-US-AndrewNeural", "+7%", "+2Hz")]
    assert fallback == {
        "text": "Big reveal! And that changes everything.",
        "voice": "am_fenrir",
        "destination": output,
    }
    assert voice.name == "kokoro:am_fenrir"


def test_clean_edge_text_removes_raw_and_escaped_ssml():
    text = '<speak><prosody pitch="+2Hz">Hello</prosody> &lt;break time="140ms"/&gt; world.</speak>'
    assert _clean_edge_text(text) == "Hello world."


def test_clean_edge_text_handles_double_escaped_xml_and_comments():
    text = "&amp;lt;speak&amp;gt;Hello &amp;lt;emphasis&amp;gt;Vice City&amp;lt;/emphasis&amp;gt;!&amp;lt;/speak&amp;gt;"
    assert _clean_edge_text(text) == "Hello Vice City!"


def test_edge_provider_failure_passes_clean_text_to_kokoro(monkeypatch, tmp_path):
    calls = []

    class NoAudioReceived(Exception):
        pass

    class BrokenCommunicate:
        def __init__(self, text, voice, *, rate, pitch):
            calls.append(text)

        async def save(self, destination):
            raise NoAudioReceived("No audio was received")

    monkeypatch.setitem(sys.modules, "edge_tts", SimpleNamespace(
        Communicate=BrokenCommunicate,
        exceptions=SimpleNamespace(NoAudioReceived=NoAudioReceived),
    ))
    voice = StudioVoice(voices=["en-US-AndrewNeural", "en-US-ChristopherNeural"])
    fallback = []
    monkeypatch.setattr(voice.kokoro, "synth", lambda text, dest: fallback.append(text) or 9.0)
    result = voice.synth("&lt;speak&gt;Hello &lt;break time='140ms'/&gt; world!&lt;/speak&gt;", tmp_path / "out.wav")
    assert result == 9.0
    assert calls == ["Hello world!", "Hello world!"]
    assert fallback == ["Hello world!"]


def test_gaming_pronunciation_map_is_tts_only_and_preserves_caption_spelling():
    from app.niche.tts_pronunciation import tts_text
    original = "Asmongold visited Leonida with Lucia in GTA VI, then met Rockstar."
    spoken = tts_text(original)
    assert spoken == "As-mon-gold visited Lee-uh-nee-duh with Loo-see-uh in G-T-A Six, then met Rock-star."
    # The caller retains the untouched original for captions and overlays.
    assert "Asmongold" in original and "GTA VI" in original and "Rockstar" in original


def test_rendering_edge_tts_receives_pronunciation_adjusted_audio_text(monkeypatch, tmp_path):
    import sys
    from types import SimpleNamespace
    from app.rendering import _generate_voiceover
    calls = []

    class FakeCommunicate:
        def __init__(self, text, voice):
            calls.append((text, voice))
        async def save(self, destination):
            Path(destination).write_bytes(b"fake-audio")

    from pathlib import Path
    monkeypatch.setitem(sys.modules, "edge_tts", SimpleNamespace(Communicate=FakeCommunicate))
    output = tmp_path / "voice.mp3"
    _generate_voiceover("Asmongold explores GTA VI with Lucia in Leonida.", output,
                        provider="edge-tts", voice="en-US-AndrewNeural")
    assert calls == [("As-mon-gold explores G-T-A Six with Loo-see-uh in Lee-uh-nee-duh.",
                      "en-US-AndrewNeural")]
    assert output.read_bytes() == b"fake-audio"


def test_fiction_voice_direction_uses_primary_and_supporting_emotions():
    from app.niche.voice import fiction_voice_direction
    comedy = fiction_voice_direction({"genre": "comedy", "primary_emotion": "amusement",
                                      "supporting_emotions": ["confusion", "surprise"]})
    horror = fiction_voice_direction({"genre": "horror", "primary_emotion": "fear",
                                      "supporting_emotions": ["curiosity", "relief"]})
    assert comedy["beat_moods"] == ["amusement", "confusion", "amusement", "surprise"]
    assert comedy["settings"] != horror["settings"]
    assert comedy["pause_seconds"] < horror["pause_seconds"]
    assert fiction_voice_direction({"genre": "action"})["primary_emotion"] == "excitement"


def test_edge_direction_is_not_claimed_when_provider_fails(monkeypatch, tmp_path):
    from app.niche.voice import fiction_voice_direction
    class Broken:
        def __init__(self, *args, **kwargs):
            pass
        async def save(self, destination):
            raise RuntimeError("offline")
    monkeypatch.setitem(sys.modules, "edge_tts", SimpleNamespace(Communicate=Broken))
    voice = StudioVoice(voices=["en-US-AndrewNeural"])
    voice.fiction_direction = fiction_voice_direction({"genre": "comedy"})
    monkeypatch.setattr(voice.kokoro, "synth", lambda text, destination: 15.0)
    assert voice.synth("One. Two. Three. Four.", tmp_path / "voice.wav") == 15.0
    assert voice.applied_direction is None
    assert voice.name.startswith("kokoro:")
