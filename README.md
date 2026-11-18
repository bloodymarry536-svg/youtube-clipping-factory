# YouTube Clipping Factory

A lightweight, self-hostable dashboard and job queue for creating vertical clips from videos you own or are authorized to reuse.

## Default Shorts editing profile

The project defaults are set to the user's chosen preferences:

- **Editing style:** Automatic — choose the treatment that best fits each moment (meme/viral, cinematic, or streamer/commentary).
- **Target duration:** Usually 30–45 seconds, but this is a preference, not a hard target.
- **Flexible duration:** The editor may go longer when the story, joke, action or reaction needs more time. Current configured maximum is 180 seconds for a Short; clips needing more than that should be treated as a separate long-form format.
- **Captions:** Animated, word-by-word style.
- **Branding:** Subtle logo/watermark, with no forced long intro or outro.
- **Output target:** Vertical 9:16 YouTube Shorts.
- **Publishing safety:** Direct YouTube upload is disabled by default. Public is the owner's preference, but Public automation remains gated on separate rights, quality, duplicate, quota, recovery, and channel checks.

These are saved as configuration defaults. The full editing engine and dashboard controls still need implementation; saving a preference does not mean that feature is already active in rendered videos.

## What this first version does

- Browser dashboard to submit a source video URL.
- Persistent SQLite queue: new submissions do not replace or interrupt existing jobs. Jobs move to `awaiting_source` rather than falsely showing as complete until authorized media is attached.
- Job status, retry, and safe duplicate prevention.
- Background worker that processes one queued job at a time.
- Optional transcript-based clip suggestions and comment-activity marker import.
- Allowlisted local or mounted-folder intake for gameplay with required creator, game-publisher, and third-party rights attestations.
- FFmpeg rendering of operator-selected clip windows into review-only vertical MP4s.
- An opt-in YouTube Data API v3 publisher that checks the configured channel and reads back visibility/processing; it does not depend on Metricool.
- A local end-to-end render/publishing dry run. No upload occurs in dry-run mode.

## Planned clip features

1. **Smart vertical framing:** 9:16 output with subject-aware crop; preserve gameplay and facecam when present.
2. **Adaptive moment selection:** rank exciting moments using speech, scene/action changes, reactions and supplied timestamped activity markers. Aim for 30–45 seconds, but preserve the complete payoff when a moment needs longer, up to the configured 180-second Shorts ceiling. Avoid padding a clip just to reach a target.
3. **Captions:** transcription with animated word highlighting, readable safe margins and configurable language/style.
4. **Polish:** controlled cuts, occasional punch-in zooms, audio leveling and optional subtle sound effects. Avoid adding unlicensed music.
5. **Metadata:** generate a title, description and relevant hashtags for each clip.
6. **Review queue:** preview, approve, reject and edit before upload.
7. **YouTube API upload:** owner-authorized OAuth; upload disabled by default. Public remains blocked unless the global configuration and per-clip approvals are both present.

## Rights-gated folder intake and dry run

See [Authorised media intake](docs/AUTHORISED_MEDIA_INTAKE.md) for the exact `allowlist.json` and source `manifest.json` format. Put a source folder under `MEDIA_INTAKE_DIR` (default `intake/`), list its ID in `allowlist.json`, and run:

```bash
python -m app.intake_cli --dry-run
```

The command validates the rights manifest and media, records a content hash, and renders review-only 9:16 clips under `OUTPUT_DIR`. It does not publish. Media under `intake/`, generated files under `output/`, the database, and `.env` are ignored by Git.

The renderer uses manually supplied clip times and does not yet generate captions or detect highlights. The publisher requires a human to set `quality_approved: true` in the generated render manifest. Public also requires `public_publish_approved: true` for that clip and the environment gate; both are false by default.

## Important boundaries

A publicly viewable YouTube URL is not permission to download, edit, or repost its contents. Submit only content you own or have permission to reuse. This project does not bypass DRM, access controls, or platform restrictions.

Creator permission must explicitly cover downloading/receiving the source, editing it into multiple Shorts, re-uploading to your channel, and monetization if you intend to monetize. Permission from a gameplay creator does not automatically clear game publisher rights, licensed radio/music, mods, overlays, or third-party footage. Copyright screening can identify risks but cannot guarantee that a video is claim-free.

