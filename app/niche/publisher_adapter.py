"""Convert generated, source-cited news Shorts into an automated publisher manifest."""
from __future__ import annotations
import argparse, hashlib, json, shutil
from pathlib import Path
from typing import Any
from app.rendering import verify_audio_track
from .creator_preview_evidence import creator_source, verify_creator_preview
from urllib.parse import urlparse

class AdapterError(ValueError):
    pass

def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as media:
        for chunk in iter(lambda: media.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def adapt_news_manifest(source_manifest: str | Path, output_dir: str | Path, *,
                        quality_approved: bool = False,
                        public_publish_approved: bool = False,
                        creator_rehearsal: bool = False,
                        creator_ledger: Path | None = None) -> Path:
    """Adapt only clips that passed the automated pipeline checks.

    Public approval is an explicit caller policy decision (AUTO_PUBLISH_VISIBILITY=public),
    not inferred from the news source or the media itself.
    """
    if creator_rehearsal and (quality_approved or public_publish_approved):
        raise AdapterError("Creator rehearsals cannot carry upload approvals.")
    if public_publish_approved and not quality_approved:
        raise AdapterError("Public approval requires the automated quality gate to pass.")
    source_manifest = Path(source_manifest)
    if source_manifest.is_symlink() or not source_manifest.is_file():
        raise AdapterError("News manifest must be a regular file.")
    source_manifest = source_manifest.resolve(strict=True)
    try:
        data = json.loads(source_manifest.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AdapterError(f"Cannot read news manifest: {exc}") from exc
    if data.get("lane") != "news" or not isinstance(data.get("items"), list):
        raise AdapterError("Expected a daily news-lane manifest.")
    items = data["items"]
    if not items or len(items) > 5 or data.get("produced") != len(items):
        raise AdapterError("News manifest must contain 1-5 produced items.")
    if creator_rehearsal and data.get("requested") != len(items):
        raise AdapterError("Autonomous creator batch is incomplete.")
    root = source_manifest.parent.resolve()
    provenance = json.loads(creator_ledger.read_text(encoding="utf-8")) if creator_rehearsal and creator_ledger else {}
    out = Path(output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    clips: list[dict[str, Any]] = []
    digest_parts: list[str] = []
    for index, item in enumerate(items, 1):
        if not isinstance(item, dict) or item.get("check_passed") is not True:
            raise AdapterError(f"News item {index} has not passed the voiceover/caption quality checks.")
        is_preview = item.get("reviewed_creator_preview") is True or item.get("production_eligible") is False
        if is_preview != creator_rehearsal:
            raise AdapterError(f"News item {index} cannot enter this publishing path.")
        checks = item.get("checks")
        renderer = "app.rendering.center_crop" if creator_rehearsal else "app.rendering.cinematic_news"
        if (item.get("cinematic_visuals") is not True or not isinstance(checks, dict)
                or checks.get("cinematic_visuals") is not True
                or checks.get("renderer") != renderer
                or checks.get("highlighted_word_captions") is not True
                or checks.get("music_used") is not True
                or not isinstance(checks.get("pixel_quality"), dict)
                or checks["pixel_quality"].get("sampled_frames", 0) < 3
                or checks["pixel_quality"].get("unique_frames", 0) < 3
                or checks["pixel_quality"].get("minimum_pixel_variance", 0) < 120
                or checks.get("script_quality", {}).get("passed") is not True):
            raise AdapterError(f"News item {index} is not a complete cinematic Vice City Short.")
        duration = checks.get("video_s")
        voiceover = checks.get("voiceover_s")
        captions = checks.get("caption_s")
        if (not isinstance(duration, (int, float)) or not 12.0 <= duration <= 58.0
                or not isinstance(voiceover, (int, float)) or voiceover < duration * 0.6
                or not isinstance(captions, (int, float)) or captions < voiceover * 0.9):
            raise AdapterError(f"News item {index} must be a 12-58 second cinematic Short with voice and caption coverage.")
        card, metadata = item.get("card"), item.get("metadata")
        if not isinstance(card, dict) or not isinstance(metadata, dict):
            raise AdapterError(f"News item {index} is missing its card or metadata.")
        source_headline = metadata.get("source_headline") or card.get("title")
        source_summary = card.get("summary")
        if creator_rehearsal:
            source_headline, source_summary = creator_source(card, provenance, root)
        if not isinstance(source_headline, str) or not source_headline.strip():
            raise AdapterError(f"News item {index} is missing its original source headline.")
        story_id = card.get("id")
        if not isinstance(story_id, str) or not story_id.strip():
            raise AdapterError(f"News item {index} is missing its stable story ID.")
        source_url = card.get("source_url")
        parsed = urlparse(source_url if isinstance(source_url, str) else "")
        if parsed.scheme != "https" or not parsed.netloc:
            raise AdapterError(f"News item {index} has no valid HTTPS source URL.")
        raw_video = item.get("video")
        if not isinstance(raw_video, str) or not raw_video:
            raise AdapterError(f"News item {index} has no rendered video.")
        candidate = Path(raw_video)
        if candidate.is_symlink():
            raise AdapterError(f"News item {index} video cannot be a symlink.")
        if not candidate.is_absolute():
            candidate = candidate.resolve() if candidate.is_file() else root / candidate
        if candidate.is_symlink():
            raise AdapterError(f"News item {index} video cannot be a symlink.")
        video = candidate.resolve(strict=True)
        if root not in video.parents or not video.is_file():
            raise AdapterError(f"News item {index} video must remain inside the news output directory.")
        try:
            audio_report = verify_audio_track(video)
        except Exception as exc:
            raise AdapterError(f"News item {index} failed mandatory final audio verification: {exc}") from exc
        title, description, tags = metadata.get("title"), metadata.get("description"), metadata.get("tags")
        if (not isinstance(title, str) or not title.strip()
                or not isinstance(description, str) or source_url not in description
                or not isinstance(tags, list) or any(not isinstance(t, str) for t in tags)):
            raise AdapterError(f"News item {index} has invalid YouTube metadata or missing source citation.")
        if creator_rehearsal:
            if len(description) > 5000:
                raise AdapterError(f"Creator item {index} credits would be truncated.")
            try:
                verify_creator_preview(item, video, description, _sha256)
            except (ValueError, OSError) as exc:
                raise AdapterError(f"Creator item {index} failed rehearsal evidence checks: {exc}") from exc
        destination = out / f"clip-{index:02d}.mp4"
        shutil.copy2(video, destination)
        clip_hash = _sha256(destination)
        if creator_rehearsal and clip_hash != item["video_sha256"]:
            raise AdapterError(f"Creator item {index} changed during staging.")
        digest_parts.append(f"{story_id}:{source_url}:{clip_hash}")
        season = item.get("season")
        season_fields = {}
        if season is not None:
            if (not isinstance(season, dict)
                    or not isinstance(season.get("season_number"), int)
                    or season["season_number"] < 1
                    or not isinstance(season.get("episode_number"), int)
                    or not 1 <= season["episode_number"] <= 8
                    or not isinstance(season.get("story_arc_after"), str)):
                raise AdapterError(f"News item {index} has invalid season/episode state.")
            season_fields = {
                "season_number": season["season_number"],
                "episode_number": season["episode_number"],
                "episode_label": str(season.get("episode_label", "")),
                "episode_beat": str(season.get("episode_beat", "")),
                "story_arc": str(season.get("story_arc", "")),
                "story_arc_after": season["story_arc_after"],
                "next_season_teaser": str(season.get("next_season_teaser", "")),
                "season_finale": bool(season.get("season_finale", False)),
            }
        clips.append({
            **season_fields,
            "playlist_lane": str(metadata.get("playlist_lane") or item.get("playlist_lane") or ""),
            "content_lane": str(item.get("lane") or data.get("lane") or ""),
            "kind": str(card.get("kind") or ""),
            "story_id": story_id,
            "source_headline": source_headline.strip(),
            "source_summary": str(source_summary or ""),
            "commentary": item.get("script" if creator_rehearsal else "commentary"), "story_seconds": voiceover,
            "path": str(destination), "sha256": clip_hash,
            "audio_verification": audio_report,
            "title": title.strip()[:100], "description": description[:5000],
            "tags": [tag.strip()[:30] for tag in tags[:30]],
            "quality_approved": bool(quality_approved),
            "public_publish_approved": bool(public_publish_approved),
            "source_url": source_url,
            "learning_features": item.get("learning_features") or {},
            **({"creator_preview": True} if creator_rehearsal else {}),
        })
    rights = {
        "mode": "original_news",
        "evidence_reference": "Original commentary, procedurally generated Vice City-inspired visuals and original synthwave; source URL retained per clip",
        "visual_engine": "app.rendering.cinematic_news",
        "music_engine": "procedural_synthwave_or_owner_supplied_original",
        "voice_engine": "kokoro",
        "permissions": {
            "original_commentary": True, "synthetic_voice": True,
            "source_cited": True, "no_game_footage_or_third_party_music": True,
        },
    }
    if creator_rehearsal:
        rights = {"mode": "creator_rehearsal", "evidence_reference": "Preview credits in each description"}
    manifest = {
        "status": "ready_for_review", "content_type": "original_text_news",
        "source_sha256": hashlib.sha256("|".join(digest_parts).encode("utf-8")).hexdigest(),
        "rights": rights, "clips": clips,
    }
    result = out / "render_manifest.json"
    temporary = out / "render_manifest.partial.json"
    temporary.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    temporary.replace(result)
    return result

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--quality-approved", action="store_true",
                        help="Set only after the automated voiceover/caption checks pass.")
    parser.add_argument("--approve-public", action="store_true",
                        help="Set only when the owner has enabled public auto-publishing.")
    args = parser.parse_args(argv)
    try:
        result = adapt_news_manifest(
            args.manifest, args.out, quality_approved=args.quality_approved,
            public_publish_approved=args.approve_public,
        )
        print(json.dumps({"status": "ready_for_publish", "manifest": str(result)}, indent=2))
        return 0
    except (OSError, AdapterError) as exc:
        parser.exit(1, f"Publisher manifest blocked: {exc}\n")

if __name__ == "__main__":
    raise SystemExit(main())
