import pytest
from app.niche.project_router import route_stages, execute_recipe, get_project_profile
from app.niche.story_archetypes import ARCHETYPES, choose_archetype, validate_story, build_scene_prompts, make_story
from app.niche.cards import Card

def test_viral_beat_edit_skips_llm_tts_whisper_and_stream_worker():
    recipe, score = route_stages("viral_beat_edit")
    assert recipe.stages == ("veo_pollinations_fast_cuts", "yellow_hook_banner", "fluidsynth_beat_sfx", "youtube_upload")
    skipped = {x["stage"] for x in score.skipped}
    assert {"five_archetype_scriptwriter", "edge_neural_voice", "whisper_word_alignment",
            "community_news_scout", "rights_gated_stream_adapter"} <= skipped
    assert all(x["overhead_ms"] == 0.0 for x in score.skipped)

def test_stream_highlight_skips_llm_and_image_generation():
    recipe, score = route_stages("stream_highlight")
    assert recipe.stages == ("rights_gated_stream_adapter", "whisper_captions", "fluidsynth_sfx", "youtube_upload")
    skipped = {x["stage"] for x in score.skipped}
    assert {"five_archetype_scriptwriter", "hybrid_pollinations_veo_visuals",
            "veo_pollinations_fast_cuts"} <= skipped

def test_gta_story_recipe_activates_full_story_chain():
    recipe, score = route_stages("gta_story_short")
    assert recipe.stages == ("community_news_scout", "five_archetype_scriptwriter",
        "hybrid_pollinations_veo_visuals", "edge_neural_voice", "whisper_word_alignment",
        "fluidsynth_beat_sfx", "youtube_upload")
    assert "rights_gated_stream_adapter" in {x["stage"] for x in score.skipped}

def test_execute_recipe_calls_only_active_handlers():
    called = []
    outputs, score = execute_recipe({name: (lambda n=name: called.append(n) or n)
                                     for name in ("veo_pollinations_fast_cuts", "yellow_hook_banner",
                                                  "fluidsynth_beat_sfx", "youtube_upload")},
                                    "viral_beat_edit")
    assert called == list(outputs)
    assert not ({"five_archetype_scriptwriter", "edge_neural_voice",
                 "whisper_word_alignment"} & set(called))
    assert score.as_dict()["skipped_overhead_ms"] == 0.0

def test_unknown_profile_fails_clearly():
    with pytest.raises(ValueError):
        get_project_profile("not-a-profile")

def test_five_archetypes_and_four_scene_prompts():
    card = Card("GTA 6 hidden Lucia character mystery", "https://example.com/story",
                "Test", "2026-11-29", summary="Lucia is connected to a hidden mystery in Vice City.")
    assert len(ARCHETYPES) == 6
    beats = [
      "This Vice City clue changes Lucia's story and gives the mystery a concrete starting point for players.",
      "But the source links Lucia to a hidden location beside the coastal district, while leaving the precise mission, timing, and gameplay consequences unconfirmed.",
      "Therefore, viewers can separate the reported character connection from speculation, revisit the original source, and wait for primary evidence before treating any theory as a confirmed story reveal.",
      "Would you investigate Lucia's clue first, or wait for Rockstar to explain how the location fits into the wider Vice City mystery?",
    ]
    assert validate_story(beats)
    story = make_story(card, beats, "character_lore_mystery")
    assert len(story.scene_prompts) == 4
    assert len(set(story.scene_prompts)) == 4

def test_archetype_selection_is_deterministic_and_topic_aware():
    card = Card("GTA RP streamer sets a speedrun record", "https://example.com/stream",
                "Test", "2026-11-29", summary="A streamer discusses a GTA RP record.")
    assert choose_archetype(card) == "streamer_player_discovery"
