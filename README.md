# GTA NEXT 6 — automated Shorts system

This repository contains the engineering foundation for the user's GTA NEXT 6 YouTube Shorts operation. The target is five high-quality Shorts per day for a primarily US audience, with cloud execution, no daily manual intervention, and a strict ₹0 budget.

**Important: this is not yet an operational autopublishing service.** The repository contains tested components and prototypes, but no verified persistent cloud worker, media storage, scheduler, live YouTube OAuth session, or unattended five-per-day pipeline.

## Operating requirements

- Cloud execution only for production media intake, transcription, editing and rendering. The owner's laptop is a browser/control room, not a processing server.
- No local Python, FFmpeg, Docker, video editor, or other heavy setup is required from the owner.
- No paid service, billing activation, card-backed fallback, automatic upgrade, or quota overage without explicit approval. If a genuinely free capacity limit is reached, pause.
- Use only footage with documented creator permission, separate game-publisher commercial-use clearance, and third-party music/asset clearance.
- **Every live upload must be Public.** Public is the fixed publishing policy; there is no per-upload public approval switch. Live uploads remain disabled until rights, channel identity, quality, duplicate protection, quota, secure OAuth and recovery safeguards are proven.
- Never treat a green CI run, a connected account, or an uploaded secret as proof of deployment or publishing.

## What is already in main

- FastAPI dashboard, SQLite job queue, worker and checkpoint foundations.
- Rights-gated media intake with six operator attestations, safe file/path checks, media probing and SHA-256 verification.
- Basic FFmpeg 9:16 H.264/AAC renderer using operator-selected clip windows; output is review-only.
- Gated YouTube Data API v3 publisher with channel/visibility readback code and a local upload ledger. It has not been verified with live credentials or a real upload.
- Cloudflare Worker/D1 metadata API prototype. It is not deployed and does not process or store video.
- Kaggle API connection, private CPU smoke-test and rights-gated media-intake workflow foundations.
- Optional OBS/RTMP authorised live-feed intake foundation; not deployed or connected to automated clipping.

See [GTA NEXT Control Tower](GTA_NEXT_CONTROL_TOWER.md) for current status and next dependencies, and [Merge Audit](MERGE_AUDIT.md) for the verified PR-by-PR history.

## What is not yet proven

- A persistent, genuinely zero-cost cloud host, media store and scheduler.
- Secure cloud worker handoff and durable distributed job/duplicate ledger.
- A qualifying rights-cleared GTA source and real media processing run.
- Cloud transcription, highlight selection, cinematic editing, animated captions and final quality checks.
- Secure YouTube OAuth/token refresh and verified GTA NEXT channel identity.
- A real end-to-end Public upload, restart recovery or sustained five-Shorts/day throughput.

## Repository map

- `app/` — current Python application, queue, rights-gated intake, renderer and gated publisher. These are code foundations; they are not instructions to install or run processing locally.
- `cloudflare/` — metadata-only Worker/D1 prototype and local test suite; not deployed.
- `kaggle/` and `.github/workflows/` — bounded remote notebook smoke/intake workflows; not a persistent always-on worker.
- `docs/` — architecture, rights, provider, deployment and optional OBS design notes.
- `tests/` — application regression tests.
- `GTA_NEXT_CONTROL_TOWER.md` — current operational source of truth.
- `MERGE_AUDIT.md` — historical evidence and anti-rebuild inventory.
- `GTA_SOURCE_RIGHTS_AUDIT.md` — source screening and rights status.

## Rights-first source policy

A publicly viewable YouTube URL or a “no copyright” label is not permission. Do not download, receive, process, edit, re-upload or monetise a creator's footage without documented permission covering the intended actions. Creator permission does not automatically clear Rockstar/Take-Two rights, licensed game radio/music, mods, overlays or other third-party assets. Stop if any required right is unclear.

## Developer notes

The repository includes Python/FFmpeg and Docker packaging for engineering and controlled deployment work. These are not user setup instructions and must not be used to shift production processing onto the owner's laptop. Do not deploy, create remote resources, enable billing, run live OAuth or publish until the Control Tower's gates are met.

No feature should be described as deployed, running, legally cleared, or production-ready unless there is current evidence for that exact claim.


### Original motion-graphics jobs

See [Original Motion Graphics Pipeline](docs/ORIGINAL_MOTION_GRAPHICS_PIPELINE.md) for the authenticated queue endpoint, SHA-256 binding and safety behavior. A sourced [GTA VI release-day facts scene](docs/GTA_VI_RELEASE_DAY_FACTS.md) is included as an original text-only content asset.

The pipeline can render an operator-authored JSON scene script from the configured `creative_scenes_dir` (default `scenes`) by passing a `creative_script` filename in the job payload. The script is restricted to a filename inside that directory; path traversal and symbolic links are rejected. The result is written under `output/job-<id>/original-motion.mp4` and returned in `review` status with `quality_approved=false`. This route uses original typography/backgrounds only; it does not supply GTA gameplay, does not bypass commercial-rights requirements for separately supplied assets/audio, and never uploads automatically.
