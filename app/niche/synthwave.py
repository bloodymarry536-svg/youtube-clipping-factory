"""Seeded MIDI arrangements rendered with the General MIDI SoundFont via FluidSynth."""
from __future__ import annotations

import hashlib
import logging
import math
import random
import shutil
import struct
import subprocess
import tempfile
import wave
from pathlib import Path

_RATE = 24000
_SF2_CANDIDATES = (
    Path("/usr/share/sounds/sf2/FluidR3_GM.sf2"),
    Path("/usr/share/soundfonts/FluidR3_GM.sf2"),
    Path("/usr/share/sounds/sf2/GeneralUser_GS.sf2"),
)
log = logging.getLogger(__name__)


def _vlq(value: int) -> bytes:
    value = max(0, int(value))
    buffer = value & 0x7F
    out = bytearray()
    while (value := value >> 7):
        buffer <<= 8
        buffer |= ((value & 0x7F) | 0x80)
    while True:
        out.append(buffer & 0xFF)
        if buffer & 0x80:
            buffer >>= 8
        else:
            break
    return bytes(out)


def _track(events: list[tuple[int, int, bytes]]) -> bytes:
    events.sort(key=lambda item: (item[0], item[1]))
    data = bytearray()
    previous = 0
    for tick, _, message in events:
        data.extend(_vlq(tick - previous))
        data.extend(message)
        previous = tick
    data.extend(b"\x00\xff\x2f\x00")
    return b"MTrk" + struct.pack(">I", len(data)) + data


def _midi_file(tracks: list[list[tuple[int, int, bytes]]], bpm: int) -> bytes:
    tempo = round(60_000_000 / bpm)
    conductor = [(0, 0, b"\xff\x51\x03" + tempo.to_bytes(3, "big")),
                 (0, 1, b"\xff\x58\x04\x04\x02\x18\x08")]
    payload = [_track(conductor), *(_track(events) for events in tracks)]
    return b"MThd" + struct.pack(">IHHH", 6, 1, len(payload), 480) + b"".join(payload)


def _note(events, channel: int, note: int, start: int, length: int, velocity: int):
    events.append((start, 2, bytes((0x90 | channel, note, velocity))))
    events.append((start + length, 1, bytes((0x80 | channel, note, 0))))


MUSIC_STYLES = {
    "vice_city_80s_synthwave": {"bpm":118,"programs":(38,89,81),"progression":(0,5,3,4),"drums":"disco"},
    "west_coast_gfunk": {"bpm":94,"programs":(38,81,88),"progression":(0,3,5,4),"drums":"funk"},
    "liberty_dark_heist": {"bpm":136,"programs":(48,38,89),"progression":(0,5,6,4),"drums":"heist"},
    "leonida_midnight_drop": {"bpm":126,"programs":(38,89,81),"progression":(0,6,3,5),"drums":"drop"},
}

def choose_music_style(seed: str | int | None = None) -> str:
    """Select a reproducible but per-video varied style from the video-specific seed."""
    digest=hashlib.sha256(str(seed if seed is not None else "vice-city").encode()).digest()
    return tuple(MUSIC_STYLES)[digest[0] % len(MUSIC_STYLES)]


