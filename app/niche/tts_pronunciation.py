"""Text-only pronunciation substitutions for the am_michael TTS input."""
from __future__ import annotations
import re

# Keep canonical spellings in captions, metadata, and manifests; apply only to TTS input.
_TTS_PRONUNCIATIONS = {
    "Leonida": "Lee-uh-nye-duh",
    "Port Gellhorn": "Port Gel-horn",
}

def tts_text(text: str) -> str:
    for canonical, spoken in _TTS_PRONUNCIATIONS.items():
        text=re.sub(r"\\b"+re.escape(canonical)+r"\\b",spoken,text,flags=re.IGNORECASE)
    return text
