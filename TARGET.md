# TARGET.md — What the owner wants built

_Created: 2026-11-19 · Owner: bloodymarry536-svg · Repo: `youtube-clipping-factory`_

**This file is the owner's requirement spec.** When the owner says "remember what I want", read this file first, then
[GTA_NEXT_CONTROL_TOWER.md](GTA_NEXT_CONTROL_TOWER.md) (live status) and [MERGE_AUDIT.md](MERGE_AUDIT.md) (anti-rebuild
inventory). Do not make the owner repeat the vision.

How the files relate:

| File | Role |
|---|---|
| `TARGET.md` (this file) | **What** the owner wants. Vision, constraints, open decisions, gap table. |
| `GTA_NEXT_CONTROL_TOWER.md` | Day-to-day status, tests passed, what not to rebuild. |
| `PROJECT_CONTROL_TOWER.md` | Long historical evidence (append-only, may be stale). |
| `MERGE_AUDIT.md` | What merged PRs #1–#10 actually delivered. |
| `GTA_SOURCE_RIGHTS_AUDIT.md` | Source/rights screening. Currently **zero** approved sources. |

---

## 1. The vision (owner's words, 2026-11-19, cleaned up)

An all-in-one **super app / website dashboard** for GTA 6 content:

1. **Stream Dashboard.** Opening the site shows the **top live GTA 6 streams from Twitch and YouTube right now**,
   playable in the page. The owner can **add their own links** for clipping.
2. **Clipper Engine.** It **picks the best streams by itself** and **watches the chat** beside the video.
   **Stars = hype meter.** When chat explodes, it **clips the best moment automatically**.
3. **Manual clipping.** The owner can also pick start/end timestamps by hand.
4. **Up to 50 clips from one stream**, easy to select.
5. **Auto-editor.** It edits each clip and the owner can **watch the edit happen live** on the page.
6. **Clip Garage.** A library where every clip lands. Every clip exports in **two formats: 16:9 widescreen and 9:16
   vertical** (Reels / Shorts).
7. **Autopilot.** When nobody is using it, it **creates GTA 6 shorts and uploads them automatically every day**,
   with no intervention, whether or not the owner is running anything.
8. **No sign-up / login** to use it.

## 2. Hard constraints (never violate)

- **₹0 total cost.** No billing, no card, no paid tier, no paid fallback without explicit written approval.
  If a free limit is hit, pause rather than spend.
- **Potato PC (Windows 7, low power).** The owner's PC is a browser only. **No local Python / FFmpeg / Docker / editing.**
  All heavy work (download, transcribe, edit, render) runs in the cloud.
- **Runs without the owner.** The user's PC and home internet must not be dependencies.
- **No secrets in chat or Git.** Never ask the owner to paste passwords, tokens or client secrets.
- **Don't claim done until verified** (a real run, commit, deployment or upload), not just green CI.
- **GitHub is the owner's chosen home** for this project (moved here from the original plan because of the PC and budget).

## 3. How this vision relates to what is already in the repo

The repo was built around a **narrower, rights-first goal**: *5 Shorts/day for the GTA NEXT 6 channel from footage with
documented permission*, with the owner's PC as a control room only. That is the **Autopilot** part (item 7) of this
vision. The **live stream dashboard, chat hype meter, auto-clipper, 50-clip selection, live edit view and Clip Garage
(items 1–6) are new scope** and are **not built**.

The repo already contains reusable foundations. **Do not rebuild them:** FastAPI dashboard, SQLite job queue/worker,
rights-gated media intake, basic FFmpeg 9:16 renderer, gated YouTube API publisher, Kaggle notebook dispatch, Cloudflare
Worker/D1 metadata prototype, livestream URL registration and OBS/RTMP intake design.

## 4. Open decisions and conflicts (owner must decide; do not guess)

