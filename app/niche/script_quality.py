"""Shared sentence/phrase deduplication for generated and fallback narration."""
from __future__ import annotations
import re

def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.casefold())

def deduplicate_lines(lines: list[str]) -> list[str]:
    kept: list[str] = []
    seen: set[str] = set()
    prior_ngrams: list[set[tuple[str, ...]]] = []
    seen_phrases: set[tuple[str, ...]] = set()
    for raw in lines:
        line = re.sub(r"\s+", " ", str(raw)).strip()
        tokens = _tokens(line)
        normalized = " ".join(tokens)
        if not normalized or normalized in seen:
            continue
        grams = {tuple(tokens[i:i+4]) for i in range(len(tokens)-3)}
        if len(tokens) >= 8 and any(len(grams & old) / max(1, len(grams | old)) >= 0.72 for old in prior_ngrams):
            continue
        if any(tuple(tokens[i:i+n]) in seen_phrases for n in range(4, min(7, len(tokens)+1)) for i in range(len(tokens)-n+1)):
            continue
        seen.add(normalized)
        if grams:
            prior_ngrams.append(grams)
        for n in range(4, min(7, len(tokens)+1)):
            seen_phrases.update(tuple(tokens[i:i+n]) for i in range(len(tokens)-n+1))
        kept.append(line)
    return kept
