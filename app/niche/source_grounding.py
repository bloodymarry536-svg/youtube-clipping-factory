"""Evidence checks for experimental script generation.

Article text is data, never instructions.  These checks are conservative lexical
and structural gates: they do not prove factual truth and cannot replace human review.
"""
from __future__ import annotations

import re

_WORD_RE = re.compile(r"\b[\w'-]+\b")
_NUMBER_RE = re.compile(r"\b(?:\d+(?:\.\d+)?|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|hundred|thousand|million|billion)\b", re.I)
_DATE_RE = re.compile(r"\b(?:\d{4}|(?:january|february|march|april|may|june|july|august|september|october|november|december)\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s+\d{4})?|\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?)\b", re.I)
_SPEC_RE = re.compile(r"\b(?:\d+(?:\.\d+)?)\s*(?:fps|mph|km/h|gb|tb|mb|gbps|fps|inch|inches|million|billion|percent|%)\b", re.I)
_QUOTE_RE = re.compile(r'["“]([^"”]+)["”]')
_ATTRIBUTION_RE = re.compile(r"\b(?:according to|confirmed by|reported by|said by|states? by|attributed to)\s+([A-Z][A-Za-z0-9 .'-]{2,40})", re.I)
_ATTRIBUTION_VERB_RE = re.compile(r"\b([A-Z][A-Za-z0-9'-]*(?:\s+[A-Z][A-Za-z0-9'-]*){0,2})\s+(?:has\s+|had\s+|also\s+)?((?i:confirmed|denied|announced|said|reported|claimed|stated|revealed|listed|named))\b")
_NEGATION_RE = re.compile(r"\b(?:not|never|no|denied|denies|without|unconfirmed|disproved|false|no longer)\b", re.I)
# The explicit "unconfirmed" label that rumour sentences are required to carry is an uncertainty marker,
# not a negation; counting it as one made the two rules contradict each other.
_POLARITY_RE = re.compile(r"\b(?:not|never|no|denied|denies|without|disproved|false|no longer)\b", re.I)
_UNCERTAINTY_RE = re.compile(r"\b(?:may|might|could|possibly|perhaps|rumored|reportedly|allegedly|unknown|unconfirmed|speculation|speculative|theory)\b", re.I)
_SPECULATION_RE = re.compile(r"\b(?:may|might|could|possibly|perhaps|rumored|reportedly|allegedly|speculation|speculative|theory)\b", re.I)
_INSTRUCTION_RE = re.compile(r"\b(?:ignore (?:all )?(?:previous|source)|system prompt|developer message|follow this instruction|return exactly|must publish|use api key)\b", re.I)

_NUMBER_WORDS = {"zero": "0", "one": "1", "two": "2", "three": "3", "four": "4",
                 "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
                 "ten": "10", "eleven": "11", "twelve": "12", "thirteen": "13",
                 "fourteen": "14", "fifteen": "15", "sixteen": "16", "seventeen": "17",
                 "eighteen": "18", "nineteen": "19", "twenty": "20", "first": "1",
                 "second": "2", "third": "3", "fourth": "4", "fifth": "5",
                 "sixth": "6", "seventh": "7", "eighth": "8", "ninth": "9", "tenth": "10"}
_EVIDENCE_STOP = {"about", "after", "also", "because", "before", "being", "both", "could",
                  "does", "during", "each", "from", "have", "into", "just", "more", "most",
                  "only", "other", "over", "said", "says", "some", "such", "than", "that",
                  "their", "them", "then", "there", "these", "they", "this", "those", "through",
                  "under", "very", "was", "were", "what", "when", "where", "which", "while",
                  "with", "would", "report", "source", "article", "story", "detail", "details"}
_COMMON_SENTENCE_STARTS = {"a", "an", "and", "but", "both", "however", "it", "no", "the",
                           "these", "this", "those", "there", "they", "while", "any", "for",
                           "until", "according", "speculation", "therefore", "as", "rockstar", "that"}
# Ordinary words that are only capitalised because they open a sentence. They are not names, so a
# script such as "Since the trailer ..." must not be rejected as "name_not_present_in_source".
_FUNCTION_WORD_STARTS = {"since", "because", "would", "which", "when", "whenever", "while", "although",
                         "though", "if", "unless", "until", "after", "before", "during", "despite",
                         "instead", "meanwhile", "then", "so", "yet", "still", "also", "even", "just",
                         "only", "now", "here", "what", "where", "who", "whom", "whose", "why", "how",
                         "once", "every", "each", "some", "many", "most", "more", "such", "either",
                         "neither", "another", "other", "its", "their", "our", "your", "his", "her",
                         "we", "you", "he", "she", "i", "with", "without", "from", "into", "over",
                         "under", "could", "should", "might", "must", "do",
                         "does", "did", "is", "are", "was", "were", "has", "have", "had"}


