# GTA NEXT 6 — automated Shorts system

This repository contains the engineering foundation for the user's GTA NEXT 6 YouTube Shorts operation. The target is five Shorts per day (2 GTA 6 news/update + 3 viral streamer highlights) for a primarily US audience, with cloud execution, no daily manual intervention, and a strict ₹0 budget.

**Status as of 2026-12-01 (verified against GitHub, see [Control Tower](GTA_NEXT_CONTROL_TOWER.md)):** `main` now contains a scheduled GitHub Actions pipeline (`niche-daily`) that builds GTA news Shorts in the cloud and uploads them to the channel as **public** videos through the YouTube Data API. Two public uploads were returned by run [46287818670](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/46287818670) (video IDs `rRAxdlIozLg`, `3tsvY8EyEMY`). The pipeline is real, but several things are **not** proven: see "What is not yet proven" below. The 3-a-day streamer-highlight lane is **not built**.

## Operating requirements

- Cloud execution only for production media intake, transcription, editing and rendering. The owner's laptop is a browser/control room, not a processing server.
- No local Python, FFmpeg, Docker, video editor, or other heavy setup is required from the owner.
- No paid service, billing activation, card-backed fallback, automatic upgrade, or quota overage without explicit approval. If a genuinely free capacity limit is reached, pause.
- Accept public YouTube/Twitch URLs for preview and metadata. Capture, clip and publish only owner-created media, creator-authorised feeds, appropriately licensed material, or other media with a documented lawful basis covering the intended use. Check separate game-publisher, music, overlay and third-party asset rights where applicable; a URL or credit is not permission.
- Public publishing is the owner's target preference, but it remains disabled until rights, channel identity, quality, duplicate protection, quota, secure OAuth and recovery safeguards are proven.
- Never treat a green CI run, a connected account, or an uploaded secret as proof of deployment or publishing.

## Owner requirements (2026-11-28) and where they stand

- 5 Shorts a day: 2 GTA 6 news/update + 3 viral GTA 6 streamer highlights, cloud only, ₹0. **News lane: running (2 per run).** **Streamer lane: standby code only** (`app/niche/stream_highlight_standby.py` ranks already-authorised chat windows; it fetches, clips and uploads nothing).
- Automated transformative-content check (voiceover + captions + cinematic visuals + music) instead of the six manual attestations: **built for the news lane** (`app/niche/lanes.py`, `app/niche/publisher_adapter.py`). It measures edit quality, not permission. The six-attestation gate still applies to third-party media intake. Details: [TARGET.md](TARGET.md).

## What is already in main

- **Daily news Shorts pipeline** (`app/niche/`, `.github/workflows/niche-daily.yml`): RSS story collection → story dedupe → LLM script (free-tier routing: Free-LLM Router, Gemini, Groq, OpenRouter, with an RSS-source fallback) → TTS (Edge Neural first, Kokoro `am_fenrir` fallback) → cinematic Vice City renderer with highlighted word captions and music → quality gate → `app/youtube_publisher.py`. Schedule `0 1,4,17 * * *` UTC, 2 Shorts per run, public, daily ledger limit 5.
- Extras merged since 2026-11-28: YouTube trend/hook learner (read-only), 8-episode Vice City season + playlist routing, SEO limits, FluidSynth/CC0 sound, 5-archetype story router, daily silent B-roll studio (`daily-broll-studio.yml`), weekly repo scout, automatic safety snapshots.
- FastAPI dashboard, SQLite job queue, worker and checkpoint foundations.
- Rights-gated media intake with six operator attestations, safe file/path checks, media probing and SHA-256 verification.
- FFmpeg renderer (`app/rendering.py`: layouts `cinematic_news`, `streamer_split`, `center_crop`; OpenCV facecam crop; word captions; steady music bed with an outro swell) and `app/creative_renderer.py` / `app/footage_renderer.py`.
- Gated YouTube Data API v3 publisher with local upload ledger; supports public, unlisted and private visibility.
- Cloudflare Worker/D1 metadata API prototype (not deployed), Kaggle connection/smoke/intake workflow foundations, optional OBS/RTMP intake foundation.

## What is not yet proven

- **That uploaded videos are live, processed and on the right channel.** Uploads return `upload_status: accepted_unverified` and `channel_verification: unavailable_upload_only_scope`: the current OAuth token is upload-only, so the publisher cannot read the channel or the video back. I could not open the YouTube pages from the review environment.
- **5 per day.** Three scheduled runs a day × 2 uploads = 6, but the ledger limit is 5. Behaviour on the sixth upload has not been observed. News lane alone makes at most 5; the 3 streamer Shorts do not exist.
- **Reliability.** niche-daily history: 15 successful and 14 failed runs out of 29. On 2026-11-29 failures happened at the build step (runs 46282445019, 46261182455) and at the publish-adapter/scorecard step (46270295791). I did not determine root causes; the failed logs also contain Gemini model 404 errors (the pipeline is designed to fall back).
- **Free-tier cost safety** (Actions minutes, provider quotas, billing on provider accounts) and **durable state**: dedupe and ledger live in the GitHub Actions cache, which can be evicted.
- A real Kaggle render, streamer-clip source acquisition (YouTube blocks downloads from Actions; Twitch untested), and any rights basis for third-party footage.

## Repository map

- `app/` — Python application: queue, rights-gated intake, renderers, gated publisher, and `app/niche/` (the daily Shorts pipeline). Not instructions to run processing locally.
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

The repository includes Python/FFmpeg and Docker packaging for engineering and controlled deployment work. These are not user setup instructions and must not be used to shift production processing onto the owner's laptop. Do not enable billing or run the OAuth helper in Actions (it prints the refresh token). Publishing is already enabled in `niche-daily.yml`; changes to it need the owner's approval.

No feature should be described as deployed, running, legally cleared, or production-ready unless there is current evidence for that exact claim.


## Recent merged upgrades (PRs #65–#80, 2026-11-29 to 2026-12-01)

The current main branch includes the Pro Retention Editor; improved Gemini/OpenRouter fallback and narration calibration; four-beat gamer-psychology scripts; original MIDI music; emotional Edge-TTS delivery and post-cut caption alignment; no-repeat soundtrack rotation and faster hooks; consumer-learning analytics; FLUX-outage procedural visuals; FFmpeg/PyAV and B-roll recovery; stricter image/script/video quality gates; five creator-story formats; and the PR #80 five-scene Vice City fallback plus public oEmbed verification fallback for upload-only OAuth.

See [MERGE_AUDIT.md](MERGE_AUDIT.md) for the exact PR-by-PR record and [GTA_NEXT_CONTROL_TOWER.md](GTA_NEXT_CONTROL_TOWER.md) for current operational boundaries.

**Verification caveat:** PR #80 implements public oEmbed verification as a fallback when `videos.list` is unavailable; this code change alone does not prove that a subsequent live production run successfully verified a public video. Likewise, merged renderer, analytics and fallback code does not establish third-party media rights or a functioning streamer-highlight lane.
