import pytest
from scripts.reviewed_sample import BEATS, APPROVED, safe_mode
from app.niche.story_quality import casino_structure_valid
from app.niche.local_visual_director import _concepts


def test_supervised_sample_script_and_reviewed_concepts():
    assert casino_structure_valid(BEATS)
    assert len(APPROVED)==2
    assert len({r["sha256"] for r in APPROVED.values()})==2
    assert all(_concepts(beat)&{"city","street"} for beat in BEATS)
    assert all(set(r["concepts"])&_concepts(" ".join(BEATS)) for r in APPROVED.values())


def test_supervised_sample_never_runs_with_publishing_enabled(monkeypatch):
    for name,value in (("NICHE_SUPERVISED_SAMPLE","1"),("NICHE_REQUIRE_TWO_FRESH","1"),
                       ("NICHE_CONTEXT_VISUALS","1"),("YOUTUBE_UPLOAD_ENABLED","false"),
                       ("YOUTUBE_PUBLIC_AUTOPUBLISH_ENABLED","true")):
        monkeypatch.setenv(name,value)
    with pytest.raises(ValueError,match="non-publishing"):
        safe_mode()
