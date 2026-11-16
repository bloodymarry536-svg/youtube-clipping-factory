"""Free-tier provider selection primitives.

This module deliberately does not infer quota from credentials or assume a provider
is available. A provider is eligible only when a trusted adapter has recently
confirmed free capacity for the requested task. Integrations can be added without
changing the scheduler's policy.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Iterable


class TaskKind(str, Enum):
    VIDEO_RENDER = "video_render"
    TRANSCRIPTION = "transcription"
    METADATA = "metadata"


class CapacityState(str, Enum):
    AVAILABLE = "available"
    EXHAUSTED = "exhausted"
    UNKNOWN = "unknown"
    DISABLED = "disabled"


@dataclass(frozen=True)
class ProviderStatus:
    name: str
    capabilities: frozenset[TaskKind]
    capacity: CapacityState
    free_only: bool = True
    automatic: bool = True
    checked_at: datetime | None = None
    detail: str = ""


@dataclass(frozen=True)
class DispatchDecision:
    provider: str | None
    state: str
    reason: str


# Explicit preference order. Cloudflare/HF are intentionally not listed as video
# renderers: they are small inference services, not general-purpose video machines.
PREFERENCE = {
    TaskKind.VIDEO_RENDER: ("kaggle",),
    TaskKind.TRANSCRIPTION: ("kaggle",),
    TaskKind.METADATA: ("cloudflare_workers_ai", "huggingface_zerogpu", "kaggle"),
}

# Capacity checks go stale quickly. Never dispatch on an old "available" result.
MAX_STATUS_AGE_SECONDS = 15 * 60


def _fresh(status: ProviderStatus, now: datetime) -> bool:
    if status.checked_at is None:
        return False
    checked = status.checked_at
    if checked.tzinfo is None:
        checked = checked.replace(tzinfo=timezone.utc)
    current = now if now.tzinfo else now.replace(tzinfo=timezone.utc)
    age = (current - checked).total_seconds()
    return 0 <= age <= MAX_STATUS_AGE_SECONDS


def choose_provider(
    task: TaskKind,
    statuses: Iterable[ProviderStatus],
    *,
    now: datetime | None = None,
) -> DispatchDecision:
    """Select the first preferred, fresh, explicitly free-capacity provider."""
    current = now or datetime.now(timezone.utc)
    by_name = {item.name: item for item in statuses}

    for name in PREFERENCE[task]:
        status = by_name.get(name)
        if status is None:
            continue
        if not status.free_only or not status.automatic:
            continue
        if task not in status.capabilities:
            continue
        if status.capacity is not CapacityState.AVAILABLE:
            continue
        if not _fresh(status, current):
            continue
        return DispatchDecision(
            provider=name,
            state="ready_to_dispatch",
            reason="Fresh capacity check confirms free capacity for this task.",
        )

    return DispatchDecision(
        provider=None,
        state="waiting_for_capacity",
        reason=(
            "No preferred provider has a fresh, confirmed free-capacity signal. "
            "The job must wait; paid fallback and unverified dispatch are prohibited."
        ),
    )


SAFE_CHECKPOINTS = frozenset({
    "source_validated",
    "media_staged",
    "transcription_saved",
    "clip_plan_saved",
    "render_segment_saved",
    "render_complete",
    "metadata_saved",
    "private_upload_complete",
})


def can_resume_from_checkpoint(checkpoint: str | None) -> bool:
    """Only resume from a persisted, known-safe stage boundary."""
    return checkpoint in SAFE_CHECKPOINTS