| # | Conflict | Why it matters | Options |
|---|---|---|---|
| D1 | **Auto-clipping other people's live streams vs. the repo's rights-first policy.** The repo forbids downloading/editing/re-uploading footage without documented creator permission **and** separate game-publisher (Rockstar/Take-Two) commercial clearance. Auto-clipping any top stream conflicts with that. Auto-uploading it risks copyright strikes and channel termination. | This decides what the Clipper may touch. | (a) Dashboard **watches/embeds** any stream, but **clipping/uploading is limited to an allowlist** of creators who gave written permission, plus the owner's own streams. (b) Owner personally accepts the risk and changes the policy (must be recorded here explicitly). (c) Only clip the owner's own gameplay / licensed material. |
| D2 | **"₹0 forever" vs. real limits.** Always-on live processing is not free anywhere reliable. GitHub Actions is not a 24/7 server; Kaggle/Colab free compute is not guaranteed; private-repo Actions minutes and R2 storage can bill past free allowances. | The repo docs say a guaranteed-zero-spend cloud pipeline is not provable yet. | Poll on a schedule and clip from VODs/short segments instead of true 24/7 live ingest. Verify account spend limits before enabling any schedule. |
| D3 | **"No login" vs. auto-upload.** Visitors need no login, but the YouTube channel must be authorised **once** (OAuth). | Auto-upload is impossible without that one-time grant. | Do the OAuth once via a secure cloud flow; store the token in Secrets. |
| D4 | **Fully automatic Public uploads.** Owner's latest preference is Public with no manual review. The repo keeps Public **disabled** until rights, quality, duplicate, quota and recovery safeguards are proven. | Prevents unreviewed or uncleared uploads. | Keep Private/review until the end-to-end tests pass, then enable Public. |
| D5 | **YouTube reused-content policy.** Minimal edits to others' footage can fail monetisation review. | Auto-clips with little added value may not earn. | Require real added value (commentary, captions, edits). |

## 5. Gap table: vision vs. repo (verified 2026-11-19)

Basis: read all `.md` files, spot-checked code. Confirmed directly: **no scheduled workflow** (`cron`/`schedule:` appears
in none of the 4 workflows), **no Twitch/hype/chat code** in `app/` or `cloudflare/src/`, 37 Python test functions,
`app/` is ~1.7k lines. PR/CI/Kaggle results below are **as recorded in the repo's own docs**, not re-checked live.