def build_original_gta_midi(style: str, seed: str | int | None = None,
                            duration: float = 32.0) -> tuple[bytes, int]:
    """Compose an original, seed-varied GTA-inspired arrangement using GM instruments only."""
    if style not in MUSIC_STYLES: raise ValueError(f"Unknown original music style: {style}")
    if not 1 <= duration <= 60: raise ValueError("MIDI duration must be between 1 and 60 seconds.")
    digest=hashlib.sha256(str(seed if seed is not None else style).encode()).digest()
    profile=MUSIC_STYLES[style]; bpm=profile["bpm"]
    root=36 + digest[1] % 12
    scale=(0,2,3,5,7,8,10)
    bars=max(1,math.ceil(duration*bpm/240))
    bass,pad,lead,drums=[],[],[],[]
    for events,channel,program in ((bass,0,profile["programs"][0]),(pad,1,profile["programs"][1]),(lead,2,profile["programs"][2])):
        events.append((0,0,bytes((0xC0|channel,program))))
    progression=list(profile["progression"])
    random.Random(digest[2:10]).shuffle(progression)
    # Seed-dependent chord voicings and melodic motifs ensure per-video variation.
    for bar in range(bars):
        base=bar*1920
        degree=progression[(bar+digest[bar%len(digest)]%2)%len(progression)]
        chord_root=root+scale[degree]+12
        quality=(0,3,7) if style in ("liberty_dark_heist","leonida_midnight_drop") else (0,4,7)
        for interval in quality:
            _note(pad,1,chord_root+interval+(12 if digest[(bar+3)%32]%3==0 else 0),base,1740,44+digest[bar%32]%18)
        pattern_seed=digest[(bar+7)%32]
        for step in range(8):
            tick=base+step*240
            bass_degree=(degree + (step%4 if style=="west_coast_gfunk" else (step*3+pattern_seed)%7))%7
            note=root+scale[bass_degree]-12
            length=210 if style=="west_coast_gfunk" else 180
            _note(bass,0,note,tick,length,94+(pattern_seed%18))
            if style=="liberty_dark_heist" and step in (3,7):
                _note(bass,0,note-12,tick+90,130,72)
        for step in (1,3,5,7):
            degree2=(degree+step+digest[(bar+step)%32]%3)%7
            note=root+24+scale[degree2]
            _note(lead,2,note,base+step*240,260,55+digest[(bar+step+11)%32]%24)
        if style=="vice_city_80s_synthwave":
            kick_beats=(0,2) if pattern_seed%2 else (0,1,3)
            for beat in range(4):
                tick=base+beat*480
                if beat in kick_beats: _note(drums,9,36,tick,70,105)
                _note(drums,9,38,tick+(180 if pattern_seed%3==0 else 240),65,78)
                _note(drums,9,42,tick,40,74)
        elif style=="west_coast_gfunk":
            kick_beats=(0,2,3) if pattern_seed%2 else (0,1,3)
            for beat in kick_beats:
                _note(drums,9,36,base+beat*480,75,112)
            snare_beats=(1,3) if pattern_seed%3 else (2,3)
            for beat in snare_beats:
                _note(drums,9,38,base+beat*480,90,98)
            for step in range(8):
                _note(drums,9,42,base+step*240,35,55+digest[(step+bar)%32]%25)
        elif style=="liberty_dark_heist":
            for beat in range(4):
                tick=base+beat*480
                if beat != (pattern_seed%4): _note(drums,9,36,tick,65,118 if beat==0 else 92)
                if beat in ((1,3) if pattern_seed%2 else (0,3)): _note(drums,9,38,tick,90,108)
                _note(drums,9,42,tick+120,35,48)
        else:
            for beat in range(4):
                tick=base+beat*480
                if beat in ((0,2) if pattern_seed%2 else (0,1,3)): _note(drums,9,36,tick,70,118)
                if beat in ((1,3) if pattern_seed%3 else (2,3)): _note(drums,9,38,tick,90,104)
                _note(drums,9,46, tick+240,80,72)
            _note(drums,9,49,base+1680,120,112)
    return _midi_file([bass,pad,lead,drums],bpm),bpm


def build_dark_trap_midi(seed: str | int | None = None, duration: float = 32.0) -> tuple[bytes, int]:
    """Backward-compatible dark-heist composition wrapper."""
    return build_original_gta_midi("liberty_dark_heist",seed,duration)


def _soundfont() -> Path | None:
    configured = Path(__import__("os").environ.get("FLUIDSYNTH_SOUNDFONT", ""))
    candidates = ([configured] if str(configured) not in {"", "."} else []) + list(_SF2_CANDIDATES)
    return next((path for path in candidates if path.is_file()), None)


def _write_silence(path: Path, duration: float, sample_rate: int, channels: int = 2) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as output:
        output.setnchannels(channels)
        output.setsampwidth(2)
        output.setframerate(sample_rate)
        frames = max(1, int(duration * sample_rate))
        block = b"\x00\x00" * channels * min(frames, 16384)
        while frames:
            count = min(frames, 16384)
            output.writeframesraw(block[:count * channels * 2])
            frames -= count
    return path


