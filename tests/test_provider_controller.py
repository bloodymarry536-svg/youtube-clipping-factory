from datetime import datetime, timedelta, timezone

from app.provider_controller import (
    CapacityState,
    ProviderStatus,
    TaskKind,
    can_resume_from_checkpoint,
    choose_provider,
)


NOW = datetime(2026, 11, 16, 12, 0, tzinfo=timezone.utc)


def status(name, capacity=CapacityState.AVAILABLE, **kwargs):
    return ProviderStatus(
        name=name,
        capabilities=frozenset(kwargs.pop("capabilities", {TaskKind.VIDEO_RENDER, TaskKind.TRANSCRIPTION, TaskKind.METADATA})),
        capacity=capacity,
        checked_at=kwargs.pop("checked_at", NOW),
        **kwargs,
    )


def test_kaggle_selected_only_with_fresh_confirmed_free_capacity():
    decision = choose_provider(TaskKind.VIDEO_RENDER, [status("kaggle")], now=NOW)
    assert decision.provider == "kaggle"
    assert decision.state == "ready_to_dispatch"


def test_exhausted_kaggle_waits_instead_of_using_ineligible_service():
    decision = choose_provider(
        TaskKind.VIDEO_RENDER,
        [
            status("kaggle", CapacityState.EXHAUSTED),
            status("cloudflare_workers_ai"),
            status("huggingface_zerogpu"),
        ],
        now=NOW,
    )
    assert decision.provider is None
    assert decision.state == "waiting_for_capacity"


def test_unknown_or_stale_capacity_never_dispatches():
    decision = choose_provider(
        TaskKind.VIDEO_RENDER,
        [
            status("kaggle", CapacityState.UNKNOWN),
            status("kaggle", checked_at=NOW - timedelta(minutes=20)),
        ],
        now=NOW,
    )
    assert decision.state == "waiting_for_capacity"


def test_paid_or_manual_provider_is_never_selected():
    decision = choose_provider(
        TaskKind.VIDEO_RENDER,
        [
            status("kaggle", free_only=False),
            status("colab_free", automatic=False),
        ],
        now=NOW,
    )
    assert decision.state == "waiting_for_capacity"


def test_cloudflare_can_only_be_selected_for_metadata():
    cf = status(
        "cloudflare_workers_ai",
        capabilities={TaskKind.METADATA},
    )
    assert choose_provider(TaskKind.METADATA, [cf], now=NOW).provider == "cloudflare_workers_ai"
    assert choose_provider(TaskKind.VIDEO_RENDER, [cf], now=NOW).state == "waiting_for_capacity"


def test_checkpoint_allowlist():
    assert can_resume_from_checkpoint("transcription_saved")
    assert can_resume_from_checkpoint("render_complete")
    assert not can_resume_from_checkpoint("rendering_in_progress")
    assert not can_resume_from_checkpoint(None)
