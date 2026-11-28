"""Convert generated, source-cited news Shorts into an automated publisher manifest."""
from __future__ import annotations
import argparse, hashlib, json, shutil
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from .cards import Card
from .planner import canonical_url, same_topic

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
                        public_publish_approved: bool = False) -> Path:
    """Adapt only clips that passed the automated pipeline checks.

    Public approval is an explicit caller policy decision (AUTO_PUBLISH_VISIBILITY=public),
    not inferred from the news source or the media itself.
    """
    if public_publish_approved and not quality_approved:
        raise AdapterError("Public approval requires the automated quality gate to pass.")
    source_manifest = Path(source_manifest).resolve(strict=True)
    if source_manifest.is_symlink() or not source_manifest.is_file():
        raise AdapterError("News manifest must be a regular file.")
    try:
        data = json.loads(source_manifest.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AdapterError(f"Cannot read news manifest: {exc}") from exc
    if data.get("lane") != "news" or not isinstance(data.get("items"), list):
        raise AdapterError("Expected a daily news-lane manifest.")
    items = data["items"]
    if not items or len(items) > 5 or data.get("produced") != len(items):
        raise AdapterError("News manifest must contain 1-5 produced items.")
    root = source_manifest.parent.resolve()
    out = Path(output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    clips: list[dict[str, Any]] = []
    digest_parts: list[str] = []
    seen_story_ids: set[str] = set()
    seen_source_urls: set[str] = set()
    seen_topics: list[Card] = []
    for index, item in enumerate(items, 1):
        if not isinstance(item, dict) or item.get("check_passed") is not True:
            raise AdapterError(f"News item {index} has not passed the voiceover/caption quality checks.")
        checks = item.get("checks")
        if (item.get("renderer") != "app.rendering.render_clips"
                or not isinstance(checks, dict)
                or checks.get("cinematic_visuals") is not True
                or checks.get("captions_rendered") is not True
                or int(checks.get("caption_word_count", 0)) < 5
                or checks.get("music_used") is not True):
            raise AdapterError(
                f"News item {index} is not a verified shared-renderer cinematic Short with captions and music."
            )
        card, metadata = item.get("card"), item.get("metadata")
        if not isinstance(card, dict) or not isinstance(metadata, dict):
            raise AdapterError(f"News item {index} is missing its card or metadata.")
        story_id = card.get("id")
        if not isinstance(story_id, str) or not story_id.strip():
            raise AdapterError(f"News item {index} is missing its stable story ID.")
        source_url = card.get("source_url")
        parsed = urlparse(source_url if isinstance(source_url, str) else "")
        if parsed.scheme != "https" or not parsed.netloc:
            raise AdapterError(f"News item {index} has no valid HTTPS source URL.")
        source_key = canonical_url(source_url)
        if story_id in seen_story_ids or source_key in seen_source_urls:
            raise AdapterError(f"News item {index} duplicates a story ID or canonical source URL.")
        candidate_story = Card(
            str(card.get("title") or metadata.get("title") or ""),
            source_url,
            str(card.get("source_name") or "Source"),
            str(card.get("published") or "1970-01-01"),
            str(card.get("kind") or "news"),
            str(card.get("summary") or ""),
        )
        if any(same_topic(candidate_story, previous) for previous in seen_topics):
            raise AdapterError(f"News item {index} repeats a topic already present in this publish batch.")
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
        title, description, tags = metadata.get("title"), metadata.get("description"), metadata.get("tags")
        if (not isinstance(title, str) or not title.strip()
                or not isinstance(description, str) or source_url not in description
                or not isinstance(tags, list) or any(not isinstance(t, str) for t in tags)):
            raise AdapterError(f"News item {index} has invalid YouTube metadata or missing source citation.")
        destination = out / f"clip-{index:02d}.mp4"
        shutil.copy2(video, destination)
        clip_hash = _sha256(destination)
        digest_parts.append(f"{story_id}:{source_url}:{clip_hash}")
        clips.append({
            "story_id": story_id,
            "story_title": candidate_story.title,
            "story_summary": candidate_story.summary,
            "story_published": candidate_story.published,
            "story_topic_key": str(card.get("topic_key") or ""),
            "path": str(destination), "sha256": clip_hash,
            "title": title.strip()[:100], "description": description[:5000],
            "tags": [tag.strip()[:30] for tag in tags[:30]],
            "quality_approved": bool(quality_approved),
            "public_publish_approved": bool(public_publish_approved),
            "source_url": source_url,
        })
        seen_story_ids.add(story_id)
        seen_source_urls.add(source_key)
        seen_topics.append(candidate_story)
    rights = {
        "mode": "original_news",
        "evidence_reference": "Generated text-only news summary; source URL retained per clip",
        "voice_engine": "kokoro",
        "permissions": {
            "original_commentary": True, "synthetic_voice": True,
            "source_cited": True, "no_game_footage_or_third_party_music": True,
        },
    }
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
