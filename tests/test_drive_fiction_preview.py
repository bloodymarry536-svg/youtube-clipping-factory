import pytest
from app.niche.drive_fiction_preview import select_candidates
from app.niche.run import run
from datetime import date
from pathlib import Path


def entry(i, category, name):
    return {"id": str(i), "category": category, "name": name,
            "mimeType": "video/mp4", "size": "100"}


def test_selection_uses_four_distinct_beat_categories():
    entries = [entry(1,"openers","taxi_city.mp4"),
               entry(2,"investigation","radio_tower.mp4"),
               entry(3,"suspense","voice_warning.mp4"),
               entry(4,"reveals","final_broadcast.mp4"),
               entry(5,"chase","sports_car.mp4")]
    picks = select_candidates(entries, ["taxi city","radio tower","voice warning","final broadcast"], "story")
    assert [e["id"] for e, _ in picks] == ["1","2","3","4"]
    assert all(matches for _, matches in picks)


def test_insufficient_distinct_media_fails_closed():
    with pytest.raises(RuntimeError, match="No distinct eligible"):
        select_candidates([entry(1,"suspense","dark.mp4")], ["a","b","c","d"], "story")


@pytest.mark.parametrize("fiction,publication", [(False,False),(True,True),(False,True)])
def test_drive_review_cannot_enter_publication(tmp_path, fiction, publication):
    with pytest.raises(ValueError, match="non-public fiction"):
        run(Path("unused"), tmp_path, Path("unused"), date.today(),
            fiction_preview=fiction, publication=publication, drive_preview=True)


def test_workflow_drive_secret_is_scoped_to_review_step():
    workflow = Path(".github/workflows/niche-daily.yml").read_text()
    review = workflow.split("      - name: Build Drive-backed fiction review\n",1)[1].split("      - name:",1)[0]
    assert "env.CONTENT_MODE == 'fiction_preview' && inputs.drive_footage" in review
    assert "--fiction-preview --drive-preview" in review
    assert "secrets.DRIVE_SERVICE_ACCOUNT_JSON" in review
    assert "default: false" in workflow


def test_directed_selection_rejects_unrelated_and_generic_word_only():
    entries = [entry(1, "openers", "tank_mechanic.mp4"),
               entry(2, "investigation", "delivery_trucks.mp4"),
               entry(3, "chase", "hurricane_through_coastal.mp4"),
               entry(4, "reveals", "office_parking.mp4")]
    beats = ["mechanic tank", "delivery trucks", "tank chase through expressway", "office parking"]
    with pytest.raises(RuntimeError, match="No distinct eligible Drive candidate for beat 3"):
        select_candidates(entries, beats, "story", require_meaningful_match=True)
    entries.append(entry(5, "chase", "tank_chase.mp4"))
    picks = select_candidates(entries, beats, "story", require_meaningful_match=True)
    assert [e["id"] for e, _ in picks] == ["1", "2", "5", "4"]


def test_gap_report_checks_all_beats_and_does_not_authorize_generation():
    from app.niche.drive_fiction_preview import footage_gap_report
    entries = [entry(1, "openers", "unrelated_car.mp4"),
               entry(2, "investigation", "delivery_trucks.mp4"),
               entry(3, "chase", "hurricane_through_coastal.mp4"),
               entry(4, "reveals", "ceiling_creature.mp4")]
    beats = ["mechanic tank", "delivery trucks", "tank chase through expressway", "office parking"]
    report = footage_gap_report(entries, beats)
    assert [row["beat"] for row in report] == [1, 2, 3, 4]
    assert [row["blocking"] for row in report] == [True, False, True, True]
    assert report[1]["leads"][0]["drive_id"] == "2"
    assert all(not row["visual_match_verified"] and not row["generation_authorized"] for row in report)


def test_directed_selection_can_use_relevant_clip_outside_preferred_category():
    from app.niche.drive_fiction_preview import footage_gap_report
    entries = [entry(1, "chase", "mechanic_tank.mp4"),
               entry(2, "reveals", "delivery_trucks.mp4"),
               entry(3, "openers", "expressway_pursuit.mp4"),
               entry(4, "investigation", "office_parking.mp4"),
               entry(5, "openers", "unrelated_car.mp4")]
    beats = ["mechanic tank", "delivery trucks", "expressway pursuit", "office parking"]
    picks = select_candidates(entries, beats, "story", require_meaningful_match=True)
    assert [e["id"] for e, _ in picks] == ["1", "2", "3", "4"]
    assert all(not row["blocking"] for row in footage_gap_report(entries, beats))
    assert all(not row["visual_match_verified"] for row in footage_gap_report(entries, beats))


def test_directed_selection_prefers_category_when_evidence_equal():
    entries = [entry(1, "chase", "mechanic_tank.mp4"),
               entry(2, "openers", "mechanic_tank.mp4"),
               entry(3, "investigation", "delivery_trucks.mp4"),
               entry(4, "chase", "expressway_pursuit.mp4"),
               entry(5, "reveals", "office_parking.mp4")]
    beats = ["mechanic tank", "delivery trucks", "expressway pursuit", "office parking"]
    picks = select_candidates(entries, beats, "story", require_meaningful_match=True)
    assert picks[0][0]["id"] == "2"


def test_folder_advisory_does_not_block_cross_category_use():
    from app.niche.drive_fiction_preview import footage_gap_report
    entries = [entry(1, "chase", "mechanic_tank.mp4")]
    report = footage_gap_report(entries, ["mechanic tank", "delivery trucks", "expressway pursuit", "office parking"])
    assert not report[0]["blocking"]
    warning = report[0]["folder_advisories"][0]
    assert warning["current_category"] == "chase"
    assert "openers" in warning["preferred_categories"]
    assert warning["status"] == "folder_preference_mismatch"
    assert not warning["blocking"] and not warning["move_authorized"]
    assert not warning["visual_match_verified"]
    assert report[1]["folder_advisories"] == []
