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
    import yaml
    config = yaml.safe_load(workflow)
    inputs = config[True]["workflow_dispatch"]["inputs"]
    assert inputs["drive_footage"]["default"] is True
    assert inputs["content_mode"]["default"] == "fiction_preview"