| Vision item | Status | Evidence / what exists | What remains |
|---|---|---|---|
| 1a. Top live streams (Twitch + YouTube) | ❌ Not started | Current dashboard (`app/templates/index.html`, 80 lines) lists jobs, not live streams. | Twitch Helix + YouTube Data API fetch, ranking, player embeds. |
| 1b. Add your own links | 🟡 Partial | YouTube Live URL registration with permission fields (`docs/LIVESTREAM_SUPPORT.md`). It only parses the URL; does not check if live or fetch anything. | Twitch links; connect links to clipping jobs. |
| 2a. Auto-pick best streams | ❌ Not started | | Ranking logic. |
| 2b. Chat watching + hype meter (stars) | ❌ Not started | No code. | Twitch IRC / YouTube live chat reader, message-rate + emote scoring, star UI. |
| 2c. Auto-clip on chat spike | ❌ Not started | Clip windows are **operator-selected** only. | Spike detector → clip windows. |
| 3. Manual clip by timestamps | 🟡 Partial | Renderer takes operator-selected clip windows (`app/rendering.py`, `app/pipeline.py`). | UI to pick timestamps in the player. |
| 4. Up to 50 clips per stream | ❌ Not started | | Multi-clip job model + selection UI. |
| 5a. Auto-edit | 🟡 Partial | Basic FFmpeg 9:16 H.264/AAC center-crop, review-only output. Captions exist only in **unmerged draft PRs #15/#16**; #16 has blocking rights/review regressions per the audit. | Captions, hooks, audio, cinematic edit; rework #15/#16 on current `main`. |
| 5b. Watch edit live | ❌ Not started | Queue/worker has status and checkpoints, no live progress view. | Progress streaming UI. |
| 6a. Clip Garage | ❌ Not started | Outputs go into a human review state. | Library page. |
| 6b. Export 16:9 **and** 9:16 | 🟡 Partial | 9:16 only. | 16:9 export. |
| 7a. Unattended daily run | ❌ Not started | No schedule exists. Leading candidate: Kaggle native daily notebook schedule. | Notebook worker + schedule, only after rights/OAuth/idempotency gates pass. |
| 7b. Auto-upload to YouTube | 🟡 Partial | Gated YouTube API publisher with channel/visibility readback and a local 5/day ledger (`app/youtube_publisher.py`). **Never run with live credentials.** One public Short exists on the channel (`cDme_9z3GC8`); the route that uploaded it is not identified. | Secure OAuth, real readback, cross-run duplicate/daily ledger. |
| 8. No login | ✅ Compatible | Dashboard has no user accounts. Note: the repo plan also says don't expose an unauthenticated dashboard to the public. | Decide how to protect owner controls (see D3). |
| Rights-gated intake | ✅ Built | 6 attestations, SHA-256, safe paths, probing (`app/media_intake.py`). | Real run with a cleared source. |
| Cloud worker | 🟡 Proven in part | Kaggle connection test and CPU smoke test passed (per docs). Smoke test does **not** render video. | Real render run on Kaggle. |
| Persistent host/storage/scheduler | ❌ Not started | Cloudflare Worker/D1 is an undeployed metadata prototype. | Choose and verify a free host (see D2). |
| Approved footage source | ❌ **Blocked** | `GTA_SOURCE_RIGHTS_AUDIT.md`: **0 qualifying sources**. | Resolve D1. |

**Honest summary:** the repo is a tested foundation for a rights-gated Shorts pipeline. The stream dashboard, hype
meter, auto-clipper, Clip Garage and daily autopilot are **not built**, and the biggest blocker is **rights (D1)**.

## 6. Proposed build order (cloud-only, ₹0)

Respects the repo's "no skipping dependencies" rule. Each step is a small reviewable PR.

1. **Decide D1–D4** (owner). Record the decisions in section 4.
2. **Stream Dashboard (read-only).** Top live GTA 6 streams from Twitch and YouTube, embedded players, add-your-link box.
   Pure browser + free public APIs; no clipping, no rights risk.
3. **Hype meter.** Read chat (anonymous Twitch IRC; YouTube live chat within quota), compute spike/star scores, show beside the player.
4. **Clip candidates.** Spike detector produces candidate timestamps; manual timestamp picker; up to 50 per stream. Candidates only, no downloads yet.
5. **Rights-gated clipping.** Clip only allowlisted/permitted sources (per D1) through the existing intake → render path.
6. **Editor + live progress.** Reuse the renderer; integrate captions from PRs #15/#16 on top of current `main`; add progress view.
7. **Clip Garage + exports.** Library page; add 16:9 next to existing 9:16.
8. **Cloud worker on Kaggle.** Move rendering off any local assumptions; one real render run.
9. **YouTube auth + one Private upload.** Secure OAuth, channel readback.
10. **Autopilot.** Daily schedule, cross-run duplicate ledger, retries, alerts; then consider Public (D4).

## 7. Rules for any assistant working on this repo

1. Read this file, then the Quick Control Tower and `MERGE_AUDIT.md`, before proposing work.
2. Update section 5 whenever a PR merges, a test is run, something is deployed, or a status changes. Use exact words:
   planned / implemented / tested / deployed / verified operational.
3. Never add paid services, enable billing, or create paid resources.
4. Never ask the owner to install anything locally or run terminal commands; give one browser task at a time.
5. Never download, clip or upload third-party footage unless D1 is resolved and the rights gate passes.
6. Never read, print or commit secrets. Never run the OAuth helper in Actions (it prints the refresh token).
7. Do not repeat passed tests without a relevant change.
