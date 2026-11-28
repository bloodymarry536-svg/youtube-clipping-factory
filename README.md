# GTA NEXT 6 — automated Shorts system

This repository contains the engineering foundation for the user's GTA NEXT 6 YouTube Shorts operation. The target is five Shorts per day (2 GTA 6 news/update + 3 viral streamer highlights) for a primarily US audience, with cloud execution, no daily manual intervention, and a strict ₹0 budget.

**Important: this is not yet an operational autopublishing service.** The repository contains tested components and prototypes, plus an open PR (#28) for a text-only niche Shorts generator. There is still no verified persistent cloud worker, durable media storage, unattended daily scheduler, live YouTube OAuth session, or end-to-end five-per-day publishing pipeline.

## Operating requirements

- Cloud execution only for production media intake, transcription, editing and rendering. The owner's laptop is a browser/control room, not a processing server.
- No local Python, FFmpeg, Docker, video editor, or other heavy setup is required from the owner.
- No paid service, billing activation, card-backed fallback, automatic upgrade, or quota overage without explicit approval. If a genuinely free capacity limit is reached, pause.
- Accept public YouTube/Twitch URLs for preview and metadata. Capture, clip and publish only owner-created media, creator-authorised feeds, appropriately licensed material, or other media with a documented lawful basis covering the intended use. Check separate game-publisher, music, overlay and third-party asset rights where applicable; a URL or credit is not permission.
- Public publishing is the owner's target preference, but it remains disabled until rights, channel identity, quality, duplicate protection, quota, secure OAuth and recovery safeguards are proven.
- Never treat a green CI run, a connected account, or an uploaded secret as proof of deployment or publishing.

## Owner requirements recorded 2026-11-28 (not built)

- 5 Shorts a day: 2 GTA 6 news/update + 3 viral GTA 6 streamer highlights, run in the cloud (GitHub Actions + Kaggle worker) at ₹0.
- The owner asked to replace the six manual attestations with an automated transformative-content check (AI voiceover commentary + dynamic captions on every clip). `main` still enforces the six attestations. That check judges edit quality, not permission; the streamer lane stays off until the permission decision (D13) is closed. Details: [TARGET.md](TARGET.md) section 1D.

## What is already in main

- FastAPI dashboard, SQLite job queue, worker and checkpoint foundations.
- Rights-gated media intake with six operator attestations, safe file/path checks, media probing and SHA-256 verification.
- Basic FFmpeg 9:16 H.264/AAC renderer using operator-selected clip windows; output is review-only.
- Gated YouTube Data API v3 publisher with channel/visibility readback code and a local upload ledger. It has not been verified with live credentials or a real upload.
- Cloudflare Worker/D1 metadata API prototype. It is not deployed and does not process or store video.
- Kaggle API connection, private CPU smoke-test and rights-gated media-intake workflow foundations.
- Optional OBS/RTMP authorised live-feed intake foundation; not deployed or connected to automated clipping.

PR #28 adds a text-only B6 content engine but is not merged and does not upload. See [GTA NEXT Control Tower](GTA_NEXT_CONTROL_TOWER.md) for current status and next dependencies, and [Merge Audit](MERGE_AUDIT.md) for the verified PR-by-PR history.

## What is not yet proven

- A persistent, genuinely zero-cost cloud host, media store and scheduler.
- Secure cloud worker handoff and durable distributed job/duplicate ledger.
- A qualifying rights-cleared GTA source and real media processing run.
- Free AI voiceover, a real Kaggle render, the automated transformative-content check, cloud transcription, highlight selection, cinematic editing, animated captions and final quality checks.
- Secure YouTube OAuth/token refresh and verified GTA NEXT channel identity.
- A real end-to-end upload, public autopublishing, restart recovery or sustained five-Shorts/day throughput.

## Repository map

- `app/` — current Python application, queue, rights-gated intake, renderer and gated publisher. These are code foundations; they are not instructions to install or run processing locally.
- `cloudflare/` — metadata-only Worker/D1 prototype and local test suite; not deployed.
- `kaggle/` and `.github/workflows/` — bounded remote notebook smoke/intake workflows; not a persistent always-on worker.
- `docs/` — architecture, rights, provider, deployment and optional OBS design notes.
- `tests/` — application regression tests.
- `TARGET.md` — the owner's requirement spec (what we want built), open decisions and a vision-vs-repo gap table. Read first.
- `GTA_NEXT_CONTROL_TOWER.md` — current operational source of truth.
- `MERGE_AUDIT.md` — historical evidence and anti-rebuild inventory.
- `GTA_SOURCE_RIGHTS_AUDIT.md` — source screening and rights status.

## Rights-first source policy

A publicly viewable YouTube URL or a “no copyright” label is not permission. Do not download, receive, process, edit, re-upload or monetise a creator's footage without documented permission covering the intended actions. Creator permission does not automatically clear Rockstar/Take-Two rights, licensed game radio/music, mods, overlays or other third-party assets. Stop if any required right is unclear.

## Developer notes

The repository includes Python/FFmpeg and Docker packaging for engineering and controlled deployment work. These are not user setup instructions and must not be used to shift production processing onto the owner's laptop. Do not deploy, create remote resources, enable billing, run live OAuth or publish until the Control Tower's gates are met.

No feature should be described as deployed, running, legally cleared, or production-ready unless there is current evidence for that exact claim.
