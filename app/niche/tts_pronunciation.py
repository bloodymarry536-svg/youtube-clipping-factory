"""TTS-only pronunciation substitutions and text normalization."""
from __future__ import annotations
import re
from .production_quality import normalize_tts_text

# Longest phrases first; these substitutions are applied only to the audio input.
_TTS_PRONUNCIATIONS = (
    ("GTA VI", "G-T-A Six"),
    ("Asmongold", "As-mon-gold"),
    ("Leonida", "Lee-uh-nee-duh"),
    ("Lucia", "Loo-see-uh"),
    ("Rockstar", "Rock-star"),
    ("Port Gellhorn", "Port Gel-horn"),
)

def tts_text(text: str) -> str:
    value = str(text or "")
    for canonical, spoken in _TTS_PRONUNCIATIONS:
        value = re.sub(r"(?<!\\w)" + re.escape(canonical) + r"(?!\\w)",
                       spoken, value, flags=re.I)
    return normalize_tts_text(value)