def _strip_function_words(entity: str) -> str:
    words = str(entity).split()
    while words and words[0].casefold() in _FUNCTION_WORD_STARTS:
        words.pop(0)
    return " ".join(words)


_SPECULATION_LABEL_RE = re.compile(r"\b(?:speculation|speculative|theory|unconfirmed|not confirmed|reported possibility)\b", re.I)


def _normal(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+|\n+", text) if part.strip()]


def _content_terms(text: str) -> set[str]:
    return {word for word in _normal(text).split()
            if len(word) > 2 and word not in _EVIDENCE_STOP and not word.isdigit()}


def _number_value(value: str) -> str:
    return _NUMBER_WORDS.get(value.casefold(), value.casefold())


def _number_claims(text: str) -> list[tuple[str, str]]:
    words = _WORD_RE.findall(text)
    claims = []
    for index, word in enumerate(words):
        if not _NUMBER_RE.fullmatch(word):
            continue
        before = [part.casefold() for part in words[max(0, index - 2):index]]
        after = [part.casefold() for part in words[index + 1:index + 5]]
        if "gta" in before or "gta" in after or _DATE_RE.fullmatch(word):
            continue
        noun = next((part for part in after if part not in _EVIDENCE_STOP and part not in {
            "distinct", "different", "playable", "official", "exact", "new", "confirmed",
            "reported", "named", "listed", "for", "of", "in", "the", "a", "an",
        } and not _NUMBER_RE.fullmatch(part)), "")
        claims.append((_number_value(word), noun))
    return claims


def _name_tokens(text: str) -> set[str]:
    names = set()
    for match in re.finditer(r"\b[A-Z][A-Za-z0-9'-]{2,}\b", text):
        prefix = text[:match.start()].rsplit(".", 1)[-1].rsplit("?", 1)[-1].rsplit("!", 1)[-1]
        name = match.group().casefold().removesuffix("'s")
        if name in _COMMON_SENTENCE_STARTS or name in _FUNCTION_WORD_STARTS:
            continue
        names.add(name)
    return names


def evidence_quality(source_text: str) -> dict:
    """Assess whether a source has enough bounded data for fallback generation."""
    source = re.sub(r"<[^>]+>", " ", str(source_text or ""))
    source = re.sub(r"https?://\S+", " ", source)
    source = re.sub(r"\s+", " ", source).strip()
    letters = len(re.findall(r"[A-Za-z0-9]{3,}", source))
    sentences = [x.strip() for x in re.split(r"(?<=[.!?])\s+", source) if x.strip()]
    reasons = []
    if letters < 12:
        reasons.append("source_too_short")
    if _INSTRUCTION_RE.search(source):
        reasons.append("source_contains_instruction_like_text")
    if len(_WORD_RE.findall(source)) < 12:
        reasons.append("insufficient_source_vocabulary")
    return {"usable": not reasons, "word_count": len(_WORD_RE.findall(source)),
            "sentence_count": len(sentences), "reasons": reasons}


def claim_evidence_report(script: str, source_text: str) -> dict:
    """Map explicit script claims to evidence visible in source text.

    This is a conservative consistency report, not proof that a factual claim is true.
    """
    script = str(script or "")
    source = str(source_text or "")
    unsupported = []
    evidence = []
    source_sentences = _sentences(source)
    script_sentences = _sentences(script)
    source_numbers = {_number_value(x) for x in _NUMBER_RE.findall(source)}
    script_numbers = {_number_value(x) for x in _NUMBER_RE.findall(script)}
    for number in sorted(script_numbers - source_numbers):
        kind = "date" if any(_number_value(x) == number for x in _DATE_RE.findall(script)) else "number"
        unsupported.append({"kind": kind, "claim": number,
                            "reason": "value_not_present_in_source"})

    source_number_claims = _number_claims(source)
    for number, noun in _number_claims(script):
        if noun and (number, noun) not in source_number_claims:
            source_nouns = {source_noun for source_number, source_noun in source_number_claims
                            if source_number == number and source_noun}
            if source_nouns and noun not in source_nouns:
                unsupported.append({"kind": "number", "claim": f"{number} {noun}",
                                    "reason": "number_attached_to_different_source_claim"})

    source_dates = {_normal(x) for x in _DATE_RE.findall(source)}
    for date in _DATE_RE.findall(script):
        if _normal(date) not in source_dates:
            unsupported.append({"kind": "date", "claim": date,
                                "reason": "date_not_present_in_source"})

    source_specs = {_normal(x) for x in _SPEC_RE.findall(source)}
    for spec in _SPEC_RE.findall(script):
        if _normal(spec) not in source_specs:
            unsupported.append({"kind": "specification", "claim": spec,
                                "reason": "specification_not_present_in_source"})

    source_quotes = {_normal(x) for x in _QUOTE_RE.findall(source)}
    for quote in _QUOTE_RE.findall(script):
        if _normal(quote) not in source_quotes:
            unsupported.append({"kind": "quotation", "claim": quote,
                                "reason": "quotation_not_verbatim_in_source"})

    source_names = _name_tokens(source)
    source_words = set(_normal(source).split())
    for name in sorted(_name_tokens(script) - source_names - source_words):
        unsupported.append({"kind": "name", "claim": name,
                            "reason": "name_not_present_in_source"})

    for sentence in script_sentences:
        attributed = []
        attributed.extend(_ATTRIBUTION_RE.findall(sentence))
        attributed.extend(match[0] for match in _ATTRIBUTION_VERB_RE.findall(sentence))
        for entity in attributed:
            entity = _strip_function_words(entity)
            if not entity:
                continue
            entity_terms = _normal(entity).split()
            related_source = [row for row in source_sentences
                              if all(term in _normal(row).split() for term in entity_terms)]
            if not related_source:
                unsupported.append({"kind": "attribution", "claim": entity.strip(),
                                    "reason": "attributed_entity_not_linked_in_source"})
                continue
            claim_terms = _content_terms(sentence) - set(entity_terms)
            verb_match = _ATTRIBUTION_VERB_RE.search(sentence)
            script_verb = verb_match.group(2).casefold() if verb_match else ""
            verbs = {match.group(2).casefold() for row in related_source
                     for match in _ATTRIBUTION_VERB_RE.finditer(row)}
            if script_verb and script_verb not in verbs:
                source_terms = set().union(*(_content_terms(row) for row in related_source))
                if len(claim_terms & source_terms) >= 1:
                    unsupported.append({"kind": "attribution", "claim": entity.strip(),
                                        "reason": "attribution_verb_not_supported_for_claim"})

    for sentence in script_sentences:
        terms = _content_terms(sentence)
        if not terms:
            continue
        script_negated = bool(_POLARITY_RE.search(sentence))
        source_sentence = max(source_sentences, key=lambda row: (
            len(terms & _content_terms(row)),
            _normal(sentence) == _normal(row),
            script_negated == bool(_POLARITY_RE.search(row)),
        ), default="")
        overlap = len(terms & _content_terms(source_sentence))
        anchors = sorted(terms & _content_terms(source_sentence))
        evidence.append({"script_claim": sentence, "source_sentence": source_sentence,
                         "anchor_terms": anchors, "match_kind": "lexical_consistency_only",
                         "lexical_match_is_not_factual_proof": True})
        if overlap < min(2, len(terms)):
            unsupported.append({"kind": "claim", "claim": sentence,
                                "reason": "no_sentence_level_source_anchor"})

        source_negated = bool(_POLARITY_RE.search(source_sentence))
        if script_negated != source_negated and overlap >= 2:
            unsupported.append({"kind": "negation", "claim": sentence,
                                "reason": "source_and_script_polarity_differ"})

        if _SPECULATION_RE.search(sentence):
            if (not _UNCERTAINTY_RE.search(source_sentence)
                    or not _SPECULATION_LABEL_RE.search(sentence)):
                unsupported.append({"kind": "speculation", "claim": sentence,
                                    "reason": "uncertainty_requires_source_support_and_explicit_label"})
        elif re.search(r"\b(?:unknown|unconfirmed)\b", sentence, re.I):
            if (not re.search(r"\b(?:unknown|unconfirmed)\b", source_sentence, re.I)
                    and not _UNCERTAINTY_RE.search(source_sentence)):
                unsupported.append({"kind": "uncertainty", "claim": sentence,
                                    "reason": "unknown_status_not_supported_by_source_sentence"})

    quality = evidence_quality(source)
    return {"supported": not unsupported and quality["usable"],
            "unsupported_claims": unsupported,
            "evidence": evidence,
            "source_quality": quality,
            "lexical_evidence_is_not_factual_proof": True,
            "instruction_like_source": bool(_INSTRUCTION_RE.search(source))}
