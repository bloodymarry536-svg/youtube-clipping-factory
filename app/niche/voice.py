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
    beats=[x.strip() for x in re.split(r"(?<=[.!?])\\s+",str(text)) if x.strip()]
    if len(beats)!=4: beats=[str(text).strip()]
    root=ET.Element("speak",{"version":"1.0","xmlns":"http://www.w3.org/2001/10/synthesis","xml:lang":"en-US"})
    voice=ET.SubElement(root,"voice",{"name":voice_name})
    settings=[("+7%","+4Hz"),("+0%","+0Hz"),("+0%","-2Hz"),("+5%","+2Hz")]
    for i,beat in enumerate(beats):
        if i==2: ET.SubElement(voice,"break",{"time":"140ms"})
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

class StudioVoice:
    """Edge Neural beat prosody first; plain-text Edge/Kokoro fallback."""
    def __init__(self, voices: list[str] | None = None, kokoro_voice: str = "am_fenrir", speed: float = 1.06):
        self.voices=voices or ["en-US-AndrewNeural","en-US-ChristopherNeural"]
        self.kokoro=KokoroVoice(voice=os.environ.get("KOKORO_VOICE",kokoro_voice),speed=speed)
        self.speed=speed; self.name="edge-tts:"+self.voices[0]
    def _edge_segmented(self, edge_tts, text: str, out_wav: Path, voice: str) -> float:
        import asyncio, subprocess, tempfile, wave
        with tempfile.TemporaryDirectory(prefix="edge-tts-ssml-") as tmp:
            root=Path(tmp); segments=_ssml_segments(build_narration_ssml(text,voice)); files=[]
            for i,(part,rate,pitch,pause_ms) in enumerate(segments):
                if pause_ms:
                    silence=root/f"silence-{i}.wav"
                    with wave.open(str(silence),"wb") as f:
                        f.setnchannels(1); f.setsampwidth(2); f.setframerate(24000)
                        f.writeframes(b"\\x00\\x00"*int(24000*pause_ms/1000))
                    files.append(silence)
                mp3=root/f"beat-{i}.mp3"; wav=root/f"beat-{i}.wav"
                asyncio.run(edge_tts.Communicate(part,voice,rate=rate,pitch=pitch).save(str(mp3)))
                subprocess.run(["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-y","-i",str(mp3),
                                "-ac","1","-ar","24000",str(wav)],check=True,capture_output=True,timeout=90)
                files.append(wav)
            listing=root/"concat.txt"
            listing.write_text("".join("file '"+str(p).replace("'","'\\''")+"'\\n" for p in files),encoding="utf-8")
            subprocess.run(["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-y","-f","concat","-safe","0",
                            "-i",str(listing),"-c:a","pcm_s16le","-ac","1","-ar","24000",str(out_wav)],
                           check=True,capture_output=True,timeout=90)
        return wav_duration(out_wav)
    def synth(self,text: str,out_wav: Path) -> float:
        import asyncio,subprocess,tempfile
        try:
            import edge_tts
            for voice in self.voices:
                try:
                    duration=self._edge_segmented(edge_tts,text,out_wav,voice)
                    self.name="edge-tts:"+voice+":ssml-prosody"; return duration
                except Exception:
                    with tempfile.TemporaryDirectory(prefix="edge-tts-plain-") as tmp:
                        mp3=Path(tmp)/"voice.mp3"; rate=f"{int((self.speed-1.0)*100):+d}%"
                        asyncio.run(edge_tts.Communicate(text,voice,rate=rate).save(str(mp3)))
                        subprocess.run(["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-y","-i",str(mp3),
                                        "-ac","1","-ar","24000",str(out_wav)],check=True,capture_output=True,timeout=90)
                        self.name="edge-tts:"+voice+":plain-fallback"; return wav_duration(out_wav)
        except ImportError: pass
        self.kokoro.speed=self.speed; duration=self.kokoro.synth(text,out_wav); self.name=self.kokoro.name
        return duration
