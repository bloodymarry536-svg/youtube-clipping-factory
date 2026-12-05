"""Bounded, source-backed narration used by the production recovery path."""
from difflib import SequenceMatcher
import re

from .production_quality import strip_spoken_ctas
from .publication_originality import script_key
from .source_grounding import claim_evidence_report, evidence_quality
from .story_quality import casino_structure_valid


class InsufficientStoryEvidence(ValueError):
    """The candidate cannot supply a grounded production script."""


def evidence_sentences(card, article):
    evidence = []
    headline = script_key(card.title.rsplit(" - ", 1)[0])
    source = re.sub(r"https?://\S+|<[^>]+>", " ", article or card.summary or "")
    if not evidence_quality(source)["usable"]:
        return evidence
    for sentence in re.split(r"(?<=[.!?])\s+", source[:5000]):
        sentence = " ".join(sentence.split()).strip(" -•")
        words = script_key(sentence)
        if len(words) < 8 or not sentence.endswith(".") or not sentence[:1].isupper():
            continue
        if SequenceMatcher(None, headline, words, autojunk=False).ratio() >= 0.65:
            continue
        if any(SequenceMatcher(None, script_key(old), words, autojunk=False).ratio() >= 0.82 for old in evidence):
            continue
        evidence.append(sentence)
        if len(evidence) == 14:
            break
    return evidence


def require_story_evidence(card, article):
    sentences = evidence_sentences(card, article)
    if len(sentences) < 3 or len(script_key(" ".join(sentences))) < 45:
        raise InsufficientStoryEvidence("Insufficient distinct article facts before writing")
    return sentences


def local_story_angles(sentences):
    """Select complete facts without padding. Offer one factually distinct retry."""
    chosen = []
    source = " ".join(sentences)
    for size in (4, 3, 5):
        for start in range(len(sentences) - size + 1):
            beats = sentences[start:start + size]
            if chosen and len(set(beats) - set(chosen)) < 2:
                continue
            text = " ".join(beats)
            if (strip_spoken_ctas(text) != text or not casino_structure_valid(beats)
                    or not claim_evidence_report(text, source)["supported"]):
                continue
            yield beats
            if chosen:
                return
            chosen = beats
