"""Local editorial screening for autonomous illustrative footage."""
from collections import defaultdict
from functools import lru_cache
import io
import re
import subprocess

from .checkpoints import file_digest, fingerprint
from .visual_review import frame

OFF_TOPIC = re.compile(
    r"\b(?:gameplay|playthrough|walkthrough|video game|let s play|cab interior|"
    r"news|riot|protest|council|interview|self driving|assistant|press conference|"
    r"attack|memorial|copyright free|simulation)\b"
)


def pursuit_title(title):
    return bool(re.search(r"\b(?:chase|chasing|pursuit)\b", title, re.I))


def editorial_title_ok(title, *, pursuit=False):
    words = " ".join(re.findall(r"[a-z0-9]+", title.casefold()))
    if OFF_TOPIC.search(words):
        return False
    if pursuit:
        incidental = re.search(r"\b(?:crash|wreck|collision|escort|tow truck|accident)\b", words)
        if incidental and not pursuit_title(words):
            return False
    return True


@lru_cache(maxsize=1)
def screen_version():
    result = subprocess.run(["tesseract", "--version"], check=True, capture_output=True,
                            text=True, timeout=5)
    return fingerprint([result.stdout.splitlines()[0], file_digest(__file__)])


def has_caption_line(tsv, *, minimum_words=3, confidence=65):
    """Detect multiword caption-like text, excluding brief isolated signage."""
    lines = defaultdict(list)
    for row in tsv.splitlines()[1:]:
        fields = row.split("\t", maxsplit=11)
        if len(fields) == 12 and fields[0] == "5" and float(fields[10]) >= confidence:
            if re.search(r"[A-Za-z]{2,}", fields[11]):
                lines[tuple(fields[1:5])].append(int(fields[6]))
    return any(len(words) >= minimum_words for words in lines.values())


def contains_baked_caption(path, duration):
    """Sample only the lower caption band of the unadorned portrait derivative."""
    for fraction in (0.15, 0.36, 0.57, 0.78, 0.92):
        image = frame(path, duration * fraction, size=960)
        h = image.height
        # Sparse text catches longer lines. A narrow single-line pass also
        # catches two-word subtitles against textured scenes.
        for top, bottom, mode, words, confidence in (
            (0.73, 0.96, "11", 3, 65), (0.78, 0.93, "7", 2, 85),
        ):
            buf = io.BytesIO()
            image.crop((0, round(h * top), image.width, round(h * bottom))).save(buf, format="PNG")
            result = subprocess.run(["tesseract", "stdin", "stdout", "--psm", mode, "tsv"],
                                    input=buf.getvalue(), capture_output=True, timeout=8, check=True)
            if has_caption_line(result.stdout.decode(), minimum_words=words, confidence=confidence):
                return True
    return False
