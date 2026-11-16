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
- **Publishing safety:** Private upload only after review; never automatically publish Public.

These are saved as configuration defaults. The full editing engine and dashboard controls still need implementation; saving a preference does not mean that feature is already active in rendered videos.

## What this first version does

- Browser dashboard to submit a source video URL.
- Persistent SQLite queue: new submissions do not replace or interrupt existing jobs. Jobs move to `awaiting_source` rather than falsely showing as complete until authorized media is attached.
- Job status, retry, and safe duplicate prevention.
- Background worker that processes one queued job at a time.
- Optional transcript-based clip suggestions and comment-activity marker import.
- Publishing is deliberately **manual in this MVP**. You review each rendered clip before uploading.

## Planned clip features

1. **Smart vertical framing:** 9:16 output with subject-aware crop; preserve gameplay and facecam when present.
2. **Adaptive moment selection:** rank exciting moments using speech, scene/action changes, reactions and supplied timestamped activity markers. Aim for 30–45 seconds, but preserve the complete payoff when a moment needs longer, up to the configured 180-second Shorts ceiling. Avoid padding a clip just to reach a target.
3. **Captions:** transcription with animated word highlighting, readable safe margins and configurable language/style.
4. **Polish:** controlled cuts, occasional punch-in zooms, audio leveling and optional subtle sound effects. Avoid adding unlicensed music.
5. **Metadata:** generate a title, description and relevant hashtags for each clip.
6. **Review queue:** preview, approve, reject and edit before upload.
7. **Private YouTube upload:** owner-authorized OAuth, with visibility fixed to Private by default and no Public publishing automation.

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
- `MAX_SOURCE_BYTES`: optional upper bound if your authorized source provider supplies a known file size.
- `APP_USERNAME` / `APP_PASSWORD`: required for an internet-facing deployment.
- `ALLOW_INSECURE_LOCAL=true`: local-only convenience; never enable this on an internet-facing deployment. The app refuses requests when authentication is missing unless this local override is enabled.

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
6. Preview/review controls and YouTube OAuth upload with Private visibility only.

No automatic Public publishing is enabled or planned. This avoids accidentally publishing copyrighted, low-quality, duplicated, or unreviewed clips.
