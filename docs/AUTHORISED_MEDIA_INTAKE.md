# Authorised media intake

## Purpose

The media-intake worker is a CPU-only, private Kaggle notebook. It validates an operator-supplied permission manifest and inspects supported video-file metadata. It does not download from YouTube, transcribe, edit, render, or upload media.

## Prepare a private Kaggle Dataset

Create a **private** Kaggle Dataset containing:
- One `rights_manifest.json` file.
- One or more source media files in MP4, MOV, MKV, WEBM, or M4V format.

Example manifest:

```json
{
  "creator_name": "Creator or channel name",
  "evidence_reference": "Your written permission record reference",
  "permission_download": true,
  "permission_edit": true,
  "permission_reupload": true,
  "permission_monetize": true
}
```

Only set a permission to true if the creator has explicitly granted that scope. Retain the original permission evidence separately. The manifest is an operator declaration, not independent verification.

## Run

Use GitHub Actions → **Kaggle authorised media intake** → Run workflow. Enter the private Kaggle Dataset slug as `owner/dataset-name`.

The workflow attaches that dataset to the existing private CPU notebook, submits it, retrieves `media_intake_result.json`, and stores the report as a GitHub Actions artifact for seven days.

## Safety

- Notebook is private, CPU-only, and internet-disabled.
- No arbitrary YouTube watch URL is downloaded.
- No video file is copied into GitHub.
- No rendering or publishing happens.
- A green workflow means the intake report was generated. Inspect the report status: only `media_validated` means the permission manifest and media metadata checks passed.
- Creator permission does not automatically clear game publisher rights, licensed music, mods, overlays, or third-party footage.
- Do not place passwords, API tokens, or private signed URLs in the manifest.
- Kaggle dataset upload and notebook execution use Kaggle account resources and may be subject to quotas.

## Local or mounted-folder intake and render dry run

The app also supports a local directory or a cloud drive mounted as a normal filesystem path. It reads only source IDs explicitly listed in `MEDIA_INTAKE_DIR/allowlist.json`; it never discovers media by crawling unrelated folders.

Create this layout (keep the media folder out of Git):

```text
intake/
  allowlist.json
  my-cleared-session/
    manifest.json
    gameplay.mp4
```

`allowlist.json`:

```json
{
  "schema_version": 1,
  "sources": ["my-cleared-session"]
}
```

`manifest.json`:

```json
{
  "schema_version": 1,
  "source_id": "my-cleared-session",
  "media_file": "gameplay.mp4",
  "creator_name": "Channel owner",
  "evidence_reference": "creator-rights-record-001",
  "game_publisher_evidence": "separate-publisher-rights-record-001",
  "third_party_assets_evidence": "No third-party audio or assets present",
  "permissions": {
    "download": true,
    "edit": true,
    "reupload": true,
    "monetize": true,
    "game_publisher_commercial": true,
    "third_party_assets_cleared": true
  },
  "clips": [{
    "start_seconds": 10,
    "end_seconds": 40,
    "title": "Short title",
    "description": "Original description",
    "tags": ["gta", "gameplay"]
  }]
}
```

Only attest rights you have actually verified. The app requires creator reuse permissions, a separate commercial game-publisher rights record, and third-party asset clearance; these are operator assertions, not legal verification. Clip ranges and metadata are operator-selected; this prototype does not automatically discover highlights or generate captions.

Run:

```sh
python -m app.intake_cli --dry-run
```

This validates the allowlist and manifests, checks media with `ffprobe`, records the SHA-256 and rights attestations in SQLite, and renders review-only 9:16 MP4 clips with FFmpeg into `OUTPUT_DIR/job-<id>/`. It does not publish or contact YouTube. Re-running the same media is deduplicated. If media bytes change after intake, rendering stops and requires revalidation.

Set `MEDIA_INTAKE_DIR` to the path of a mounted cloud folder if needed. No cloud storage integration, mount credentials, scheduler, or remote processing service is created by this feature; free-tier availability and usage limits must be verified separately.

