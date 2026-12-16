"""Free text-to-speech via Kokoro (Apache-2.0). Default voice: am_fenrir."""
from __future__ import annotations
import os, wave, re
from pathlib import Path
from typing import Protocol

class VoiceError(RuntimeError):
    pass

class Synthesizer(Protocol):
    name: str
    def synth(self, text: str, out_wav: Path) -> float: ...

def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())


def apply_breath_gap_edit(path: Path, text: str, *, pause_seconds: float = 0.150) -> float:
    """Insert a 150ms dramatic beat before the tense third beat, then trim long breaths.

    Word captions are transcribed only after this edit, so their timestamps use the final
    waveform rather than the pre-edit narration timeline.
    """
    import shutil
    import subprocess
    import tempfile
    if not shutil.which("ffmpeg"):
        return wav_duration(path)
    beats=[part.strip() for part in re.split(r"(?<=[.!?])\s+",str(text)) if part.strip()]
    if len(beats)!=4:
        return wav_duration(path)
    words=[len(re.findall(r"\b[\w'-]+\b",part)) for part in beats]
    total=sum(words)
    if total<=0:
        return wav_duration(path)
    current=wav_duration(path)
    split_at=current*sum(words[:2])/total
    with tempfile.TemporaryDirectory(prefix="post-cut-voice-") as tmp:
        edited=Path(tmp)/"edited.wav"
        try:
            if pause_seconds <= 0:
                command=["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-y","-i",str(path),
                         "-af","silenceremove=stop_periods=-1:stop_duration=0.35:stop_threshold=-45dB:stop_silence=0.15",
                         "-ar","24000","-ac","1","-c:a","pcm_s16le",str(edited)]
            else:
                graph=(f"asplit=2[pre][post];[pre]atrim=0:{split_at:.6f},asetpts=PTS-STARTPTS[a];"
                       f"[post]atrim=start={split_at:.6f},asetpts=PTS-STARTPTS[b];"
                       f"anullsrc=r=24000:cl=mono:d={pause_seconds:.3f}[gap];"
                       "[a][gap][b]concat=n=3:v=0:a=1,silenceremove=stop_periods=-1:stop_duration=0.35:stop_threshold=-45dB:stop_silence=0.15[out]")
                command=["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-y","-i",str(path),
                         "-filter_complex",graph,"-map","[out]","-ar","24000","-ac","1","-c:a","pcm_s16le",str(edited)]
            subprocess.run(command,check=True,capture_output=True,timeout=90)
            if edited.is_file() and edited.stat().st_size>44:
                import shutil as _shutil
                _shutil.copyfile(edited,path)
        except (OSError,subprocess.SubprocessError):
            # Never fail a Short solely because optional breath editing is unavailable.
            pass
    return wav_duration(path)

class KokoroVoice:
    """Needs `pip install kokoro soundfile` and espeak-ng. Imports are lazy so tests run without them."""
    sample_rate = 24000
    def __init__(self, voice: str | None = None, speed: float = 1.06):
        self.voice = voice or os.environ.get("KOKORO_VOICE", "am_fenrir")
        self.speed = speed
        self.name = f"kokoro:{self.voice}"
        self._pipe = None

    def synth(self, text: str, out_wav: Path) -> float:
        try:
            import numpy as np, soundfile as sf
            from kokoro import KPipeline
        except ImportError as exc:
            raise VoiceError(f"Kokoro not installed: {exc}") from exc
        if self._pipe is None: self._pipe = KPipeline(lang_code="a")
        chunks = []
        voices = [self.voice] if self.voice != "am_fenrir" else ["am_fenrir", "af_heart", "am_michael"]
        last_error = None
        for candidate in voices:
            try:
                chunks = [np.asarray(audio, dtype="float32") for _, _, audio in self._pipe(text, voice=candidate, speed=self.speed) if audio is not None]
                if chunks:
                    self.voice = candidate
                    self.name = f"kokoro:{candidate}"
                    break
            except Exception as exc:
                last_error = exc
        if not chunks:
            raise VoiceError(f"Kokoro produced no audio for configured/fallback voices: {last_error or 'voice unavailable'}")
        sf.write(str(out_wav), np.concatenate(chunks), self.sample_rate)
        return wav_duration(out_wav)

