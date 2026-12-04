import pytest
from app.niche.stage_trace import StageTrace


def test_timing_and_evidence():
    times = iter([1.0, 2.5, 3.0, 4.0])
    trace = StageTrace(clock=lambda: next(times))
    trace.begin("fetch")
    trace.advance("render", evidence={"article_text_present": False})
    trace.finish("rejected")
    assert trace.events == [
        {"stage": "fetch", "status": "completed", "elapsed_s": 1.5,
         "evidence": {"article_text_present": False}},
        {"stage": "render", "status": "rejected", "elapsed_s": 1.0},
    ]


def test_failure_recorded_only_for_active_stage():
    trace = StageTrace(clock=lambda: 1.0)
    trace.begin("render")
    trace.fail_if_running()
    trace.fail_if_running()
    assert len(trace.events) == 1
    assert trace.events[0]["status"] == "failed"


def test_invalid_transition_rejected():
    trace = StageTrace(clock=lambda: 1.0)
    with pytest.raises(RuntimeError):
        trace.finish()
    trace.begin("fetch")
    with pytest.raises(RuntimeError):
        trace.begin("render")
    with pytest.raises(ValueError):
        trace.finish("verified")
    trace.finish()
