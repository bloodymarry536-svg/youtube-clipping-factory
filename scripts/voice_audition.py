"""Audio-only, opt-in voice comparison using locked Short V1 prosody.
No video render, paid API, model download or publication.
"""
import json
import os
import re
import subprocess
from pathlib import Path

from app.niche.voice import StudioVoice, VoiceError, wav_duration
from app.niche.tts_pronunciation import tts_text
from app.niche.impact_voice import sentence_plan
from scripts.reviewed_sample import BEATS

VOICES=("en-US-GuyNeural","en-US-EricNeural","en-US-BrianNeural")


def no_fallback(*args,**kwargs):
    raise VoiceError("Audition requires the exact named Edge voice; no fallback")


def audition(output):
    if os.environ.get("NICHE_IMPACT_VOICE")!="1":
        raise ValueError("Use locked impact voice pacing for fair comparison")
    root=Path(output)
    root.mkdir(parents=True,exist_ok=True)
    narration=" ".join(BEATS)
    spoken=tts_text(narration)
    report={"script":narration,"prosody":sentence_plan(spoken),"samples":[],"failed":[]}
    for name in VOICES:
        voice=StudioVoice(voices=[name])
        voice.kokoro.synth=no_fallback
        wav=root/(name+".wav")
        mp3=root/(name+".mp3")
        try:
            voice.synth(spoken,wav)
            if not voice.name.startswith("edge-tts:"+name+":") or not voice.dramatic_pause_inserted:
                raise ValueError("Audition used unexpected voice or pacing")
            duration=wav_duration(wav)
            if not 11.7<=duration<=57.7:
                raise ValueError("Narration duration outside existing gate")
            subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-i",str(wav),
                            "-c:a","libmp3lame","-b:a","96k",str(mp3)],
                           check=True,capture_output=True,timeout=15)
            if mp3.stat().st_size<=100:
                raise ValueError("Missing audio output")
            report["samples"].append({"voice":voice.name,"file":mp3.name,
                "duration_s":round(duration,3),
                "words_per_minute":round(len(re.findall(r"\b[\w'-]+\b",narration))*60/duration,1)})
            print("Audition ready:",name,round(duration,2),"seconds",flush=True)
        except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:
            mp3.unlink(missing_ok=True)
            report["failed"].append({"voice":name,"error_type":type(exc).__name__})
            print("Audition unavailable:",name,type(exc).__name__,flush=True)
        finally:
            wav.unlink(missing_ok=True)
    (root/"audition.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    if len(report["samples"])!=len(VOICES):
        raise ValueError("Not all three requested voices were synthesized; partial pack retained")
    return report


if __name__=="__main__":
    audition("out/voice-audition")
