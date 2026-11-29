"""Seeded MIDI arrangements rendered with the General MIDI SoundFont via FluidSynth."""
from __future__ import annotations

import hashlib
import logging
import math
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


def build_dark_trap_midi(seed: str | int | None = None, duration: float = 32.0) -> tuple[bytes, int]:
    """Create a seeded four-bar minor-key 808/trap/synthwave arrangement at 132–140 BPM."""
    if not 1 <= duration <= 60:
        raise ValueError("MIDI duration must be between 1 and 60 seconds.")
    digest = hashlib.sha256(str(seed if seed is not None else "vice-city-dark-trap").encode()).digest()
    bpm = 132 + digest[0] % 9
    root = 36 + digest[1] % 5
    scale = (0, 2, 3, 5, 7, 8, 10)
    bars = max(1, math.ceil(duration * bpm / 240))
    bass, pad, lead, drums = [], [], [], []
    for events, channel, program in ((bass, 0, 38), (pad, 1, 89), (lead, 2, 81)):
        events.append((0, 0, bytes((0xC0 | channel, program))))
    bass_pattern = (0, 0, 6, 3, 0, 5, 6, 3)
    for bar in range(bars):
        base = bar * 1920
        for step, degree in enumerate(bass_pattern):
            tick = base + step * 240
            note = root + scale[degree] - 12
            _note(bass, 0, note, tick, 190, 105 if step in (0, 4) else 82)
        # Slow, wide minor-key pad chords and a restrained upper-register lead.
        chord = [root + scale[0] + 12, root + scale[2] + 12, root + scale[4] + 12]
        for note in chord:
            _note(pad, 1, note, base, 1740, 48)
        for step in (2, 6):
            note = root + 24 + scale[(bar + step) % len(scale)]
            _note(lead, 2, note, base + step * 240, 300, 58)
        for beat in range(4):
            tick = base + beat * 480
            _note(drums, 9, 36, tick, 65, 112)  # kick
            if beat in (1, 3):
                _note(drums, 9, 38, tick, 80, 100)  # snare
            _note(drums, 9, 42, tick, 45, 74)  # closed hat
            _note(drums, 9, 42, tick + 240, 35, 54)
        _note(drums, 9, 46, base + 1680, 100, 60)  # open hat pickup
    return _midi_file([bass, pad, lead, drums], bpm), bpm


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
    """Generate a seeded 132–140 BPM minor-key MIDI groove using FluidR3_GM/GeneralUser."""
    if not 1 <= duration <= 60:
        raise ValueError("Synthwave duration must be between 1 and 60 seconds.")
    if not 8000 <= int(sample_rate) <= 96000:
        raise ValueError("Sample rate must be between 8000 and 96000 Hz.")
    midi, bpm = build_dark_trap_midi(seed, duration)
    log.info("Rendering %s BPM minor-key dark-trap MIDI through FluidSynth.", bpm)
    render_midi(midi, Path(path), duration, sample_rate)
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
