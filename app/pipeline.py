"""Safe, pluggable processing boundary.

This MVP deliberately does not download arbitrary YouTube URLs. The source adapter
must be configured for assets the operator owns or is licensed to process.
"""
import hashlib
import json
import os
from pathlib import Path
from typing import Any

from .captions import burn_in_subtitles, find_sidecar_subtitle, prepare_source_transcript, write_clip_srt
from .creative_renderer import render_script
from .config import settings
from .db import get_activity_markers, get_authorized_media
from .media_intake import MediaIntakeError
from .rendering import render_clips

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


def _render_original_motion_graphics(job: dict[str, Any]) -> dict[str, Any]:
    """Render an operator-authored scene script without using gameplay or auto-publishing."""
    script_name = job.get("creative_script")
    if (
        not isinstance(script_name, str)
        or not script_name
        or Path(script_name).name != script_name
        or not script_name.lower().endswith(".json")
    ):
        raise MediaIntakeError("Creative scene script must be a JSON filename inside the configured scenes directory.")

    scenes_root = Path(settings.creative_scenes_dir).expanduser().resolve()
    unresolved_script = scenes_root / script_name
    if unresolved_script.is_symlink():
        raise MediaIntakeError("Creative scene scripts cannot be symbolic links.")
    script_path = unresolved_script.resolve(strict=True)
    if scenes_root not in script_path.parents:
        raise MediaIntakeError("Creative scene script is outside the configured scenes directory.")
    digest = hashlib.sha256()
    with script_path.open("rb") as scene_file:
        for chunk in iter(lambda: scene_file.read(1024 * 1024), b""):
            digest.update(chunk)
    expected_digest = job.get("creative_script_sha256")
    if not expected_digest or digest.hexdigest() != expected_digest:
        raise MediaIntakeError("Creative scene script changed after it was queued; submit it again.")

    scene_data = json.loads(script_path.read_text(encoding="utf-8"))
    if not isinstance(scene_data, dict):
        raise MediaIntakeError("Creative scene script must contain a JSON object.")
    if scene_data.get("audio_path") or scene_data.get("audio_authorized"):
        raise MediaIntakeError(
            "Queued motion-graphics jobs are silent-only until audio has its own rights-bound intake."
        )

    render_dir = Path(settings.output_dir) / f"job-{job['id']}"
    render_dir.mkdir(parents=True, exist_ok=True)
    output_path = render_dir / "original-motion.mp4"
    render_script(script_path, output_path)

    digest = hashlib.sha256()
    with output_path.open("rb") as rendered_file:
        for chunk in iter(lambda: rendered_file.read(1024 * 1024), b""):
            digest.update(chunk)
    clip = {
        "path": str(output_path),
        "sha256": digest.hexdigest(),
        "title": script_path.stem.replace("_", " ").replace("-", " "),
        "description": "Original motion graphics. No gameplay footage embedded.",
        "tags": [],
        "quality_approved": False,
        "captions_status": "not_applicable",
    }
    manifest = {
        "status": "ready_for_review",
        "source_type": "original_motion_graphics",
        "scene_script": script_name,
        "clips": [clip],
    }
    manifest_path = render_dir / "render_manifest.json"
    temporary_manifest = render_dir / "render_manifest.partial.json"
    temporary_manifest.write_text(json.dumps(manifest, indent=2) + chr(10), encoding="utf-8")
    os.replace(temporary_manifest, manifest_path)
    return {
        "status": "review",
        "message": "Original motion graphics rendered for review; nothing was uploaded.",
        "clips": [clip],
        "next_step": "Review the MP4 and rights of any separately supplied audio before any publishing decision.",
    }