The comment-activity detector needs a timestamped activity export or markers supplied by you. Ordinary video comments do not reliably reveal when viewers reacted during playback. Live-chat replay can be used only when you have a legitimate export/API data source. No chat spike is fabricated.

A $0 hosting plan cannot promise uninterrupted 24/7 video processing. Free services may sleep, limit CPU, disk, bandwidth, or job duration. Use the included worker locally or on a host that supports persistent background processes and storage. GitHub stores code; it is not the video-processing server.

## Run locally

Python 3.11+ and FFmpeg are required.

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env  # Windows; on macOS/Linux: cp .env.example .env
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Open http://127.0.0.1:8000. Start the worker in a second terminal:

```bash
python -m app.worker
```

The dashboard can accept jobs while the worker is processing another video.

## Configuration

Copy `.env.example` to `.env`. Keep secrets out of Git. `DATABASE_PATH` and `OUTPUT_DIR` should point to persistent storage on your host.

- `MIN_CLIP_SECONDS`: preferred lower end (default 30).
- `PREFERRED_MAX_CLIP_SECONDS`: usual target upper end (default 45); not a hard cutoff.
- `MAX_CLIP_SECONDS`: absolute Shorts ceiling in this project configuration (default 180).
- `DEFAULT_EDITING_STYLE`: automatic style selection by default.
- `DEFAULT_CAPTION_STYLE`: animated captions by default.
- `DEFAULT_BRANDING`: subtle branding by default.
- `WORKER_POLL_SECONDS`: queue polling interval.
- `MEDIA_INTAKE_DIR`: local or mounted folder containing the explicit allowlist and approved source bundles.
- `MAX_SOURCE_BYTES`: maximum allowed source file size (default 8 GiB).
- `RENDER_WIDTH` / `RENDER_HEIGHT`: even 9:16 output size; default 1080x1920.
- `APP_USERNAME` / `APP_PASSWORD`: required for an internet-facing deployment.
- `ALLOW_INSECURE_LOCAL=true`: local-only convenience; never enable this on an internet-facing deployment. The app refuses requests when authentication is missing unless this local override is enabled.
- `YOUTUBE_OAUTH_CLIENT_ID`, `YOUTUBE_OAUTH_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN`, `YOUTUBE_EXPECTED_CHANNEL_ID`: credentials/identity for optional direct API publishing. Keep the values in a secret manager or untracked `.env`.
- `YOUTUBE_UPLOAD_ENABLED`: explicit enable flag; default false.
- `YOUTUBE_DEFAULT_VISIBILITY`: defaults to private. Public additionally requires `YOUTUBE_PUBLIC_AUTOPUBLISH_ENABLED=true` and per-clip approval.
- `YOUTUBE_DAILY_UPLOAD_LIMIT`: app-side cap from 1 to 5; persistent shared storage is required for a distributed limit.

## Comment activity markers

Create a JSON file containing timestamps in seconds, for example:

```json
{"timestamps": [312.4, 788.0, 1205.5]}
```

In this initial version the pipeline accepts marker timestamps from its internal API. For each marker, it starts approximately 10 seconds earlier, then chooses a bounded clip window. The detector does not automatically scrape YouTube comments.

## Deployment

See [Deployment notes](docs/DEPLOYMENT.md) before choosing a host. Do not deploy publicly until you configure dashboard credentials and persistent storage.

## Implementation roadmap

1. Dashboard + durable queue + worker foundation.
2. Rights-clearance record and authorized source-media ingestion.
3. Transcription, moment scoring and duplicate-moment prevention.
4. Adaptive 9:16 clip rendering: usually 30–45 seconds, longer when needed, animated captions.
5. Audio polish, subtle branding and generated metadata.
6. Preview/review controls and gated YouTube OAuth upload.

This project does not guarantee that GitHub Actions, a cloud host, or a free storage tier will remain free or available. The private repository's Actions usage can be billed after included minutes, and cloud storage may charge after free allowances. No cloud scheduler/storage has been deployed; do not enable unattended jobs until account limits and spend controls are verified.
