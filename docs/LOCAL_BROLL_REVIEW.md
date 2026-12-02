# Offline local B-roll review

Run the Local B-roll catalogue workflow on experiment/lean-truth-recovery. This is a separate offline job, not a render or publish job. It reuses existing FFmpeg/Pillow and exact source hashing, and does not consume vision API quota.

Download the local-broll-review-pack artifact:
- catalogue.json: measured duration, geometry, audio, source SHA256, sparse frame features, and possible duplicate pairs. Filename concepts are hints only.
- review-01.jpg etc.: three sampled frames per clip, five clips per page.
- review-template.json: empty human-review records keyed to exact source bytes.

Review the images and original clips where needed. Confirm actual visible concepts, cinematic/gaming suitability, and whether shots should be excluded. Three frames cannot establish action completion or rights. Persist only genuinely reviewed records in the repository in a subsequent authorized visual-only change; do not turn pending labels into approvals automatically.

Cached inventory is keyed to source assets and catalogue implementation. Every restored catalogue is checked against source file digests. The artifact lasts 30 days; the cache is evictable. This is not yet integrated with the adaptive renderer; no changes to the existing Short V1 lock, fresh-media requirement or live visual quality gates. The OpenRouter rate limit still blocks the contextual render until an acceptable review route is verified.

## Actual sampled-frame review
All 42 frames in artifact 15598463528 were inspected. Stored 14 SHA256-bound descriptions in `assets/broll/reviewed_catalogue.json`. Four similar scene pairs identified by content (helicopter rooftop, drifting muscle car, officer rooftop, submerged wreck) despite no fingerprint matches. One wreck variant with prominent text/logo excluded. In experimental contextual rendering, matching local clips use these concepts and scene-group exclusions; local openers must match the first beat and be marked eligible. Unreviewed/blocked local clips are excluded when catalogue matches are present. Fresh sources still require live vision; no bypass or new render triggered by this commit. Sampled-frame review does not establish full action timing, source rights, or authentic gameplay.
