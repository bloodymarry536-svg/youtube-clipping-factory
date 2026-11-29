"""Declarative, skip-step routing for the Universal Shorts factory.

Skipped stages are never imported or invoked by this module. The scorecard records
zero milliseconds for skipped work because no stage timer is started.
"""
from __future__ import annotations
import os
from dataclasses import dataclass, field
from time import perf_counter
from typing import Callable, Any

DEFAULT_PROFILE = "gta_story_short"

@dataclass(frozen=True)
class ProjectRecipe:
    name: str
    stages: tuple[str, ...]
    description: str = ""
    target_duration_seconds: int | None = None
    cut_seconds: float | None = None

PROJECT_RECIPES = {
    "gta_story_short": ProjectRecipe("gta_story_short", (
        "community_news_scout", "five_archetype_scriptwriter",
        "hybrid_pollinations_veo_visuals", "edge_neural_voice",
        "whisper_word_alignment", "fluidsynth_beat_sfx", "youtube_upload",
    ), "Source-led GTA story Short."),
    "viral_beat_edit": ProjectRecipe("viral_beat_edit", (
        "veo_pollinations_fast_cuts", "yellow_hook_banner",
        "fluidsynth_beat_sfx", "youtube_upload",
    ), "Fourteen-second cinematic beat-drop edit.", 14, 1.8),
    "stream_highlight": ProjectRecipe("stream_highlight", (
        "rights_gated_stream_adapter", "whisper_captions",
        "fluidsynth_sfx", "youtube_upload",
    ), "Rights-cleared stream highlight."),
}

STAGE_MODULES = {
    "community_news_scout": "app.niche.collect",
    "five_archetype_scriptwriter": "app.niche.story_archetypes",
    "hybrid_pollinations_veo_visuals": "app.niche.cinematic",
    "edge_neural_voice": "app.niche.voice",
    "whisper_word_alignment": "app.rendering",
    "fluidsynth_beat_sfx": "app.niche.compose",
    "veo_pollinations_fast_cuts": "app.niche.video_backend",
    "yellow_hook_banner": "app.rendering",
    "rights_gated_stream_adapter": "app.niche.stream_highlight",
    "whisper_captions": "app.rendering",
    "fluidsynth_sfx": "app.niche.compose",
    "youtube_upload": "app.youtube_publisher",
}

@dataclass
class RouteScorecard:
    profile: str
    active: list[dict[str, Any]] = field(default_factory=list)
    skipped: list[dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {"profile": self.profile, "active": self.active, "skipped": self.skipped,
                "skipped_stage_count": len(self.skipped),
                "skipped_overhead_ms": sum(x["overhead_ms"] for x in self.skipped)}

def get_project_profile(value: str | None = None) -> ProjectRecipe:
    name = (value or os.getenv("PROJECT_PROFILE") or DEFAULT_PROFILE).strip()
    try:
        return PROJECT_RECIPES[name]
    except KeyError as exc:
        raise ValueError(f"Unknown PROJECT_PROFILE {name!r}; choose {', '.join(PROJECT_RECIPES)}") from exc

def route_stages(profile: str | None = None) -> tuple[ProjectRecipe, RouteScorecard]:
    recipe = get_project_profile(profile)
    score = RouteScorecard(recipe.name)
    score.active.extend({"stage": stage, "module": STAGE_MODULES[stage], "status": "selected"}\n                        for stage in recipe.stages)
    for stage, module in STAGE_MODULES.items():
        if stage not in recipe.stages:
            score.skipped.append({"stage": stage, "module": module, "status": "skipped", "overhead_ms": 0.0})
    return recipe, score

def execute_recipe(handlers: dict[str, Callable[[], Any]], profile: str | None = None):
    """Run only registered handlers in recipe order; absent handlers fail closed."""
    recipe, score = route_stages(profile)
    outputs = {}
    for stage in recipe.stages:
        handler = handlers.get(stage)
        if handler is None:
            raise RuntimeError(f"Required stage handler is not registered: {stage}")
        started = perf_counter()
        outputs[stage] = handler()
        score.active.append({"stage": stage, "status": "complete",
                             "duration_ms": round((perf_counter() - started) * 1000, 3)})
    return outputs, score