## Direct YouTube Data API publisher

The optional publisher uses Google's official YouTube Data API v3 and OAuth refresh-token flow; it does not depend on Metricool. It accepts only a render manifest with explicit rights attestations and per-clip quality approval. Public uploads require both per-clip `public_publish_approved: true` and `YOUTUBE_PUBLIC_AUTOPUBLISH_ENABLED=true`. Uploading is disabled by default.

Use a fresh GTA NEXT OAuth client. The helper requests `youtube.upload`, `youtube.readonly` for channel and upload readback, and `yt-analytics.readonly` for per-video retention and subscriber attribution. An existing upload-only token cannot gain scopes during refresh. Run consent as the intended channel owner and enable the YouTube Analytics API in the same Google Cloud project for retention metrics. Set `YOUTUBE_OAUTH_CLIENT_ID` and `YOUTUBE_OAUTH_CLIENT_SECRET` in the environment, then run `python -m app.youtube_auth`. The refresh token is printed once and is not written to disk; place it directly into a secret manager or an untracked local `.env` as `YOUTUBE_REFRESH_TOKEN`.

After review, mark the selected clip's `quality_approved` field true in its render manifest. To preview the request without credentials or network access:

```sh
python -m app.youtube_publisher --manifest output/job-1/render_manifest.json --clip 1 --dry-run
```

The exact YouTube environment values are:

| Variable | Secret? | Purpose |
|---|---|---|
| `YOUTUBE_OAUTH_CLIENT_ID` | Treat as sensitive | Desktop OAuth client ID |
| `YOUTUBE_OAUTH_CLIENT_SECRET` | Yes | Desktop OAuth client secret |
| `YOUTUBE_REFRESH_TOKEN` | Yes | Owner-authorized offline token |
| `YOUTUBE_EXPECTED_CHANNEL_ID` | No, but keep in deployment config | Prevents uploads to the wrong channel |
| `YOUTUBE_UPLOAD_ENABLED` | No; defaults to `false` | Enables live API uploads |
| `YOUTUBE_DEFAULT_VISIBILITY` | No; defaults to `private` | `private` or `public` |
| `YOUTUBE_PUBLIC_AUTOPUBLISH_ENABLED` | No; defaults to `false` | Additional global Public-upload gate |
| `YOUTUBE_DAILY_UPLOAD_LIMIT` | No; defaults to `5` | Local app-side cap, 1–5 |

Store the four identity/credential values in the runtime's secret manager or an untracked `.env`, never in source control. The direct API's quota, OAuth verification status, and channel authorization must be checked in Google Cloud before any live upload. The app locally caps uploads at five/day and verifies channel, requested visibility, and processing read-back; the local quota ledger only protects a persistent local database and is not a distributed cloud quota lock. Interrupted uploads remain reserved for manual reconciliation. Never enable Public automation until a controlled test, duplicate/recovery checks, and account-level safeguards pass.

## Scheduling and cloud-storage status

There is no scheduled workflow, R2 integration, shared queue, or distributed upload ledger yet. The local/mounted-folder adapter is the complete zero-new-service intake path, not a cloud orchestration system. A scheduled GitHub Actions + R2 design would be allowance-limited rather than guaranteed free: private-repository Actions usage can exceed included minutes, and storage tiers can charge for overages. Do not configure unattended schedules or cloud credentials until those budget/overage risks are explicitly accepted and limits are verified for the target accounts.

After consent, replace the [GitHub Actions refresh token secret](https://github.com/bloodymarry536-svg/youtube-clipping-factory/settings/secrets/actions) directly. Keep the token out of chat, commits and job logs. The next reconciliation should check channel, visibility and upload processing for previously uncertain videos. Historical videos without saved features cannot be scored by hook, music or pacing unless those features are recovered from the original matching manifests. Future attempts journal these features before uploading and only use them for learning after confirmed readback.
