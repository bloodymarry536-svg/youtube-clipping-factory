# YouTube Clipping Factory

A lightweight, self-hostable dashboard and job queue for creating vertical clips from videos you own or are authorized to reuse.

## What this first version does

- Browser dashboard to submit a source video URL.
- Persistent SQLite queue: new submissions do not replace or interrupt existing jobs. Jobs move to `awaiting_source` rather than falsely showing as complete until authorized media is attached.
- Job status, retry, and safe duplicate prevention.
- Background worker that processes one queued job at a time.
- Optional transcript-based clip suggestions and comment-activity marker import.
- FFmpeg-based vertical clip rendering with burned-in captions when a transcript is available.
- Publishing is deliberately **manual in this MVP**. You review each rendered clip before uploading.

## Important boundaries

A publicly viewable YouTube URL is not permission to download, edit, or repost its contents. Submit only content you own or have permission to reuse. This project does not bypass DRM, access controls, or platform restrictions.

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

- `MAX_CLIP_SECONDS`: maximum suggested clip duration (default 60).
- `MIN_CLIP_SECONDS`: minimum suggested clip duration (default 20).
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

## Current limitations / roadmap

1. Dashboard + durable queue + worker (current MVP).
2. Robust authorized media ingestion adapter and configurable storage.
3. Faster-Whisper transcription and evidence-based clip ranking.
4. Better gaming layout detection (gameplay + facecam) and caption styling.
5. YouTube OAuth upload and scheduling, after the owner explicitly configures credentials and reviews clips.

No automatic publishing is enabled by default. This avoids accidentally uploading copyrighted, low-quality, duplicated, or unreviewed clips.