class ToneVoice:
    """Test double: a quiet tone whose length follows the word count (no ML needed)."""
    name = "test-tone"
    def synth(self, text: str, out_wav: Path) -> float:
        import math, struct
        rate = 24000; dur = max(1.0, len(text.split()) * 0.4)
        with wave.open(str(out_wav), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
            w.writeframes(b"".join(struct.pack("<h", int(3000 * math.sin(2 * math.pi * 220 * i / rate))) for i in range(int(rate * dur))))
        return wav_duration(out_wav)


def build_narration_ssml(text: str, voice_name: str = "en-US-AndrewNeural") -> str:
    """Build valid beat-level SSML; edge-tts renders supported prosody per segment."""
    import xml.etree.ElementTree as ET
    beats=[x.strip() for x in re.split(r"(?<=[.!?])\s+",str(text)) if x.strip()]
    if len(beats)!=4: beats=[str(text).strip()]
    root=ET.Element("speak",{"version":"1.0","xmlns":"http://www.w3.org/2001/10/synthesis","xml:lang":"en-US"})
    voice=ET.SubElement(root,"voice",{"name":voice_name})
    settings=[("+6%","+3Hz"),("+0%","+4Hz"),("-2%","-2Hz"),("+0%","-1Hz")]
    for i,beat in enumerate(beats):
        if len(beats)==4 and i==2:
            ET.SubElement(voice,"break",{"time":"450ms"})
        rate,pitch=settings[i] if len(beats)==4 else ("+0%","+0Hz")
        node=ET.SubElement(voice,"prosody",{"rate":rate,"pitch":pitch}); node.text=beat
    return ET.tostring(root,encoding="unicode")

def _ssml_segments(ssml: str):
    import xml.etree.ElementTree as ET
    root=ET.fromstring(ssml); voice=next((n for n in root.iter() if n.tag.endswith("voice")),root)
    result=[]; pause=0
    for node in list(voice):
        if node.tag.endswith("break"): pause=int(re.sub(r"[^0-9]","",node.attrib.get("time","0")) or 0)
        elif node.tag.endswith("prosody"):
            result.append(("".join(node.itertext()).strip(),node.attrib.get("rate","+0%"),
                           node.attrib.get("pitch","+0Hz"),pause)); pause=0
    return result

def _clean_edge_text(text: str) -> str:
    """Return speakable text only; edge-tts must never receive raw SSML/XML."""
    from html import unescape
    cleaned = str(text or "")
    # Feeds may contain raw tags, escaped tags, or entities escaped more than once.
    for _ in range(3):
        decoded = unescape(cleaned)
        if decoded == cleaned:
            break
        cleaned = decoded
    # Remove comments and processing instructions before ordinary XML/SSML tags.
    cleaned = re.sub(r"<!--[\s\S]*?-->|<\?[\s\S]*?\?>", " ", cleaned)
    cleaned = re.sub(r"<\s*/?\s*[A-Za-z][^>]*>", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    cleaned = re.sub(r"\s+([,.;:!?])", r"\1", cleaned)
    return cleaned


def edge_rate(speed: float) -> str:
    """Edge prosody rate that follows the calibrated speed (1.06 keeps the long-standing +7%).

    Run niche-daily #31 failed because Edge used a hard-coded +7%: the 30-38 s
    calibration loop changed ``speed`` but Edge ignored it, so 29.4-29.8 s never moved.
    """
    pct = round((float(speed) * 1.07 / 1.06 - 1.0) * 100)
    return f"{max(-50, min(100, pct)):+d}%"



# Conservative, adjustable prosody hints; these are not measured emotional states.
VOICE_MOODS = {
    "amusement": (5, 4, 1.0), "joy": (4, 4, 1.0), "delight": (3, 4, 1.0),
    "fear": (-3, -4, 0.96), "tension": (-2, -2, 1.0), "suspense": (-2, -2, 1.0),
    "curiosity": (0, 2, 1.0), "wonder": (-1, 3, 1.0), "surprise": (2, 4, 1.0),
    "excitement": (6, 3, 1.0), "anticipation": (1, 2, 1.0),
    "sadness": (-5, -3, 0.98), "empathy": (-3, 0, 0.98),
    "relief": (-1, 1, 1.0), "confusion": (-1, 2, 1.0),
    "determination": (2, 0, 1.0), "anger": (3, -2, 1.0),
}
VOICE_GENRES = {"comedy": "amusement", "horror": "fear", "action": "excitement",
                "drama": "empathy", "crime": "tension", "mystery": "curiosity",
                "twist": "surprise", "what_if": "curiosity", "adventure": "wonder"}


def fiction_voice_direction(context):
    """Plan four beats from one primary mood plus available supporting moods."""
    genre = str(context.get("genre") or "").lower()
    primary = str(context.get("primary_emotion") or "").lower()
    if primary not in VOICE_MOODS:
        primary = VOICE_GENRES.get(genre, "curiosity")
    supporting = context.get("supporting_emotions") or []
    if not isinstance(supporting, (list, tuple)):
        supporting = []
    moods = list(dict.fromkeys(str(m).lower() for m in supporting
                              if str(m).lower() in VOICE_MOODS and str(m).lower() != primary))
    # Keep one dominant emotion, use secondary moods for setup/payoff.
    beat_moods = [primary, moods[0] if moods else primary,
                  primary, moods[-1] if moods else primary]
    settings = [(f"{rate:+d}%", f"{pitch:+d}Hz", gain)
                for rate, pitch, gain in (VOICE_MOODS[m] for m in beat_moods)]
    pause = 0.30 if primary in {"fear", "suspense", "tension"} else 0.12 if primary == "amusement" else 0.15
    return {"genre": genre, "primary_emotion": primary, "beat_moods": beat_moods,
            "settings": settings, "pause_seconds": pause}


def _synth_emotional_edge_beats(text: str, out_wav: Path, voice: str, hook_rate: str = "+17%", story_rate: str = "+4%", *, direction=None) -> float:
    """Synthesize four narration beats with distinct emotional prosody."""
    import asyncio, subprocess, tempfile, edge_tts
    beats=[part.strip() for part in re.split(r"(?<=[.!?])\s+",str(text)) if part.strip()]
    if len(beats)!=4: raise ValueError("Four beats are required.")
    settings = direction["settings"] if direction else [("+6%","+3Hz",1.0),("+0%","+4Hz",0.92),("-2%","-2Hz",1.0),("+0%","-1Hz",1.0)]
    pause_seconds = direction["pause_seconds"] if direction else 0.450
    with tempfile.TemporaryDirectory(prefix="edge-beats-") as tmp:
        root=Path(tmp); wavs=[]
        for index,beat in enumerate(beats):
            rate,pitch,gain=settings[index]
            mp3=root/("beat-"+str(index)+".mp3"); wav=root/("beat-"+str(index)+".wav")
            asyncio.run(edge_tts.Communicate(beat,voice,rate=rate,pitch=pitch).save(str(mp3)))
            subprocess.run(["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-y","-i",str(mp3),"-af","volume="+str(gain),"-ar","24000","-ac","1","-c:a","pcm_s16le",str(wav)],check=True,capture_output=True,timeout=90)
            wavs.append(wav)
        pause=root/"tense-pause.wav"
        subprocess.run(["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-y","-f","lavfi","-i",f"anullsrc=r=24000:cl=mono:d={pause_seconds:.3f}","-t",f"{pause_seconds:.3f}","-ar","24000","-ac","1","-c:a","pcm_s16le",str(pause)],check=True,capture_output=True,timeout=30)
        wavs.insert(2,pause)
        listing=root/"concat.txt"
        listing.write_text("".join("file "+chr(34)+str(p)+chr(34)+chr(10) for p in wavs),encoding="utf-8")
        subprocess.run(["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-y","-f","concat","-safe","0","-i",str(listing),"-c:a","pcm_s16le","-ar","24000","-ac","1",str(out_wav)],check=True,capture_output=True,timeout=90)
    return wav_duration(out_wav)

class StudioVoice:
    """Edge Neural plain-text synthesis with a guaranteed Kokoro fallback attempt."""
    def __init__(self, voices: list[str] | None = None, kokoro_voice: str = "am_fenrir", speed: float = 1.06):
        self.voices = voices or ["en-US-AndrewNeural", "en-US-ChristopherNeural"]
        self.kokoro = KokoroVoice(voice=os.environ.get("KOKORO_VOICE", kokoro_voice), speed=speed)
        self.speed = speed
        self.name = "edge-tts:" + self.voices[0]
        self.dramatic_pause_inserted = False
        self.hook_rate = "+6%"
        self.story_rate = "+0%"
        self.fiction_direction = None
        self.applied_direction = None

    def synth(self, text: str, out_wav: Path) -> float:
        import asyncio
        import subprocess
        import tempfile

        clean_text = _clean_edge_text(text)
        edge_error = None
        try:
            import edge_tts
        except Exception as exc:
            edge_tts = None
            edge_error = exc

        self.dramatic_pause_inserted = False
        self.applied_direction = None
        if edge_tts is not None and clean_text:
            for voice in self.voices:
                try:
                    beats=[part.strip() for part in re.split(r"(?<=[.!?])\s+",clean_text) if part.strip()]
                    if len(beats)==4:
                        _synth_emotional_edge_beats(clean_text,out_wav,voice,self.hook_rate,self.story_rate,
                                                    **({"direction": self.fiction_direction} if self.fiction_direction else {}))
                        self.applied_direction = self.fiction_direction
                        self.dramatic_pause_inserted = True
                    else:
                        with tempfile.TemporaryDirectory(prefix="edge-tts-plain-") as tmp:
                            mp3 = Path(tmp) / "voice.mp3"
                            asyncio.run(edge_tts.Communicate(clean_text, voice, rate=edge_rate(self.speed), pitch="+2Hz").save(str(mp3)))
                            subprocess.run(["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-y","-i",str(mp3),"-ac","1","-ar","24000",str(out_wav)],check=True,capture_output=True,timeout=90)
                    self.name = "edge-tts:" + voice + ":native-prosody"
                    return wav_duration(out_wav)
                except Exception as exc:
                    # Includes NoAudioReceived, malformed/unsupported parameters,
                    # transport errors, conversion errors, and other provider failures.
                    edge_error = exc

        # Edge failures are deliberately non-fatal: try the local default voice.
        self.kokoro.speed = self.speed
        try:
            duration = self.kokoro.synth(clean_text or str(text), out_wav)
        except Exception as exc:
            detail = f"; Edge Neural also failed: {edge_error}" if edge_error else ""
            raise VoiceError(f"Edge Neural and Kokoro speech synthesis failed: {exc}{detail}") from exc
        self.name = self.kokoro.name
        return duration
