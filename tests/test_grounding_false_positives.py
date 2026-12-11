"""Failures seen in niche-daily #156: ordinary sentence-opening words were rejected as unsupported names."""
from app.niche import gemini_writer
from app.niche.source_grounding import claim_evidence_report
from tests.test_production_writer_budget import CARD, GOOD, _providers

SOURCE = ("Travis Scott is filming a music video in Miami with Manni L. Perez. The video is unconfirmed by the studio. "
          "Rockstar has not announced any release date for the song.")


def _unsupported(script, source=SOURCE):
    return [(x["kind"], x["claim"]) for x in claim_evidence_report(script, source)["unsupported_claims"]]


def test_sentence_opening_function_words_are_not_treated_as_names():
    script = ("Since Travis Scott is filming in Miami, fans are watching. Because the video is unconfirmed, "
              "details are thin. Would Rockstar announce a date? Which song it is remains unknown.")
    names = [claim for kind, claim in _unsupported(script) if kind == "name"]
    assert not {"since", "because", "would", "which"} & set(names), names


def test_attribution_entity_drops_the_opening_word_but_keeps_the_real_name():
    assert not [x for x in _unsupported("Since Scott confirmed the video, fans cheered.", SOURCE)
                if x == ("attribution", "Since Scott")]


def test_real_unsupported_names_are_still_rejected():
    flagged = [claim for kind, claim in _unsupported("Leonida fans expect Valvetestapp news in Miami.") if kind == "name"]
    assert "leonida" in flagged and "valvetestapp" in flagged


def test_unsupported_attribution_is_still_rejected():
    assert any(kind == "attribution" for kind, _ in _unsupported("Ivan Pavlovich confirmed the video is real.", SOURCE))


def test_production_prompt_does_not_prime_outside_names_and_asks_for_rumour_labels(monkeypatch):
    calls = _providers(monkeypatch, [GOOD])
    gemini_writer.gemini_script(CARD, source_text=CARD.summary, production_evidence=True)
    prompt = calls[0].split("HEADLINE:")[0]
    assert "Leonida" not in prompt and "Vice City" not in prompt
    assert "GROUNDING RULES" in prompt and "unconfirmed" in prompt


def test_non_production_prompt_is_unchanged(monkeypatch):
    calls = _providers(monkeypatch, [GOOD])
    gemini_writer.gemini_script(CARD, source_text=CARD.summary)
    assert "Vice City / Leonida" in calls[0] and "GROUNDING RULES" not in calls[0]