def render_midi(midi: bytes, path: Path, duration: float, sample_rate: int = _RATE,
                *, normalize: bool = True) -> Path | None:
    """Render MIDI with FluidSynth; return None and create a silent WAV when unavailable."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    binary, soundfont = shutil.which("fluidsynth"), _soundfont()
    if not binary or not soundfont:
        log.warning("FluidSynth or GM SoundFont unavailable; writing a silent test-safe fallback.")
        _write_silence(path, duration, sample_rate)
        return None
    with tempfile.TemporaryDirectory(prefix="vice-city-midi-") as directory:
        midi_path = Path(directory) / "arrangement.mid"
        raw_path = Path(directory) / "rendered.wav"
        midi_path.write_bytes(midi)
        command = [binary, "-ni", "-g", "0.8", "-r", str(sample_rate),
                   "-F", str(raw_path), str(soundfont), str(midi_path)]
        try:
            subprocess.run(command, check=True, capture_output=True, text=True, timeout=45)
            if not raw_path.is_file() or raw_path.stat().st_size < 44:
                raise RuntimeError("FluidSynth did not produce a usable WAV.")
            if normalize and shutil.which("ffmpeg"):
                subprocess.run([
                    "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                    "-i", str(raw_path), "-af", "loudnorm=I=-14:TP=-1.0:LRA=7",
                    "-ar", str(sample_rate), "-ac", "2", "-t", f"{duration:.4f}", "-c:a", "pcm_s16le", str(path),
                ], check=True, capture_output=True, text=True, timeout=20)
            else:
                shutil.copyfile(raw_path, path)
        except (OSError, subprocess.SubprocessError, RuntimeError) as exc:
            path.unlink(missing_ok=True)
            log.warning("FluidSynth render unavailable (%s); using silent fallback.", exc)
            _write_silence(path, duration, sample_rate)
            return None
    return path


def generate_synthwave_loop(path: Path, duration: float, sample_rate: int = _RATE,
                            seed: str | int | None = None) -> Path:
    """Choose and render one of four original FluidSynth GTA-inspired arrangements per video."""
    if not 1 <= duration <= 60: raise ValueError("Synthwave duration must be between 1 and 60 seconds.")
    if not 8000 <= int(sample_rate) <= 96000: raise ValueError("Sample rate must be between 8000 and 96000 Hz.")
    digest=hashlib.sha256(str(seed if seed is not None else "vice-city").encode()).digest()
    style=choose_music_style(seed)
    midi,bpm=build_original_gta_midi(style,seed,duration)
    log.info("Rendering original %s arrangement at %s BPM through FluidSynth.",style,bpm)
    render_midi(midi,Path(path),duration,sample_rate)
    return Path(path)


def build_transition_midis(seed: str | int = "vice-city-sfx") -> tuple[bytes, bytes]:
    """Return separate GM timpani/sub-impact and crash-cymbal MIDI stems."""
    digest = hashlib.sha256(str(seed).encode()).digest()
    impact, riser = [], []
    impact.append((0, 0, bytes((0xC0, 47))))  # orchestral timpani
    impact.append((0, 0, bytes((0xC1, 38))))  # synth bass sub-drop
    _note(impact, 0, 36 + digest[0] % 5, 0, 720, 112)
    _note(impact, 1, 24 + digest[1] % 5, 0, 900, 118)
    # GM channel-10 crash cymbal is rendered forward then reversed into a rising wash.
    _note(riser, 9, 57, 0, 1200, 108)
    return _midi_file([impact], 120), _midi_file([riser], 120)


def build_gta_showdown_midi(duration: float = 34.0, seed: str | int = "gta-showdown") -> tuple[bytes, int]:
    """Build a four-era MIDI bed with an instrument/program switch at each rank reveal."""
    if not 1 <= duration <= 60:
        raise ValueError("Showdown MIDI duration must be between 1 and 60 seconds.")
    digest=hashlib.sha256(str(seed).encode()).digest()
    bpm=136
    root=36 + digest[0] % 5
    scale=(0,2,3,5,7,8,10)
    programs=(0,81,38,89)  # grand piano, saw lead, synth bass, warm pad
    tracks=[]
    ticks_per_second=bpm*8
    for section,program in enumerate(programs):
        channel=section
        events=[]
        start=round(section*duration/4*ticks_per_second)
        end=round((section+1)*duration/4*ticks_per_second)
        events.append((start,0,bytes((0xC0|channel,program))))
        beat=0
        for tick in range(start,end,480):
            note=root + 12 + scale[(beat+section*2)%len(scale)]
            _note(events,channel,note,tick,min(360,max(120,end-tick)),82 if beat%2==0 else 66)
            beat+=1
        tracks.append(events)
    drums=[]
    for section in range(4):
        start=round(section*duration/4*ticks_per_second)
        _note(drums,9,39,start,100,118)  # rank reveal hand clap
        _note(drums,9,57,start+30,180,100)  # cymbal switch accent
    total_ticks=round(duration*ticks_per_second)
    for tick in range(0,total_ticks,480):
        beat=(tick//480)%4
        _note(drums,9,36,tick,70,108)
        if beat in (1,3):
            _note(drums,9,38,tick,90,96)
        _note(drums,9,42,tick,45,62)
    tracks.append(drums)
    return _midi_file(tracks,bpm),bpm


def generate_showdown_loop(path: Path, duration: float = 34.0,
                           sample_rate: int = _RATE, seed: str | int = "gta-showdown") -> Path:
    """Render the Rank 1-4 era-switch MIDI bed through FluidSynth."""
    midi,_=build_gta_showdown_midi(duration,seed)
    render_midi(midi,Path(path),duration,sample_rate)
    return Path(path)
