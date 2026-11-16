# Automatic captions

## Current implementation stage

The caption module provides:
- Optional local transcription through faster-whisper (CPU/int8).
- A reusable timestamped JSON transcript for each authorised source.
- Clip-relative SRT generation that trims cues to the clip's start/end.
- Optional FFmpeg subtitle burn-in.

This is a reusable caption engine foundation. It is **not yet wired into the end-to-end clipping worker**, because the current worker does not yet ingest an authorised media file or render clips. Do not mark every clip as captioned until the full pipeline integration and an actual media fixture test pass.

## Zero-cost and resource safeguards

- No paid API is used.
- faster-whisper is an optional dependency and is not installed automatically.
- The model is downloaded only when `transcribe_media()` is explicitly called. The default model is `tiny`; model downloads consume bandwidth and disk, and CPU transcription takes time.
- Run transcription on an approved batch worker with available free capacity; do not assume Kaggle or any free service is always-on.
- If a worker has no capacity or the optional dependency/model is unavailable, pause the job safely. Never fall back to a paid API.
- The user's Windows 7 laptop is not the target for transcription.

## Per-source / per-clip workflow

1. Confirm the source has passed the existing rights-clearance gate.
2. Transcribe the authorised source once to `transcript.json`.
3. For every rendered clip, call `write_clip_srt(transcript.json, clip_start, clip_end, clip.srt)`.
4. For burned-in captions, call `burn_in_subtitles(clip.mp4, clip.srt, captioned.mp4)`.
5. Retain the SRT sidecar as well as the rendered clip for correction/accessibility.

The source transcript is reused so clips do not each trigger a redundant full-source transcription.

## Validation still required

- Run the caption unit tests in CI.
- Test transcription with a small authorised media fixture on a suitable worker.
- Test FFmpeg burn-in and verify output playback.
- Integrate caption generation as a required stage for every clip in the worker, with retry-safe checkpoints and explicit waiting states when free compute is unavailable.
- Add dashboard caption status and style/language controls later; current defaults remain animated word-by-word captions, but animated word highlighting is not implemented by this first module.
