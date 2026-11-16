"""Guarded authorised-media clipping pipeline.

The worker never downloads arbitrary URLs. Operators stage a rights-cleared media
file as sources/<job_id>.<extension>; only then can the worker process it.
"""
import json
from pathlib import Path
from typing import Any

from .captions import (
    burn_in_subtitles, detect_caption_source, prepare_source_transcript,
    write_clip_srt,
)
from .config import settings
from .db import (
    get_activity_markers, get_rights_clearance, save_job_checkpoint,
)
from .media import find_job_media, probe_duration, render_clip_segment


def propose_windows(markers: list[float], duration: float,
                    min_seconds: int | None = None,
                    max_seconds: int | None = None) -> list[dict[str, float]]:
    min_len = min_seconds or settings.min_clip_seconds
    max_len = max_seconds or settings.max_clip_seconds
    if duration <= 0 or min_len <= 0 or max_len < min_len:
        return []
    windows: list[dict[str, float]] = []
    seen: set[tuple[int, int]] = set()
    for marker in sorted(markers):
        if marker < 0 or marker > duration:
            continue
        start = max(0.0, marker - 10.0)
        end = min(float(duration), start + float(max_len))
        if end - start < min_len:
            start = max(0.0, end - float(min_len))
        if end - start < min_len:
            continue
        key = (round(start), round(end))
        if key in seen:
            continue
        seen.add(key)
        windows.append({"start": start, "end": end, "marker": marker})
    return windows[:settings.default_clips_per_source]


def _awaiting(message: str, next_step: str, **extra: Any) -> dict[str, Any]:
    return {"status": "awaiting_source", "message": message,
            "next_step": next_step, **extra}


def process_job(job: dict[str, Any]) -> dict[str, Any]:
    if not job or not job.get("id"):
        raise ValueError("A valid job with an id is required.")
    job_id = int(job["id"])
    clearance = get_rights_clearance(job_id)
    if not clearance or not all(clearance.get(key) == 1 for key in (
        "permission_download", "permission_edit", "permission_reupload", "permission_monetize"
    )):
        raise PermissionError("Rendering blocked: all four recorded media permissions are required.")

    media = find_job_media(settings.source_media_dir, job_id)
    if media is None:
        return _awaiting(
            "No operator-staged authorised media file was found.",
            f"Place one permitted source file at {settings.source_media_dir}/{job_id}.mp4 (or .mkv, .mov, .webm, .m4v).",
            source_url=job.get("source_url"),
        )
    save_job_checkpoint(job_id, "source_validated", {"media_name": media.name})
    markers = get_activity_markers(job_id)
    if not markers:
        return _awaiting(
            "The authorised media file is present, but no clip markers have been supplied.",
            "Import timestamped activity markers before rendering.",
            media_name=media.name,
        )

    caption_source = detect_caption_source(media)
    if caption_source["source"] == "none":
        return _awaiting(
            "No reusable sidecar or selectable embedded text captions were found. Transcription is paused to avoid an unapproved model download or compute use.",
            "Provide an authorised SRT/VTT sidecar, or explicitly enable and provision a free local transcription model.",
            media_name=media.name,
        )

    output_root = Path(settings.output_dir) / f"job_{job_id}"
    output_root.mkdir(parents=True, exist_ok=True)
    transcript = prepare_source_transcript(media, output_root / "source_transcript.json")
    save_job_checkpoint(job_id, "transcription_saved", {"transcript": transcript.name})
    duration = probe_duration(media)
    windows = propose_windows(markers, duration)
    if not windows:
        return _awaiting(
            "No valid clip windows could be made from the supplied markers and source duration.",
            "Check marker timestamps and configured minimum/maximum clip lengths.",
            duration_seconds=duration,
        )
    save_job_checkpoint(job_id, "clip_plan_saved", {"windows": windows})

    rendered = []
    for index, window in enumerate(windows, start=1):
        final_clip = output_root / f"clip_{index:02}.mp4"
        clip_srt = output_root / f"clip_{index:02}.srt"
        intermediate = output_root / f"clip_{index:02}.silent.mp4"
        manifest = output_root / f"clip_{index:02}.json"
        source_stat = media.stat()
        transcript_stat = transcript.stat()
        expected_manifest = {
            "version": 1,
            "source_size": source_stat.st_size,
            "source_mtime_ns": source_stat.st_mtime_ns,
            "transcript_size": transcript_stat.st_size,
            "transcript_mtime_ns": transcript_stat.st_mtime_ns,
            "window": window,
        }
        try:
            cached_manifest = json.loads(manifest.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            cached_manifest = None
        if (cached_manifest == expected_manifest
                and final_clip.is_file() and final_clip.stat().st_size > 0
                and clip_srt.is_file() and clip_srt.stat().st_size > 0):
            rendered.append({"video": str(final_clip), "subtitles": str(clip_srt),
                             "start": window["start"], "end": window["end"], "reused": True})
            continue
        write_clip_srt(transcript, window["start"], window["end"], clip_srt)
        if not clip_srt.is_file() or clip_srt.stat().st_size == 0:
            clip_srt.unlink(missing_ok=True)
            return _awaiting(
                f"No subtitle cues overlap clip window {index}.",
                "Provide captions covering the selected clip markers or adjust the marker timestamps.",
                media_name=media.name,
                clip_window=window,
            )
        render_clip_segment(media, window["start"], window["end"], intermediate)
        burn_in_subtitles(intermediate, clip_srt, final_clip)
        intermediate.unlink(missing_ok=True)
        manifest_tmp = manifest.with_suffix(".json.tmp")
        manifest_tmp.write_text(json.dumps(expected_manifest, sort_keys=True), encoding="utf-8")
        manifest_tmp.replace(manifest)
        save_job_checkpoint(job_id, "render_segment_saved", {
            "completed_clips": index, "last_output": final_clip.name,
        })
        rendered.append({"video": str(final_clip), "subtitles": str(clip_srt),
                         "start": window["start"], "end": window["end"], "reused": False})

    save_job_checkpoint(job_id, "render_complete", {"clips": len(rendered)})
    return {
        "status": "completed",
        "source_media": media.name,
        "duration_seconds": duration,
        "clips": rendered,
        "caption_source": caption_source["source"],
    }
