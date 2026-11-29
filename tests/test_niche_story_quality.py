from app.niche.cards import Card
from app.niche.story_quality import deterministic_story_script, normalize_story_beats, repeated_content_words, has_repeated_clauses
from app.niche.voice import build_narration_ssml, _ssml_segments
from app.niche.production_quality import strip_publisher_names
def _card(summary=""):
    return Card("GTA 6 Lucia Vice City story","https://rss.example/story","RSS Desk","2026-11-29",summary=summary)
def test_headline_only_candidate_passes_four_beat_word_and_repetition_gates():
    beats=deterministic_story_script(_card()); spoken=" ".join(beats)
    assert len(beats)==4 and 78<=len(spoken.split())<=98
    assert beats[1].startswith("But ") and beats[2].startswith("Therefore") and beats[3].endswith("?")
    assert not repeated_content_words(spoken) and not has_repeated_clauses(spoken)
def test_bad_free_llm_output_recovers_from_rss_candidate():
    card=_card("Rockstar confirmed three regions for GTA 6: Vice City, Leonida wetlands, and Grassrivers.")
    beats=normalize_story_beats(["same short line","same short line"],card,card.summary)
    spoken=" ".join(beats)
    assert len(beats)==4 and 78<=len(spoken.split())<=98
    assert not repeated_content_words(spoken) and not has_repeated_clauses(spoken)
def test_repeated_content_word_three_times_is_detected():
    assert repeated_content_words("The hidden detail changes everything. Another detail matters. One detail remains.")=={"detail"}
def test_ssml_beat_prosody_and_reveal_pause():
    text="This Vice City detail changes everything. But the feed reports a new clue. Therefore, inspect the evidence before deciding. Would you investigate first, or wait for proof?"
    ssml=build_narration_ssml(text); segments=_ssml_segments(ssml)
    assert len(segments)==4
    assert segments[0][1:3]==("+7%","+4Hz")
    assert segments[1][1:3]==("+0%","-2Hz") and segments[1][3]==140
    assert segments[3][1:3]==("+5%","+2Hz")
    assert "<break" in ssml and "<prosody" in ssml

def test_publisher_cleanup_preserves_vice_city_but_removes_vice_outlet_attribution():
    assert "Vice City" in strip_publisher_names("This Vice City detail changes everything.")
    assert "According to VICE" not in strip_publisher_names("According to VICE, the source reports a new clue.")
