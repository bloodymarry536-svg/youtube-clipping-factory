from pathlib import Path


def test_niche_daily_defaults_to_public_autopilot_and_free_tier():
    workflow = Path(".github/workflows/niche-daily.yml").read_text(encoding="utf-8")
    assert 'FREE_TIER_APIS_ENABLED: "true"' in workflow
    assert 'FREE_AUTORUN_ENABLED: "true"' in workflow
    assert "YOUTUBE_UPLOAD_ENABLED: ${{ vars.YOUTUBE_UPLOAD_ENABLED || 'true' }}" in workflow
    assert 'YOUTUBE_DEFAULT_VISIBILITY: public' in workflow
    assert 'YOUTUBE_PUBLIC_AUTOPUBLISH_ENABLED: "true"' in workflow
    assert 'MAX_NICHE_UPLOADS_PER_RUN: "1"' in workflow
    assert "schedule:" not in workflow
    assert "workflow_dispatch:" in workflow
    assert "contents: write" in workflow
    assert "Commit persistent consumer-learning state to main" in workflow
    assert "git push origin HEAD:main" in workflow
    assert "YOUTUBE_CLIENT_ID" in workflow and "YOUTUBE_CLIENT_SECRET" in workflow
    assert 'name: Production telemetry card' in workflow
    assert 'GITHUB_STEP_SUMMARY' in workflow
    assert 'Systran/faster-whisper-tiny.en' in workflow
    assert 'WHISPER_MODEL_PATH' in workflow
    assert 'Publish quality-passed Shorts to YouTube' in workflow
    assert 'public_publish_approved=True' in workflow
    assert 'min(1, int(os.environ.get("MAX_NICHE_UPLOADS_PER_RUN", "1")))' in workflow


def test_public_publishing_requires_youtube_oauth_secrets_and_quality_gate():
    workflow = Path(".github/workflows/niche-daily.yml").read_text(encoding="utf-8")
    for name in ("YOUTUBE_OAUTH_CLIENT_ID", "YOUTUBE_OAUTH_CLIENT_SECRET",
                 "YOUTUBE_REFRESH_TOKEN", "YOUTUBE_EXPECTED_CHANNEL_ID"):
        assert f"secrets.{name}" in workflow
        assert name in workflow
    assert "quality_approved=True" in workflow
    assert "test \"$YOUTUBE_DEFAULT_VISIBILITY\" = \"public\"" in workflow



def test_persistent_consumer_state_is_allowlisted_and_force_staged():
    ignore = Path(".gitignore").read_text(encoding="utf-8")
    workflow = Path(".github/workflows/niche-daily.yml").read_text(encoding="utf-8")
    assert "!data/" in ignore
    assert "!data/learned_weights.json" in ignore
    assert "!data/music_history.json" in ignore
    assert 'git add -f -- "$state_file"' in workflow
    assert "if [[ -f \"$state_file\" ]]" in workflow


def test_upload_workflows_commit_durable_reservations_before_upload():
    daily = Path(".github/workflows/niche-daily.yml").read_text(encoding="utf-8")
    manual = Path(".github/workflows/niche-publish.yml").read_text(encoding="utf-8")
    for workflow, publish_step in (
        (daily, "Publish quality-passed Shorts to YouTube"),
        (manual, "Publish reviewed cinematic Shorts via app.youtube_publisher"),
    ):
        assert "Recover durable publication history and reconcile uploads" in workflow
        assert "Reserve upload identities in durable publication history" in workflow
        assert "Commit pre-upload publication checkpoint" in workflow
        assert workflow.index("Commit pre-upload publication checkpoint") < workflow.index(publish_step)
        assert "data/publication_history.json" in workflow
        assert "reservation_prepared=True" in workflow
    assert "group: niche-daily-autopublish" in daily
    assert "group: niche-daily-autopublish" in manual