def process_job(job: dict[str, Any]) -> dict[str, Any]:
    authorized_media = get_authorized_media(int(job["id"]))
    if job.get("creative_script"):
        if authorized_media:
            raise MediaIntakeError("A job cannot mix a creative scene script with rights-gated gameplay media.")
        return _render_original_motion_graphics(job)
    if authorized_media:
        intake_root = Path(settings.media_intake_dir).expanduser().resolve()
        unresolved_path = intake_root / authorized_media["relative_path"]
        if unresolved_path.is_symlink():
            raise MediaIntakeError("Authorized source media cannot be a symbolic link.")
        media_path = unresolved_path.resolve(strict=True)
        if intake_root not in media_path.parents:
            raise MediaIntakeError("Authorized source path is no longer inside the intake directory.")
        digest = hashlib.sha256()
        with media_path.open("rb") as media:
            for chunk in iter(lambda: media.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != authorized_media["sha256"]:
            raise MediaIntakeError("Authorized source file changed after rights-gated intake.")
        # Adjacent subtitle files are separate assets and are not included in
        # the current intake SHA-256 record. Refuse them until intake can bind
        # their own rights evidence and hash; embedded tracks remain in the
        # already hash-verified media file.
        if find_sidecar_subtitle(media_path, preferred_language="en") is not None:
            raise MediaIntakeError(
                "Adjacent sidecar subtitles need separate rights-bound intake; "
                "use embedded captions or an authorised transcript."
            )
        render_dir = Path(settings.output_dir) / f"job-{job['id']}"
        clips = render_clips(
            media_path,
            authorized_media["manifest"]["clips"],
            render_dir,
            source_sha256=authorized_media["sha256"],
            rights_record={
                "creator_name": authorized_media["manifest"]["creator_name"],
                "evidence_reference": authorized_media["manifest"]["evidence_reference"],
                "game_publisher_evidence": authorized_media["manifest"]["game_publisher_evidence"],
                "third_party_assets_evidence": authorized_media["manifest"]["third_party_assets_evidence"],
                "permissions": authorized_media["manifest"]["permissions"],
            },
        )

        # Bind the reusable transcript cache to the exact, verified source
        # bytes. A changed authorised asset for the same job must never reuse
        # captions extracted/transcribed from the previous source.
        transcript_path = prepare_source_transcript(
            media_path,
            render_dir / f"source_transcript-{authorized_media['sha256']}.json",
            preferred_language="en",
        )
        burned_count = 0
        for index, clip in enumerate(clips, start=1):
            subtitle_path = write_clip_srt(
                transcript_path,
                float(clip["start_seconds"]),
                float(clip["start_seconds"]) + float(clip["duration_seconds"]),
                render_dir / f"clip-{index:02d}.srt",
            )
            if not subtitle_path.read_text(encoding="utf-8").strip():
                clip["captions_status"] = "no_matching_cues"
                continue
            clip_path = Path(clip["path"])
            temporary_output = clip_path.with_name(
                f"{clip_path.stem}.captioned.partial.mp4"
            )
            try:
                burn_in_subtitles(clip_path, subtitle_path, temporary_output)
                os.replace(temporary_output, clip_path)
            except Exception:
                temporary_output.unlink(missing_ok=True)
                raise
            digest = hashlib.sha256()
            with clip_path.open("rb") as rendered_file:
                for chunk in iter(lambda: rendered_file.read(1024 * 1024), b""):
                    digest.update(chunk)
            clip["sha256"] = digest.hexdigest()
            clip["captions_status"] = "burned_in"
            clip["captions_path"] = str(subtitle_path)
            burned_count += 1

        manifest_path = render_dir / "render_manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["clips"] = clips
        manifest["captioning"] = {
            "status": "burned_in" if burned_count else "no_matching_cues",
            "burned_in_clips": burned_count,
            "transcript_path": str(transcript_path),
            "transcript_source_sha256": authorized_media["sha256"],
        }
        temporary_manifest = render_dir / "render_manifest.captioned.partial.json"
        temporary_manifest.write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        os.replace(temporary_manifest, manifest_path)

        return {
            "status": "review",
            "message": "Rights-gated source rendered into reviewable vertical clips; nothing was uploaded.",
            "source_sha256": authorized_media["sha256"],
            "clips": clips,
            "next_step": "Review rights and rendered quality, then use an explicitly configured publisher.",
        }

    markers = get_activity_markers(int(job["id"]))
    Path(settings.output_dir).mkdir(parents=True, exist_ok=True)
    if not markers:
        return {
            "status": "awaiting_source",
            "message": "Queued successfully. No authorized source media or activity markers are configured yet.",
            "source_url": job["source_url"],
            "candidate_windows": [],
            "next_step": "Import timestamped activity markers and configure an authorized media source.",
        }
    return {
        "status": "awaiting_source",
        "message": "Activity markers loaded. Rendering awaits an authorized local media asset.",
        "source_url": job["source_url"],
        "candidate_windows": [],
        "markers_seconds": markers,
        "next_step": "Configure an authorized media asset adapter to inspect duration and render clips.",
    }
