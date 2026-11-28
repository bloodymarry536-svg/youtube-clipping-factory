# Kaggle rendering worker

The worker now shares `app.rendering.render_clips` with the local application. It
accepts one bounded JSON manifest containing only staged, rights-cleared media,
renders review-only files, and writes `worker_result.json`; it never publishes.

```bash
python -m kaggle_worker.render --manifest /path/to/staged/manifest.json --output /kaggle/working/rendered
```

Manifest contract (`source_file`, `facecam_path`, and `music_path` are relative to
the manifest directory; no symlinks or paths outside the staged bundle are allowed):

```json
{
  "schema_version": 1,
  "job_id": "job-123",
  "source_file": "gameplay.mp4",
  "source_sha256": "sha256-of-source",
  "rights": {"permissions": {
    "download": true, "edit": true, "reupload": true, "monetize": true,
    "game_publisher_commercial": true, "third_party_assets_cleared": true
  }},
  "clips": [{"start_seconds": 0, "end_seconds": 30, "title": "Clip",
    "layout": "streamer_split", "facecam_corner": "top_right"}]
}
```

Layouts are `streamer_split` (OpenCV face detection or a corner preset; optional
separate facecam file), `cinematic_news` (slow zoom and optional `headline`), and
`center_crop` (legacy behavior). Clip options can include `voiceover_text`,
`tts_provider` (`kokoro` by default, or opt-in `edge-tts`), `tts_voice`, a local
`music_path`, and precomputed word timestamps in `words`. When a local Whisper model
is configured, generated voiceover is transcribed for word-level captions. The
worker does not automatically download models or media. `edge-tts` uses a network
speech service; use Kokoro for a local open-source TTS path.

Install optional ML packages from `requirements-rendering.txt`. For offline Whisper,
set `WHISPER_MODEL_PATH` to an already provisioned local faster-whisper model folder.
FFmpeg/ffprobe are required. OpenCV detection runs locally on the first frame and
falls back to the selected corner preset when no face is found.
