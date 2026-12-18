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
    assert "env.CONTENT_MODE == 'fiction_public' || (env.CONTENT_MODE == 'fiction_preview' && (github.event_name == 'schedule' || inputs.drive_footage))" in review
    assert "--fiction-preview --drive-preview" in review
    assert "secrets.DRIVE_SERVICE_ACCOUNT_JSON" in review
    import yaml
    config = yaml.safe_load(workflow)
    inputs = config[True]["workflow_dispatch"]["inputs"]
    assert inputs["drive_footage"]["default"] is True
    assert inputs["content_mode"]["default"] == "fiction_preview"


def test_scheduled_fiction_requires_public_opt_in():
    import yaml
    config = yaml.safe_load(Path(".github/workflows/niche-daily.yml").read_text())
    assert [row["cron"].split(" #")[0] for row in config[True]["schedule"]] == ["0 1 * * *", "0 4 * * *", "0 17 * * *"]
    job = config["jobs"]["pipeline"]
    assert "github.event_name == 'schedule'" in job["if"]
    assert job["env"]["CONTENT_MODE"] == "${{ inputs.content_mode || (vars.FICTION_PUBLIC_ENABLED == 'true' && 'fiction_public' || 'fiction_preview') }}"
    publish = next(s for s in job["steps"] if s.get("name") == "Publish quality-passed Shorts to YouTube")
    assert "env.CONTENT_MODE == 'fiction_public'" in publish["if"]
    assert "env.CONTENT_MODE == 'fiction_preview'" not in publish["if"]
    assert "steps.publication_checkpoint.outcome == 'success'" in publish["if"]
    adapter = next(s for s in job["steps"] if s.get("id") == "fiction_adapter")
    assert adapter["if"] == "env.CONTENT_MODE == 'fiction_public' && steps.fiction_build.outcome == 'success'"
    gate = next(s for s in job["steps"] if s.get("name") == "Require explicit fiction publication configuration")
    assert "test -s data/fiction_publication_rights.json" in gate["run"]
    assert job["steps"].index(gate) < job["steps"].index(adapter)


def test_rejected_drive_ids_excluded_and_recent_ids_penalized():
    entries = [entry(1,"openers","taxi.mp4"), entry(2,"openers","taxi.mp4"),
               entry(3,"openers","taxi.mp4"), entry(4,"investigation","radio.mp4"),
               entry(5,"suspense","warning.mp4"), entry(6,"reveals","broadcast.mp4")]
    picks = select_candidates(entries, ["taxi","radio","warning","broadcast"],
                              "story", recent_ids=["2"], excluded_ids=["1"])
    assert [e["id"] for e, _ in picks] == ["3","4","5","6"]


def test_context_opener_rejects_generic_unrelated_footage():
    entries = [entry(1,"openers","dark.mp4"), entry(2,"investigation","radio.mp4"),
               entry(3,"suspense","warning.mp4"), entry(4,"reveals","broadcast.mp4")]
    with pytest.raises(RuntimeError, match="beat 1"):
        select_candidates(entries, ["taxi","radio","warning","broadcast"], "story",
                          genre="comedy", require_opener_match=True)
    entries.append(entry(5,"chase","taxi.mp4"))
    picks = select_candidates(entries, ["taxi","radio","warning","broadcast"], "story",
                              require_opener_match=True)
    assert picks[0][0]["id"] == "5"


def test_historical_overlap_requires_two_different_assets():
    entries = [entry(1,"openers","taxi.mp4"), entry(2,"investigation","radio.mp4"),
               entry(3,"suspense","warning.mp4"), entry(4,"reveals","broadcast.mp4"),
               entry(5,"openers","taxi.mp4"), entry(6,"investigation","radio.mp4")]
    picks = select_candidates(entries, ["taxi","radio","warning","broadcast"], "story",
                              prior_sets=[["1","2","3","4"]])
    assert len({e["id"] for e,_ in picks} & {"1","2","3","4"}) <= 2


def test_historical_overlap_does_not_relax_on_insufficient_inventory():
    entries = [entry(1,"openers","taxi.mp4"), entry(2,"investigation","radio.mp4"),
               entry(3,"suspense","warning.mp4"), entry(4,"reveals","broadcast.mp4")]
    with pytest.raises(RuntimeError, match="historical overlap"):
        select_candidates(entries, ["taxi","radio","warning","broadcast"], "story",
                          prior_sets=[["1","2","3","4"]])
