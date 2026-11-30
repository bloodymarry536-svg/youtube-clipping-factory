"""Dynamic captions: short word groups, the spoken word highlighted. Word timing is estimated from
character count across the measured voiceover length (no forced aligner; approximate by design)."""
from __future__ import annotations
import re

def word_timings(text: str, duration: float) -> list[tuple[str, float, float]]:
    words = text.split()
    if not words or duration <= 0: return []
    weights = [len(w) + 2 + (4 if re.search(r"[.!?,;:]$", w) else 0) for w in words]
    total = sum(weights); t = 0.0; out = []
    for w, k in zip(words, weights):
        d = duration * k / total; out.append((w, round(t, 3), round(t + d, 3))); t += d
    return out

def _ts(sec: float) -> str:
    cs = int(round(sec * 100)); return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"

def _clean(w: str) -> str:
    return re.sub(r"[{}\\]", "", w).replace("\n", " ")

def _bgr(rgb: str) -> str:
    return f"&H00{rgb[4:6]}{rgb[2:4]}{rgb[0:2]}&"

def build_ass(words: list[tuple[str, float, float]], width: int, height: int, accent: str = "ffc400", group: int = 3, font: str = "DejaVu Sans") -> str:
    size = max(16, width // 16)
    head = ("[Script Info]\nScriptType: v4.00+\nPlayResX: %d\nPlayResY: %d\nWrapStyle: 0\n\n[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            "Style: Cap,%s,%d,&H0000C4FF,&H0000C4FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,%d,2,5,%d,%d,%d,1\n\n"
            "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
            ) % (width, height, font, size, max(3, size // 12), width // 10, width // 10, 0)
    hi = _bgr(accent); lines = []
    for g in range(0, len(words), group):
        chunk = words[g:g + group]
        for i, (_, start, end) in enumerate(chunk):
            nxt = chunk[i + 1][1] if i + 1 < len(chunk) else end
            text = " ".join((f"{{\\c{hi}\\fscx115\\fscy115}}{_clean(w)}{{\\c&HFFFFFF&\\fscx100\\fscy100}}" if j == i else f"{{\\c{hi}}}{_clean(w)}") for j, (w, _, _) in enumerate(chunk))
            lines.append(f"Dialogue: 0,{_ts(start)},{_ts(max(nxt, end))},Cap,,0,0,0,,{text}")
    return head + "\n".join(lines) + "\n"


def clip_word_timings(words: list[dict], narration_end: float) -> list[dict]:
    """Keep valid word events strictly inside narration so captions never enter the CTA tail."""
    if narration_end <= 0:
        return []
    clipped = []
    for item in words:
        try:
            word = str(item.get("word", "")).strip()
            start = float(item.get("start", 0))
            end = min(float(item.get("end", 0)), float(narration_end))
        except (TypeError, ValueError):
            continue
        if word and start >= 0 and end > start and start < narration_end:
            clipped.append({"word": word, "start": round(start, 3), "end": round(end, 3)})
    return clipped


def post_cut_caption_lock(words: list[dict], narration_end: float) -> list[dict]:
    """Normalize word events against the final, post-silenceremove waveform.

    The caller must transcribe the edited WAV first. This lock sorts, clamps and rounds
    those post-cut timestamps so ASS rendering cannot accumulate pre-edit timing drift.
    """
    if narration_end <= 0:
        return []
    locked=[]
    for item in words or []:
        try:
            word=str(item.get("word","")).strip()
            start=float(item.get("start",0.0))
            end=float(item.get("end",0.0))
        except (AttributeError,TypeError,ValueError):
            continue
        start=max(0.0,min(float(narration_end),start))
        end=max(0.0,min(float(narration_end),end))
        if word and end>start:
            locked.append({"word":word,"start":round(start,3),"end":round(end,3)})
    locked.sort(key=lambda item:(item["start"],item["end"]))
    return locked
