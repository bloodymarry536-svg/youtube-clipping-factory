# Automatic captions

## Current implementation stage

The caption module now follows a reuse-first order:

1. Reuse an adjacent SRT/VTT sidecar (a requested language-specific sidecar is preferred).
2. Otherwise inspect selectable embedded subtitle streams with ffprobe and extract a text stream with FFmpeg.
3. If no reusable text captions are found, use optional faster-whisper transcription.
4. Save one timestamped source transcript and derive clip-relative SRT files for each clip.

The transcript cache is checked before any detection or transcription. This prevents repeating work for each clip.

## Guard-clause engineering rule

Functions should validate required inputs and prerequisites before doing work. Expensive or external actions must be gated behind checks: media exists, cached output is reusable, tools are installed, permissions are satisfied, and the required free compute is available. Fail safely with a clear reason; never fall back to a paid service.

## Important limitations

- This handles selectable text subtitle tracks and SRT/VTT sidecars. Bitmap subtitle tracks are skipped.
- Text permanently burned into the picture is not reliably detected by this implementation. OCR is not included; the detector reports no selectable captions rather than claiming that the video has no visible text.
- Embedded subtitle detection requires ffprobe. If it is unavailable, the flow stops with a clear error rather than assuming no embedded captions and launching Whisper. A sidecar SRT/VTT is still reusable without ffprobe. FFmpeg is required only to extract an embedded track.
- Language selection prefers an exact language-tag match, then a default stream, then the first available text stream.
- The standalone helper supports sidecar SRT/VTT files, but the production pipeline currently rejects adjacent sidecars because their bytes are not covered by the media intake hash. Add a separate rights-bound sidecar intake record before enabling them. Animated word-by-word highlighting is not implemented.

## Zero-cost and resource safeguards

- No paid API is used.
- faster-whisper is optional and imported only when transcription is requested.
- The model is downloaded only when transcription is explicitly invoked. Downloads consume bandwidth and disk.
- Run transcription only on an approved batch worker with available free capacity. If unavailable, pause safely; never use a paid fallback.
- The user's Windows 7 laptop is not the target for transcription.

## Validation still required

- CI unit tests for sidecar parsing, reuse and guard clauses.
- Test embedded subtitle extraction with an authorised fixture and FFmpeg.
- Test transcription and burn-in/playback with a small authorised media fixture.
- Integrate source transcript preparation and per-clip SRT generation into the worker with retry-safe checkpoints.


## Current-main integration status

The helper is integrated into the rights-gated main pipeline on the separate Issue #19 feature branch. Adjacent sidecar files are deliberately blocked in the production path until their own rights evidence and content hash are captured at intake; embedded tracks remain covered by the source-media hash. The integration must prepare/reuse one source transcript, derive clip-relative SRTs, burn captions into rendered clips, refresh clip hashes and the render manifest, and still return the job as `review`. Any caption/render failure must fail safely; it must never turn a job into completed or bypass the existing six-field rights and source-hash checks.

Whisper remains optional and is not automatically installed or downloaded. A source with no sidecar or selectable embedded captions requires an already-installed `faster-whisper` package and available free compute; otherwise the job stops with a clear error. No paid fallback is used.
