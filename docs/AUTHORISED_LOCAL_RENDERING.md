# Authorised local media rendering

## Current stage

The worker can now process an operator-staged, rights-cleared media file without downloading a video from a URL.

1. The job must have recorded permission for downloading/receiving, editing, re-uploading and monetisation.
2. Place exactly one supported media file in the configured `SOURCE_MEDIA_DIR`, named `<job_id>.<extension>`. Supported extensions: MP4, MKV, MOV, WebM and M4V.
3. Import activity markers for the job. The pipeline uses these to propose clip windows.
4. The pipeline checks for reusable SRT/VTT sidecars or selectable embedded text subtitle tracks.
5. If no reusable captions are found, the job waits. Whisper is not silently started, and no model is downloaded.
6. For each clip window, FFmpeg renders a segment, the transcript is converted to clip-relative SRT, and captions are burned into the final MP4.
7. Completed clip files are reused on retry. Job checkpoints record safe stage boundaries.

## Local operator workflow

- Confirm that the source is authorised for all four recorded permission scopes.
- Stage one source file as `sources/<job_id>.mp4` (or another supported extension).
- Put an adjacent sidecar at `sources/<job_id>.srt` or `sources/<job_id>.vtt`, or ensure the file contains a selectable text subtitle track.
- Import timestamps in seconds through the existing dashboard marker form.
- Run the worker in an environment with FFmpeg and ffprobe installed.
- Review the generated MP4s before any upload. No upload or publishing is performed by this pipeline.

## Safety and limitations

- The pipeline never downloads arbitrary YouTube URLs.
- Missing permission records or any unchecked permission block processing.
- More than one candidate media file for a job is an error, not an arbitrary choice.
- Missing FFmpeg/ffprobe is a clear failure; no paid or unverified fallback is attempted.
- If no reusable captions exist, the job waits for authorised captions or a separately approved transcription setup. This avoids unexpected model downloads, data use and compute.
- This is a local/operator-staged adapter, not cloud storage or a deployed batch worker.
- The clip windows are marker-based, not AI-selected highlights.
- Burn-in uses FFmpeg/libass capability; validate against real authorised media before production use.
- No real media, deployment, upload, or publishing has been performed by this code change.

## Validation still required

- GitHub Actions unit tests.
- A small authorised fixture with FFmpeg/ffprobe installed to validate real extraction, render and playback.
- Confirm the target batch worker has a genuinely free capacity signal before dispatching real jobs.
