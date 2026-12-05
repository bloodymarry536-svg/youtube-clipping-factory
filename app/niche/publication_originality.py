"""Offline originality evidence for the durable publication journal."""
from difflib import SequenceMatcher
from pathlib import Path
import re
import subprocess

from PIL import Image

from .publication_history import PROTECTED_STATUSES


class RepeatedPublication(ValueError):
    """A protected publication matches the candidate."""


def script_key(text):
    return re.findall(r"\w+", text.casefold())


def closing_question_key(text):
    if not text.rstrip().endswith("?"):
        return []
    return script_key(re.split(r"(?<=[.!?])\s+", text.strip())[-1])


def closing_repeated(current, previous):
    return bool(current and previous and SequenceMatcher(
        None, current, previous, autojunk=False
    ).ratio() >= 0.9)


def sentence_key(text):
    return [words for sentence in re.split(r"(?<=[.!?])\s+", text)
            if len(words := script_key(sentence)) >= 8]


def sentences_repeated(sentences, prior):
    matched = set()
    for sentence in sentences:
        for index, old in enumerate(prior):
            if index not in matched and script_repeated(sentence, old):
                matched.add(index)
                break
    return len(matched) >= 2 and len(matched) * 2 >= min(len(sentences), len(prior))


def script_repeated(words, prior):
    if not words or not prior:
        return False
    if SequenceMatcher(None, words, prior, autojunk=False).ratio() >= 0.82:
        return True
    phrases = set(zip(words, words[1:], words[2:]))
    old = set(zip(prior, prior[1:], prior[2:]))
    return min(len(old), len(phrases)) >= 12 and len(old & phrases) / min(len(old), len(phrases)) >= 0.72


def timeline_key(path: Path, seconds: float):
    # Focus on the story before the shared CTA, and reduce the weight of captions.
    frames = subprocess.check_output([
        "ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-i", str(path), "-an",
        "-vf", f"fps={12 / seconds:.9f},crop=iw:ih*0.65:0:0,scale=16:16",
        "-frames:v", "12", "-pix_fmt", "rgb24", "-threads", "1",
        "-f", "rawvideo", "pipe:1",
    ], timeout=90)
    frame_size = 16 * 16 * 3
    if len(frames) != 12 * frame_size:
        raise ValueError("The rendered story did not yield twelve timeline samples.")
    keys = []
    for offset in range(0, len(frames), frame_size):
        pixels = Image.frombytes("RGB", (16, 16), frames[offset:offset + frame_size])
        gray = pixels.resize((9, 8)).convert("L").tobytes()
        dhash = sum((gray[y * 9 + x] > gray[y * 9 + x + 1]) << (y * 8 + x)
                    for y in range(8) for x in range(8))
        keys.append([dhash, pixels.resize((4, 4)).tobytes().hex()])
    return keys


def _frame_matches(current, previous):
    current_hash, current_color = current
    old_hash, old_color = previous
    structure_delta = (current_hash ^ old_hash).bit_count()
    color_delta = sum(abs(a - b) for a, b in zip(
        bytes.fromhex(current_color), bytes.fromhex(old_color)
    )) / 48
    return ((structure_delta <= 8 and color_delta <= 12)
            or (structure_delta <= 27 and color_delta <= 9))


def timeline_repeated(current, previous):
    # An ordered, one-to-one alignment tolerates modest trims and time shifts.
    aligned = [0] * (len(previous) + 1)
    for frame in current:
        row = [0]
        for index, old in enumerate(previous):
            close = _frame_matches(frame, old)
            row.append(max(row[-1], aligned[index + 1], aligned[index] + int(close)))
        aligned = row
    return aligned[-1] >= 8


def footage_reordered(current, previous):
    # Require a stronger match when the sequence itself is different.
    required = 10
    if min(len(current), len(previous)) < required:
        return False
    matches = [[index for index, old in enumerate(previous) if _frame_matches(frame, old)]
               for frame in current]
    owners = {}

    def assign(index, seen):
        for old in matches[index]:
            if old in seen:
                continue
            seen.add(old)
            if old not in owners or assign(owners[old], seen):
                owners[old] = index
                return True
        return False

    for index in range(len(matches)):
        assign(index, set())
        if len(owners) >= required:
            return True
    return False


def publication_evidence(clip):
    text = clip.get("commentary")
    seconds = clip.get("story_seconds")
    if (not isinstance(text, str) or len(script_key(text)) < 12
            or type(seconds) not in (int, float) or not 7 <= seconds <= 58):
        raise ValueError("Original-news publication requires measured narration and its script.")
    return {"script_key": script_key(text), "sentence_key": sentence_key(text),
            "timeline_key": timeline_key(Path(clip["path"]), seconds),
            "closing_question_key": closing_question_key(text)}


def _protected_entries(history, exclude_clip_key=None):
    return (entry for entry in history["entries"]
            if entry["status"] in PROTECTED_STATUSES and entry["clip_key"] != exclude_clip_key)


def assert_script_originality(history, text):
    words, sentences = script_key(text), sentence_key(text)
    closing = closing_question_key(text)
    for entry in _protected_entries(history):
        prior = entry.get("originality_evidence", {})
        if closing_repeated(closing, prior.get("closing_question_key", [])):
            raise RepeatedPublication(
                f"Publication blocked by originality check: repeated closing question ({entry['clip_key']})."
            )
        if (script_repeated(words, prior.get("script_key", []))
                or sentences_repeated(sentences, prior.get("sentence_key", []))):
            raise RepeatedPublication(
                f"Publication blocked by originality check: repeated narration ({entry['clip_key']})."
            )


def repeated_evidence(entry, digest, evidence):
    if (entry.get("clip_sha256") == digest
            or any(upload.get("clip_sha256") == digest for upload in entry.get("uploads", []))):
        return "identical rendered file"
    previous = entry.get("originality_evidence", {})
    if (script_repeated(evidence["script_key"], previous.get("script_key", []))
            or sentences_repeated(evidence.get("sentence_key", []), previous.get("sentence_key", []))):
        return "repeated narration"
    if closing_repeated(evidence.get("closing_question_key", []), previous.get("closing_question_key", [])):
        return "repeated closing question"
    if timeline_repeated(evidence["timeline_key"], previous.get("timeline_key", [])):
        return "repeated visual timeline"
    if footage_reordered(evidence["timeline_key"], previous.get("timeline_key", [])):
        return "reordered footage from a protected Short"
    return None

def assert_render_originality(history, digest, evidence, *, exclude_clip_key=None):
    for entry in _protected_entries(history, exclude_clip_key):
        reason = repeated_evidence(entry, digest, evidence)
        if reason:
            raise RepeatedPublication(f"Publication blocked by originality check: {reason} ({entry['clip_key']}).")
