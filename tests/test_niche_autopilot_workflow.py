from pathlib import Path


def test_niche_daily_defaults_to_isolated_fiction_and_retains_news_rollback():
    workflow = Path(".github/workflows/niche-daily.yml").read_text(encoding="utf-8")
    assert "default: fiction_preview" in workflow
    assert "FREE_TIER_APIS_ENABLED: ${{ inputs.content_mode == 'news' && 'true' || 'false' }}" in workflow
    assert "FREE_AUTORUN_ENABLED: ${{ inputs.content_mode == 'news' && 'true' || 'false' }}" in workflow
    assert "vars.FICTION_PUBLIC_ENABLED == 'true'" in workflow
    assert "YOUTUBE_UPLOAD_ENABLED:" in workflow
    assert "YOUTUBE_DEFAULT_VISIBILITY:" in workflow
    assert "'public' || 'private'" in workflow
    assert "YOUTUBE_PUBLIC_AUTOPUBLISH_ENABLED:" in workflow
    assert "id: publication_recovery\n        if: (env.CONTENT_MODE == 'news' || env.CONTENT_MODE == 'fiction_public')" in workflow
    assert "if: (env.CONTENT_MODE == 'news' || env.CONTENT_MODE == 'fiction_public') && steps.reserve.outputs.candidate == 'true' && steps.publication_checkpoint.outcome == 'success'" in workflow
    assert "--count 1 --fiction-preview" in workflow
    assert 'MAX_NICHE_UPLOADS_PER_RUN: "1"' in workflow
    assert "schedule:" in workflow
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


def test_drive_mode_is_a_separate_read_only_job():
    workflow = Path(".github/workflows/niche-daily.yml").read_text(encoding="utf-8")
    assert "          - drive_test\n" in workflow
    probe, pipeline = workflow.split("\n  pipeline:\n",1)
    probe = probe.split("\n  drive_test:\n",1)[1]
    assert "inputs.content_mode == 'drive_test'" in probe
    assert "contents: read" in probe
    assert "persist-credentials: false" in probe
    assert "app.niche.spooky_drive_probe" in probe
    assert "if: always()" in probe
    assert "access-diagnostics.json" in probe
    for name in ("DRIVE_CLIENT_ID","DRIVE_CLIENT_SECRET","DRIVE_REFRESH_TOKEN"):
        assert f"secrets.{name}" in probe
    for forbidden in ("YOUTUBE_", "app.niche.run", "git push", "actions/cache", "fluidsynth", "edge-tts"):
        assert forbidden not in probe
    assert "github.event_name == 'schedule' || inputs.content_mode == 'fiction_preview' || inputs.content_mode == 'fiction_public' || inputs.content_mode == 'news'" in pipeline
