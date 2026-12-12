"""GitHub Actions production telemetry summary for daily Shorts runs."""
from __future__ import annotations

from collections import Counter
import json
from pathlib import Path


def _video_id(value):
    if isinstance(value, dict):
        for key in ("video_id", "videoId", "youtube_video_id"):
            candidate = value.get(key)
            if isinstance(candidate, str) and candidate.strip():
                return candidate.strip()
        for child in value.values():
            found = _video_id(child)
            if found:
                return found
    elif isinstance(value, list):
        for child in value:
            found = _video_id(child)
            if found:
                return found
    return "not reported"


def build_production_telemetry(manifest_paths, publish_results_path=None) -> str:
    """Build a Markdown card with script, source, mix, visuals, SFX and upload details."""
    publish = []
    if publish_results_path and Path(publish_results_path).is_file():
        try:
            publish = json.loads(Path(publish_results_path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            publish = []
    lines = ["## Daily Shorts production telemetry", ""]
    for manifest_path in manifest_paths:
        try:
            data = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        learning=data.get("consumer_learning") or {}
        if learning:
            lines.append("**Analytics learner:** " + str(learning.get("mode", "unavailable")) + f"; {learning.get('videos_scored', 0)} videos scored")
        lines.append(f"### {Path(manifest_path).name}: {data.get('produced', 0)}/{data.get('requested', 0)} produced")
        if not data.get("produced"):
            lines.append("**Publishing skipped:** No eligible Short was produced.")
            rejections = Counter(item.get("reason") or "other" for item in data.get("rejected", []))
            for reason, count in sorted(rejections.items()):
                lines.append(f"- {reason.replace('_', ' ')}: {count}")
        for index, item in enumerate(data.get("items", []), 1):
            status = item.get("script_status") or {}
            provider = status.get("provider", "fallback")
            http = status.get("http_status")
            lines += ["", f"**Short {index} — {provider}" + (f" (HTTP {http})" if http else "") + "**"]
            if status.get("error_reason"):
                lines.append("**Script provider fallback reason:** " + str(status["error_reason"]))
            lines.append("**Spoken script (emotion tags):**")
            tags = item.get("emotion_tags") or []
            if tags:
                for beat in tags:
                    lines.append(f"- [{beat.get('emotion', 'untagged')}] {beat.get('text', '')}")
            else:
                lines.append(str(item.get("commentary", "not recorded")))
            music = item.get("music") or {}
            lines.append("**Music:** " + str(music.get("track", "generated FluidSynth bed")))
            feature=item.get("learning_features") or {}
            if feature:
                lines.append("**Learned dimensions:** " + ", ".join(f"{k}={v}" for k,v in feature.items()))
            if music.get("slice_start_seconds") is not None:
                lines.append(f"- Slice: {music['slice_start_seconds']:.3f}s–{music.get('slice_end_seconds', 0):.3f}s")
            mix = item.get("visual_mix") or {}
            lines.append(f"**Visuals:** {mix.get('fresh_flux_or_generated', 0)} fresh FLUX/generated / {mix.get('veo', 0)} Veo clips ({mix.get('fresh_percent', 0)}% / {mix.get('veo_percent', 0)}%)")
            sfx = item.get("sfx_timestamps") or []
            lines.append("**SFX timestamps:** " + (", ".join(f"{cue.get('cue')} @ {cue.get('seconds')}s" for cue in sfx) or "none"))
            result = publish[index - 1] if isinstance(publish, list) and index <= len(publish) else {}
            if not isinstance(result, dict) or not result:
                lines.append("**Publishing:** No upload result recorded.")
                continue
            if result.get("status") == "uncertain":
                lines.append("**Publishing:** YouTube processing or channel verification is pending.")
            lines.append(f"**YouTube Video ID:** {_video_id(result)}")
    return "\n".join(lines) + "\n"


def write_github_step_summary(manifest_dir="out/niche", publish_results_path="out/niche/youtube-publish-results.json",
                              summary_path=None) -> str:
    """Append telemetry to GITHUB_STEP_SUMMARY; return text for deterministic tests."""
    import os
    summary = build_production_telemetry(sorted(Path(manifest_dir).glob("manifest_*.json")), publish_results_path)
    target_value = summary_path or os.environ.get("GITHUB_STEP_SUMMARY")
    if target_value:
        target = Path(target_value)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8") as stream:
            stream.write(summary)
    return summary


def build_consumer_behavior_summary(weights_path="data/learned_weights.json") -> str:
    """Render the latest learned winners for the GitHub Actions run summary."""
    try:
        data=json.loads(Path(weights_path).read_text(encoding="utf-8"))
    except (OSError,ValueError):
        data={}
    lines=["## Consumer Behavior & Production Telemetry Summary","",
           f"- Analytics mode: {(data.get('last_analytics') or {}).get('mode','not yet available')}",
           f"- Videos scored: {(data.get('last_analytics') or {}).get('videos_scored',0)}"]
    for dimension,table in (data.get("weights") or {}).items():
        winners=sorted(table.items(),key=lambda pair:float(pair[1]),reverse=True)[:3]
        if winners: lines.append("- "+dimension+" winners: "+", ".join(f"{key} ({value})" for key,value in winners))
    return "\n".join(lines)+"\n"
