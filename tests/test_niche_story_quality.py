from app.niche.cards import Card
from app.niche.story_quality import deterministic_story_script, normalize_story_beats, repeated_content_words, has_repeated_clauses, casino_structure_valid
from app.niche.voice import build_narration_ssml, _ssml_segments
from app.niche.production_quality import strip_publisher_names

def _card(summary=""):
    return Card("GTA 6 Lucia Vice City story","https://rss.example/story","RSS Desk","2026-11-29",summary=summary)

def test_headline_only_candidate_passes_casino_four_beat_word_and_repetition_gates():
    beats=deterministic_story_script(_card())
    spoken=" ".join(beats)
    assert casino_structure_valid(beats) and 55<=len(spoken.split())<=70
    assert not repeated_content_words(spoken) and not has_repeated_clauses(spoken)

def test_bad_free_llm_output_recovers_to_deterministic_casino_structure():
    card=_card("Rockstar confirmed three regions for GTA 6: Vice City, Leonida wetlands, and Grassrivers.")
    beats=normalize_story_beats(["same short line","same short line"],card,card.summary)
    assert casino_structure_valid(beats)
    assert 55<=len(" ".join(beats).split())<=70

def test_repeated_content_word_three_times_is_detected():
    assert repeated_content_words("The hidden detail changes everything. Another detail matters. One detail remains.")=={"detail"}

def test_ssml_beat_prosody_and_reveal_pause():
    text=("Three chips hit the table: the map, vehicles, and character choices. "
          "By the final card, which one actually changes Vice City? "
          "Everyone assumes the map tells the whole story until three regions flip that expectation. "
          "The reveal points back to the map; but is that opening chip the real game-changer, or is another clue waiting?")
    ssml=build_narration_ssml(text); segments=_ssml_segments(ssml)
    assert len(segments)==4
    assert segments[0][1:3]==("+6%","+3Hz")
    assert segments[1][1:3]==("+0%","+4Hz") and segments[1][3]==0
    assert segments[2][1:3]==("-2%","-2Hz") and segments[2][3]==450
    assert segments[3][1:3]==("+0%","-1Hz")
    assert "<break" in ssml and "<prosody" in ssml

def test_publisher_cleanup_preserves_vice_city_but_removes_vice_outlet_attribution():
    assert "Vice City" in strip_publisher_names("This Vice City detail changes everything.")
    assert "According to VICE" not in strip_publisher_names("According to VICE, the source reports a new clue.")


def test_five_creator_formats_rotate_and_topic_selects_a_fit():
    from app.niche.story_archetypes import STORY_FORMATS, choose_story_format, story_format_instructions
    card=_card("A newly confirmed hidden detail appears in the latest GTA 6 update.")
    assert len(STORY_FORMATS)==5 and len(set(STORY_FORMATS))==5
    assert choose_story_format(card)=="timeline_stakes"
    assert all(story_format_instructions(name) for name in STORY_FORMATS)
    # With neutral topic signals, rotation distributes formats rather than repeating one template.
    neutral=_card("A new gameplay feature changes player exploration across the city.")
    selected={choose_story_format(neutral,rotation=i) for i in range(5)}
    assert len(selected)==5


def test_offline_script_uses_complete_headline_and_has_no_noun_chunk_slicing():
    import inspect
    import app.niche.story_quality as writer
    from app.niche.cards import Card
    card = Card("The full headline: Rockstar confirms a new Vice City district",
                "https://rss.example/story", "RSS Desk", "2026-11-29",
                summary="The report explains how the district connects to the wider map and describes its waterfront setting.")
    beats = writer.deterministic_story_script(card, card.summary)
    spoken = " ".join(beats)
    assert "Rockstar confirms a new Vice City district" in spoken
    assert casino_structure_valid(beats)
    source = inspect.getsource(writer)
    assert "_source_fact" not in source and "phrases=[" not in source
    assert "f1=" not in source and "f2=" not in source and "headline.split" not in source


def test_story_normalizer_and_scene_planner_keep_three_and_five_sentence_scripts():
    from app.niche.story_archetypes import build_scene_prompts, validate_story
    card=_card("Rockstar confirmed three regions with coastal roads and wetlands.")
    scripts=[
        [
            "Leonida's coastline could change how every getaway unfolds.",
            "Rockstar confirmed three distinct regions, with coastal roads and wetlands giving players different terrain to explore.",
            "That means familiar routes may not tell the whole story, while the confirmed map details leave one important question open for the next reveal without claiming details that the available report has not yet confirmed."
        ],
        [
            "Leonida's coastline could change how every getaway unfolds.",
            "Rockstar confirmed three distinct regions for GTA six.",
            "The map includes coastal roads and wetlands with different terrain.",
            "That gives players more than one route to consider when plans change.",
            "The wider layout could make each journey feel different as more official details arrive in the latest report."
        ],
    ]
    for script in scripts:
        normalized=normalize_story_beats(script,card,card.summary)
        assert len(normalized)==len(script)
        assert validate_story(normalized)
        assert len(build_scene_prompts(card,normalized))==len(script)
