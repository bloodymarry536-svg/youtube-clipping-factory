"""Persistent comparison keys for accepted creator previews."""
from difflib import SequenceMatcher
from pathlib import Path
import re

from PIL import Image

from .checkpoints import file_digest
from .visual_review import samples, signatures


def script_key(text):
    return re.findall(r"\w+", text.casefold())


def closing_question_key(text):
    if not text.rstrip().endswith("?"):
        return []
    closing = re.split(r"(?<=[.!?])\s+", text.strip())[-1]
    return script_key(closing)


def script_repeated(text, history):
    words = script_key(text)
    if not words:
        return False
    closing = closing_question_key(text)
    phrases = set(zip(words, words[1:], words[2:]))
    for record in history:
        prior = record.get("script_key", [])
        previous_closing = record.get("closing_question_key", [])
        if closing and previous_closing and SequenceMatcher(
            None, closing, previous_closing, autojunk=False
        ).ratio() >= 0.9:
            return True
        old = set(zip(prior, prior[1:], prior[2:]))
        if (words == prior or SequenceMatcher(None, words, prior, autojunk=False).ratio() >= 0.82
                or (min(len(old), len(phrases)) >= 12
                    and len(old & phrases) / min(len(old), len(phrases)) >= 0.72)):
            return True
    return False


def media_key(path, row):
    if file_digest(path) != row["sha256"]:
        raise ValueError("Footage changed before history fingerprint")
    return [[value, image.tobytes().hex()] for value, image in signatures(samples(path, row["seconds"]))]


def previous_frames(history):
    return [[(value, Image.frombytes("RGB", (16, 16), bytes.fromhex(rgb)))
             for value, rgb in group]
            for record in history for group in record.get("frame_keys", [])]


def remember(item, root):
    return {"script_key": script_key(item["script"]),
            "closing_question_key": closing_question_key(item["script"]),
            "frame_keys": [media_key(root / "media" / f"{row['source_sha1']}.mp4", row)
                           for shot in item["shots"] if (row := shot.get("provenance"))]}


def backfill(history):
    """Recover comparison keys from exact historical batch manifests where present."""
    import json

    for key, record in history.items():
        if "frame_keys" in record and "script_key" in record:
            continue
        out = Path(record["out"])
        manifest = out / "manifest_reviewed.json"
        if not manifest.is_file():
            continue
        for item in json.loads(manifest.read_text())["items"]:
            if item["card"]["id"] != "gta-" + key:
                continue
            video = Path(item["video"])
            if video.is_file() and file_digest(video) == item["video_sha256"]:
                record.update(remember(item, out / ("gta-" + key)))
            break
