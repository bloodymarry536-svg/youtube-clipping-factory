"""TTS-only pronunciation substitutions and text normalization."""
from __future__ import annotations
import re
from .production_quality import normalize_tts_text

_TTS_PRONUNCIATIONS={"Leonida":"Lee-uh-nye-duh","Port Gellhorn":"Port Gel-horn"}

def tts_text(text: str) -> str:
    value=normalize_tts_text(text)
    for canonical,spoken in _TTS_PRONUNCIATIONS.items():
        value=re.sub(r"\\b"+re.escape(canonical)+r"\\b",spoken,value,flags=re.I)
    return value
