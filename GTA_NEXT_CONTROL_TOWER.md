# GTA NEXT 6 — Quick Control Tower

_Last checked: 2026-11-30 Asia/Kolkata_
_Main project: `bloodymarry536-svg/youtube-clipping-factory` · branch: `main`_

This is the short, day-to-day dashboard. The detailed evidence and historical audit remain in [PROJECT_CONTROL_TOWER.md](PROJECT_CONTROL_TOWER.md) and the dedicated [MERGE_AUDIT.md](MERGE_AUDIT.md). Update these records whenever a PR, test, deployment, permission, provider, budget or publishing status changes. Never repeat a passed test without a relevant code/configuration change or failure.


## Checkpoint — 2026-11-30 (docs synchronised with `main`; supersedes everything below where they differ)

Evidence was read live from GitHub on 2026-11-30: PR list, workflow files, run logs. Anything I could not open (YouTube pages, Actions secrets/variables) is marked unverified.

### What changed since 2026-11-28
- PRs #31 and #33–#64 merged to `main` (197 commits since 2026-11-28; CI on `main` success at 2026-11-29 16:54Z; about 235 test functions). Full table: [MERGE_AUDIT.md](MERGE_AUDIT.md) section 13.
- **`niche-daily` is a live scheduled pipeline**: cron `0 1,4,17 * * *` UTC, 2 Shorts per run, **public** visibility (hard-coded in the workflow), `YOUTUBE_PUBLIC_AUTOPUBLISH_ENABLED=true`, `YOUTUBE_DAILY_UPLOAD_LIMIT=5`, max 2 uploads per run.
- **Real uploads happened**: run [46287818670](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/46287818670) (2026-11-29 17:07Z) returned two public Shorts, `rRAxdlIozLg` and `3tsvY8EyEMY`; run [46272417477](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/46272417477) (14:21Z) also uploaded two. Upload status is `accepted_unverified`; channel check is `unavailable_upload_only_scope`. **I cannot verify that these videos are live or on the intended channel.**
- The YouTube token problem from 2026-11-20 (`invalid_grant`) is evidently resolved: the token now works for uploads. It is upload-only, so channel readback and playlist calls fail with 403 (playlist step is skipped).
- Voice default changed: Edge Neural Andrew/Christopher first, Kokoro `am_fenrir` fallback (workflow env `KOKORO_VOICE=am_fenrir`). `docs/NICHE_SHORTS.md` previously said `am_michael`; corrected.
- The 2026-11-28 reworked PR #28 (voice, captions, streamer split-screen) was merged into the `feature/gta-next-creative-renderer` branch, not directly into `main`. `main`'s `app/niche/` is the later, much larger implementation. My unmerged follow-up work (registry-validated D13 lane, fixed ducking graph, `publish.py`) was **not** pushed and is superseded; it is kept only as a local backup.

### Status of the owner's 2026-11-28 requirements
| Requirement | Status |
|---|---|
| 2 news Shorts per run, cloud, ₹0 | Running. Cost safety not proven (see risks). |
| 3 streamer-highlight Shorts | **Not built.** Only `stream_highlight_standby.py` (metadata ranking, no media access) exists. |
| Automated transformative check replacing six attestations | Built for the news lane (`lanes.py` + `publisher_adapter.py`). It does not cover rights. Third-party media intake still needs the six attestations. |
| Voiceover + dynamic captions + music | Built: Edge/Kokoro voice, highlighted word captions, FluidSynth/synthwave music, CC0 SFX. |
| Private first, then public | Skipped: `niche-daily` publishes **public** (PR #53). `niche-publish` is the manual path and defaults to unlisted. |
| Streamer layout top facecam / bottom gameplay, auto-ducked music | Layout: `app/rendering.py` has `streamer_split` (OpenCV facecam top, gameplay bottom). Ducking: **not present on `main`**. `main` uses a steady music bed with a fixed gain and an outro swell (see `_audio_graph` in `app/rendering.py`; PR #62 is titled "Steady music bed…"). The earlier sidechain-ducking graph from the Copilot branch was invalid in FFmpeg (checked 2026-11-28). No streamer media can reach this layout yet (no source fetcher). |

### Risks and inconsistencies (owner/engineer to resolve)
1. **6 uploads/day vs limit 5.** 3 runs × 2 uploads exceed the ledger cap; the 6th would be refused and may fail the run. Not observed. Fix: lower cron to 2 runs or `MAX_NICHE_UPLOADS_PER_RUN`/count to fit 5.
2. **Docs vs workflow:** `docs/NICHE_SHORTS.md` said twice daily and unlisted by default; the workflow runs three times daily and public. Corrected.
3. **D13 gate is inconsistent.** `lanes.py` accepts `D13_DECISION` a or b (registry only checked for a); `stream_highlight_standby.py` accepts only a and a different file (`data/streamer_permissions.json`). The owner's 2026-11-28 instruction was "b" (CC / explicitly permitted / fair-use commentary). Not reconciled; the lane has no media fetcher, so nothing happens either way.
4. **Public autopublish with no channel readback.** The upload-only token cannot confirm which channel or whether processing succeeded.
5. **State in the Actions cache** (dedupe, season, provider quota, upload ledger): eviction can cause repeats or a reset daily count.
6. **Reliability:** niche-daily has 15 successes and 14 failures among its 29 listed runs. On 2026-11-29, runs 46282445019 and 46261182455 failed at the build step and 46270295791 at the publish-adapter/scorecard step (run 46255575528 also failed; step not checked). Root causes not determined. The failed logs contain Gemini 2.5/2.0 flash 404 errors (the pipeline is built to fall back), so those errors may be noise or a cause: unverified.
7. **Monetisation:** news Shorts built from headlines may be judged low-value/mass-produced (YouTube policy). Unverified how this affects the channel.
8. **Rights:** the news lane uses no game footage and no third-party music (per docs). The generated visuals are "Vice City-inspired" originals; whether that is clear of Rockstar's IP is not something I can verify.

### Open PRs (live 2026-11-30)
All four old PRs conflict with `main` (mergeable state `dirty`).
| PR | What | Recommendation |
|---|---|---|
| #23 | Standalone cinematic renderer | Superseded: its files (`app/creative_renderer.py`, `footage_renderer.py`, `niche/*`) are already in `main`. Close. |
| #21 | Reuse-first captions for the rights-gated intake pipeline | Adds `app/captions.py` (not in `main`). `main`'s niche pipeline has its own captions; only needed for the intake route. Decide whether the intake route is still wanted; likely close. |
| #22 | Upload-ledger inspection/recovery + D1 adapter | Not in `main`. Useful against the cache-eviction risk. Keep; rebase. |
| #24 | Motion-graphics queue + GTA VI release-day facts | Docs/scenes not in `main`. Keep only if wanted; stacked on #21. |
| #37 | Niche cinematic renderer integration (`music.py`, `story_ledger.py`) | Probably superseded by #53–#64. Review then close. |
I closed nothing; these are recommendations.

### Next steps (in order)
1. Resolve risk 1 (6 vs 5 uploads) and confirm in YouTube Studio that the two uploaded videos are live (owner can open https://www.youtube.com/shorts/rRAxdlIozLg and https://www.youtube.com/shorts/3tsvY8EyEMY).
2. Decide whether public autopublish stays on (D4) now that uploads are real.
3. Add a token with `youtube.readonly` scope (or a separate read check) so channel identity and processing can be verified.
4. Close D13 (a or b) and fix the two inconsistent gates before any streamer media is touched.
5. Make dedupe/ledger durable (PR #22 or Cloudflare D1) and measure Actions minutes.

## Checkpoint — 2026-11-28 (owner requirements) — SUPERSEDED by the 2026-11-30 checkpoint above where they differ

- **Owner requirements recorded:** 5 Shorts/day = 2 GTA 6 news + 3 viral streamer highlights; 100% cloud (GitHub Actions + Kaggle); ₹0; automated transformative-content check (AI voiceover + dynamic captions) in place of the six manual attestations. Full text: TARGET.md section 1D. **Nothing here is built or deployed.**
- **Gate status:** `main` still enforces the six attestations. The automated check is a quality check, not a rights check. The D1 rule (2026-11-21) stands until the owner closes D13 in TARGET.md. No route may bypass it.
- **YouTube connection:** secrets `YOUTUBE_OAUTH_CLIENT_ID`, `YOUTUBE_OAUTH_CLIENT_SECRET` and `YOUTUBE_REFRESH_TOKEN` exist, but on 2026-11-20 Google returned `invalid_grant` for the token; the stored value had a space inside it. Needs a fresh token from the owner (and the consent screen set to "In production"). No upload has been made by this pipeline.
- **PR #28 recommendation: do not merge as-is, do not close.** Keep it as a draft and rework it into the 2-a-day news lane. Reasons: (1) it makes 5 text-only news Shorts, not 2 news + 3 highlights, and has no voiceover or captions; (2) it carries `secret-check.yml` and a temporary push trigger that must be removed; (3) it is stacked on draft PR #23; (4) it does not upload. Its collector, planner, SEO and tests are reusable. CI on head `847201a` passed.
- **Where rendering and uploading code lives (`app/`):**
  - On `main`: `rendering.py` (FFmpeg 9:16 render), `pipeline.py` (job flow), `worker.py` (queue runner), `media_intake.py` (intake gate), `youtube_publisher.py` (YouTube upload), `youtube_auth.py` (OAuth helper; prints the token, never run in Actions), `config.py` (settings).
  - Open PRs: `captions.py` (#21, #24), `creative_renderer.py` and `footage_renderer.py` (#23; `creative_renderer.py` also in #24), `d1_upload_ledger.py` (#22), `app/niche/*.py` (#28).
- **Update 2026-11-28 (PR #28 reworked):** news lane is 2/day with Kokoro voiceover (default `am_adam`) and dynamic captions. Actions run [46116526841](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/46116526841) produced 2 of 2 videos (14.9 s and 13.2 s; voice and captions cover the whole clip; 5/5 feeds OK). Temporary workflows removed. The automated transformative check runs on every output (quality only, not permission). Streamer lane (3/day) is configured but **locked** until D13 is decided: it needs `STREAMER_LANE_ENABLED=true`, `D13_DECISION`, and for option a a non-empty permission registry; layout 50/50 split-screen; no downloader exists. Still no upload; PR #28 remains draft and stacked on #23.
- **Not verified:** how the voice sounds (Kokoro's VOICES.md grades am_adam F+, am_fenrir/am_michael/am_puck C+); clips are 13-15 s, not 30 s; Actions-minute cost.
- **Unverified:** a real Kaggle render, Actions/Kaggle minutes for 5 videos a day, Twitch downloads from Actions, free AI script writer, Kokoro voice quality.

## Current authoritative checkpoint — 2026-11-21

This section supersedes older status summaries below when they conflict. Older dated entries are retained as history, not current state.

### Product/source rule (D1 resolved)
- Accept arbitrary YouTube/Twitch URLs for preview, URL parsing, public metadata and research.
- Do not capture/download/record/clip/re-upload arbitrary third-party media merely because a URL was supplied or the video is public.
- Media processing is eligible only for owner-created media, creator-authorised parallel feeds, appropriately licensed media, or another documented lawful basis that covers the actual capture, editing and intended publication. Retain separate publisher/music/overlay/third-party asset checks where applicable.
- Attribution and transformative editing do not substitute for rights. Do not bypass platform access controls or download restrictions.

### Current beta status
- B6 candidate: PR #28 adds text-only niche Shorts generation and renderer fixes. Its PR reports 5/5 outputs and 32 tests; CI run [44679370307](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44679370307) passed on head `847201a10e2f72f76af03c89ec54ef0b41810faa`. This is branch-only evidence, not a merged or deployed feature. It does not upload, add voice-over, or provide durable scheduling/ledger storage.
- PR #28 is stacked on PR #23. Its `.github/workflows/niche-daily.yml` contains a temporary push trigger explicitly marked for removal, and `secret-check.yml` makes live token-refresh attempts using repository secrets. Remove the temporary workflows and do not merge or run the secret-check workflow; handle OAuth validation only through a separately reviewed secure process.
- `main` remains without a verified persistent cloud worker, durable media store, unattended daily schedule, live OAuth session, or end-to-end autopublishing pipeline.

### Open PR review matrix (live GitHub state, 2026-11-21)
| PR | Current role | Review result / next action |
|---|---|---|
| [#28](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/28) | B6 text-only niche Shorts engine; base #23 | CI green; draft. Keep unmerged until temporary push/secret-check workflows are removed, content/source quality is reviewed, and branch dependency is handled. No upload or durable schedule. |
| [#27](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/27) | Feasibility docs / TARGET update | Clean, docs-only, but its TARGET patch carries the superseded D1 no-check decision. Reconcile with current D1 before merge. |
| [#24](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/24) | Original motion graphics queue integration; stacked on #21 | GitHub reports `mergeable=false`, `dirty`; do not merge until conflict is resolved and tests re-run. |
| [#23](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/23) | Standalone renderer and local real-footage renderer | Draft; renderer CI was reported green in PR body. Keep the media eligibility gate; not an arbitrary-URL downloader. Needed as #28's base unless #28 is rebased. |
| [#22](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/22) | SQLite/D1 upload ledger adapter | Ready-for-review, but D1 is not provisioned or connected to publisher. Do not enable cloud resources or billing. Review integration and failure handling before merge. |
| [#21](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/21) | Reuse-first captions in current rights-gated review pipeline | Draft; PR body records 51 passing tests. Review against current main and preserve SHA-256 provenance, six-field intake evidence and `review` handoff. |
| [#18](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/18) | Creative-intelligence design | Draft/design only; do not treat as implementation or allow its stale Cloudflare files to overwrite current main. |
| [#16](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/16) | Legacy local rendering/caption adapter, stacked on #15 | Do not merge as-is: earlier audit found it bypasses current source-hash/publisher-rights evidence and changes review handoff to completed. |
| [#15](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/15) | Earlier standalone caption helper | Superseded for integration purposes by #21's port; keep as reference until #21 is accepted, then close as superseded after confirming no unique required code. |

No PR was merged, closed, approved, or modified in this checkpoint. No workflow was dispatched and no secrets were read.

### Current build order
1. Finish review of B6 PR #28 and remove its temporary workflow triggers before any merge consideration.
2. Reconcile docs-only PR #27 with this D1 resolution.
3. Review #23 renderer and #21 captions, then resolve #24's stack/conflict only if its feature remains in beta scope.
4. Review #22 ledger independently; keep D1 unprovisioned until free-tier/billing and durability checks are proven.
5. Only after source eligibility, secure OAuth, durable idempotency, storage, worker and schedule are verified should publishing automation be enabled.

### Project separation
- Only `main` is in scope for this work. `study-control-tower` is untouched. A branch does not consume runtime resources or interfere with `main`; do not move or delete it merely to reduce system load. A separate repository can be created later if the owner explicitly requests it.

## 1. Our goal

Build a **₹0, cloud-run, fully automated GTA NEXT 6 Shorts operation** that:

- Targets the **USA / Tier-1 audience**.
- Produces and publishes **5 Shorts per day**, with no daily manual intervention.
- Uses GTA 5 / GTA Online first, using owner-created, creator-authorised, appropriately licensed or otherwise lawfully usable media, with separate third-party rights checks.
- Creates high-quality, cinematic, original edits with strong hooks, captions, audio and metadata.
- Publishes **Public** as the user's latest preference — but only after rights, quality, OAuth, duplicate, quota and recovery safeguards are proven.
- Runs without depending on the user's Windows 7 / low-powered PC or home internet.
- Never incurs spending, enables billing, or uses paid fallbacks without explicit approval.

**Project separation:** GTA NEXT is a fresh, separate project. VKBot belonged to the user's other channel and is not a GTA NEXT dependency. The Study Control Tower is also separate.

## 2. Steps to achieve the goal

Work in this order. Do not skip dependencies.

1. **Finish the real cloud control plane:** choose and verify a persistent, zero-cost host, storage and scheduler. Review the existing Cloudflare draft and free-provider constraints before choosing; no billing/card action.
2. **Integrate existing video capabilities safely:** review the already-tested subtitle and rendering PRs (#15 and #16), resolve their stacked-branch dependency, and integrate only after review. Do not rebuild these features from scratch.
3. **Prove authorised media intake:** run the existing rights-gated intake workflow with a private sample dataset that includes permission evidence; inspect its result/artifacts.
4. **Connect the cloud worker to real processing:** stage authorised media, run transcription/selection/editing/rendering remotely, retrieve and validate the finished Short.
5. **Complete YouTube authorisation:** create OAuth client only after the actual deployed callback URL exists; authorise the GTA NEXT channel and verify secure token storage/refresh.
6. **Prove one complete production cycle:** authorised source → edit/render → metadata → YouTube upload → read back visibility and processing status.
7. **Add unattended operations:** scheduler, five-per-day capacity test, retries, alerts, restart recovery, duplicate protection, storage cleanup and US time-zone scheduling.
8. **Enable Public autopublishing** only after the safeguards and end-to-end tests above pass.

**Historical merge audit:** [MERGE_AUDIT.md](MERGE_AUDIT.md) records what merged PRs #1–#10 actually delivered, the tests separately proven, and what remains unbuilt. Read it before proposing rebuilds.

## 3. Completed steps, tests and other achievements

### Verified in GitHub / Google Cloud

| Achievement | Evidence / status |
|---|---|
| Dedicated Google Cloud project **GTA NEXT 6** (`gta-next-6`) | Created; separate from the older VKBot project |
| YouTube Data API v3 | Enabled |
| OAuth branding / consent configuration | User completed |
| `youtube.upload` scope | Visible under Sensitive scopes after Save |
| Kaggle API connection | **Passed** — Actions run #4, ID 44244118444 |
| Kaggle CPU notebook dispatch + wait/poll + output collection | **Passed smoke test** — run #1, ID 43870407235 |
| Main-branch CI | **Passed** — CI #126, run ID 44244750351 |
| Rights-gated Kaggle intake workflow code | Merged; CI passed, but real dataset execution is still pending |
| Dashboard, SQLite queue/worker foundation, duplicate/retry/checkpoint foundations | Existing on `main`; do not rebuild |
| Livestream URL registration and secure OBS/RTMP ingest foundations | Merged; CI passed; live deployment/ingest not proven |
| Subtitle implementation | Tests passed on open PR #15; **not merged to main** |
| Guarded clip rendering + caption implementation | Tests passed on open PR #16; **not merged to main**; stacked on #15 |

### First channel upload — independently visible on YouTube

- One public Short is visible on GTA NEXT 6: **“2 DAYS LEFT… VICE CITY IS CALLING 🌴 | GTA NEXT”** — [watch Short](https://www.youtube.com/shorts/cDme_9z3GC8) (video ID `cDme_9z3GC8`).
- This confirms the channel has a published public Short. It does **not** yet identify which backend/service performed the upload, prove that the repository's `app/youtube_publisher.py` was used, or prove a recurring scheduler / five uploads per day.
- The actual successful upload path must be identified and reused rather than replacing it with the unverified direct API adapter.

### Tests that must NOT be repeated without a reason

- Kaggle connection test #4.
- Kaggle CPU worker smoke test #1.
- Main CI #126.
- PR #15 subtitle CI and PR #16 rendering/caption CI.

Evidence links:
- [Kaggle connection test #4](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44244118444)
- [Kaggle CPU smoke test #1](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/43870407235)
- [Main CI #126](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44244750351)
- [PR #15 — automatic subtitles](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/15)
- [PR #16 — authorised rendering/captions](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/16)
- [GitHub Actions history](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions)

## 4. What to ignore, skip or not rebuild

- **Do not repeat passed tests** listed above unless relevant code/configuration changes or a failure requires diagnosis.
- Do not rebuild the existing dashboard, queue, worker foundation, retry/duplicate/checkpoint logic, provider policy, Kaggle notebook submission, OBS intake or livestream registration. See [MERGE_AUDIT.md](MERGE_AUDIT.md) for the exact PR-by-PR inventory.
- Do not call PR #15 or #16 production-ready: both are open and unmerged. Their green branch CI is already evidence; review/integrate rather than rerun blindly.
- Do not mistake a workflow file or green CI for a real media-processing run, deployment or published Short.
- Do not mistake the Kaggle CPU smoke test for video rendering; it only proves notebook dispatch and artifact collection.
- Do not treat the provider-selection policy or Cloudflare PR #17 as a deployed, persistent cloud service.
- Skip the experimental Windows 7 local setup (PR #12); no local Python, FFmpeg, Docker, editor, rendering or 24/7 PC server.
- Do not use GitHub Actions as a permanently running video server or assume free Colab/Kaggle/Oracle/Cloudflare/Hugging Face capacity is unlimited or guaranteed.
- Do not reuse VKBot as a GTA dependency. Do not mix in the Study Control Tower.
- No paid plans, billing, paid infrastructure or payment-card steps without explicit approval.
- No downloading/reposting public gameplay without documented permission; public availability or a “no copyright” label is not proof of rights. Check Rockstar/Take-Two, music/radio, mods, overlays and other third-party rights separately.
- Do not create OAuth clients using an invented callback URL. Wait until the real host URL exists.
- Do not enable Public autopublishing until the end-to-end safeguards and tests pass.

### Current honest status

**Foundation and several component tests are complete. The automated production system is not yet operational.** PR #17 now contains a local allowlist → render → YouTube dry-run path and a gated direct API adapter. The biggest real gaps are persistent cloud orchestration/storage, OAuth/channel authorization, a live end-to-end upload, unattended scheduling/recovery and proven five-Shorts-per-day capacity.

### Latest implementation checkpoint — local pipeline on PR #17

- Added an explicit `intake/allowlist.json` source allowlist and manifest validation for creator reuse, separate commercial game-publisher rights, and third-party asset clearance. Intake rejects unsafe paths/symlinks, unsupported/oversized media, invalid clip windows, and changed source bytes. This records operator attestations; it does not independently verify legal rights.
- Added local/mounted-folder ingestion, SQLite rights/media records, FFmpeg 9:16 H.264/AAC rendering, a review manifest, and an end-to-end generated-sample test. Jobs stop in `review`; rendering does not upload.
- Added an opt-in direct YouTube Data API v3 adapter to replace Metricool for API publishing. It requires `youtube.upload` and `youtube.readonly` OAuth scopes, a configured expected channel ID, a per-clip quality approval, and explicit upload enablement. Public requires both a global environment gate and per-clip approval. The uploader checks channel identity and reads back visibility/processing; it has not been run with real credentials.
- Added a local upload ledger that caps at five/day and prevents duplicate retries. It is not shared across ephemeral runners. Interrupted attempts stay pending and require manual reconciliation.
- Added `.env.example` values with no credentials, FFmpeg CI installation, intake/publisher documentation, and README status corrections.
- Validation: `python -m pytest -q` — **37 passed** (including a synthetic 35-second source rendered to a 30-second 9:16 clip and passed through publisher dry-run). One existing Starlette/httpx deprecation warning remains. No real YouTube upload, OAuth, deployment, remote media transfer, or scheduled run was performed.

### Zero-cost architecture decision and blockers

- **Local processing/rendering:** works with the user's own machine and local/mounted folder, but is not cloud-independent and is not a reliable 24/7 scheduler.
- **Best-effort cloud candidate:** scheduled GitHub Actions + persistent object storage such as Cloudflare R2 + direct YouTube Data API v3. This is *not guaranteed zero-cost*: private-repository Actions minutes can be billed after included usage, and storage can charge beyond free allowances. No schedule, bucket, cloud credential, or distributed ledger has been created. Therefore the project cannot honestly meet the strict “never incurs spending” goal on this architecture without verified account-level limits and explicit acceptance of residual overage risk.
- **YouTube API:** the direct API is a plausible replacement for Metricool for five inserts/day, but quota alone does not provide authorization, rights, reliable scheduling, storage, retries, or five/day throughput. OAuth verification/channel authorization and account quota remain untested. No API credentials have been added.
- **Required exact environment values for later OAuth setup:** `YOUTUBE_OAUTH_CLIENT_ID`, `YOUTUBE_OAUTH_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN`, `YOUTUBE_EXPECTED_CHANNEL_ID`. The first three are sensitive credentials; the channel ID is configuration. Do not add them until the intended GTA NEXT channel and OAuth client are confirmed.
- **Safety flags/configuration:** keep `YOUTUBE_UPLOAD_ENABLED=false`, `YOUTUBE_DEFAULT_VISIBILITY=private`, `YOUTUBE_PUBLIC_AUTOPUBLISH_ENABLED=false`, and `YOUTUBE_DAILY_UPLOAD_LIMIT=5`. Public is a preference, not an enabled behavior.
- No R2, Actions scheduler, or deployment secrets are defined because the cloud storage/scheduler design is not implemented. Do not invent/add `R2_*` or scheduler secrets yet.

### What to skip now

- Do not repeat the prior Kaggle connection/smoke tests, main CI, or Cloudflare Worker 19-test suite absent relevant code changes/failures.
- Do not run real OAuth or publish from the synthetic fixture; it is only a local dry-run proof.
- Do not treat the local SQLite quota ledger as safe across machines/runners, or the mounted-folder option as a cloud storage adapter.
- Do not enable a scheduled GitHub workflow or create R2/Cloudflare resources while a strict zero-spend guarantee is required and account overage controls are unknown.
- Do not add AI highlight selection, captions, transcripts, or Public auto-publishing under this implementation; clip windows are operator-selected and quality remains a human approval.
- Do not re-run Kaggle or the prior rendering/subtitle PR tests unless code changes warrant it; retain their documented limitations.

### Next priorities

1. Review and merge/integrate PR #15 and #16 in their correct dependency order; this PR's renderer remains a small local adapter and does not replace those broader features.
2. Decide whether to relax the strict zero-spend constraint to allow a quota-bounded/best-effort cloud architecture. If not, retain local/mounted processing and accept that unattended cloud operation is blocked.
3. If cloud overage risk is explicitly accepted, verify current GitHub Actions/R2 account quotas and spending controls, then implement persistent source/output object storage, a scheduled worker, distributed leases/idempotency/quota ledger, recovery, and alerts as a separate reviewable step.
4. Create/authorize the Desktop OAuth client for the intended channel; verify token refresh and channel read-back, then do a controlled Private upload with real cleared content.
5. Test recovery, duplicate handling, and processing completion before considering Public or five/day unattended operation.

**Current honest status:** local authorized-folder intake, rendering, and API dry-run are implemented and tested on PR #17. The technical blockers for persistent cloud storage and scheduling are **not implemented** because no architecture can be guaranteed 100% free without account/budget confirmation. Live publishing and five/day operation remain unproven.

**Detailed intake, OAuth variables and limits:** [docs/AUTHORISED_MEDIA_INTAKE.md](docs/AUTHORISED_MEDIA_INTAKE.md).

**Change log:** local media intake/rendering, gated YouTube adapter, dry-run tests, and zero-cost architecture limitations recorded for PR #17.

---

**Detailed source of truth and historical evidence:** [PROJECT_CONTROL_TOWER.md](PROJECT_CONTROL_TOWER.md).  
**Merged-work register and anti-rebuild audit:** [MERGE_AUDIT.md](MERGE_AUDIT.md).  
**Source discovery and rights audit:** [GTA_SOURCE_RIGHTS_AUDIT.md](GTA_SOURCE_RIGHTS_AUDIT.md).
**Change log:** 2026-11-18 — created this concise four-part dashboard from the detailed Control Tower and the latest recorded repository/Actions audit.

## Latest review checkpoint — 2026-11-18

- PR #15 (automatic subtitles) and PR #16 (authorised local rendering/captions) were reopened for review.
- Both are still marked Draft and GitHub currently reports `mergeable: false`; neither was merged or changed during this review.
- PR #16 explicitly depends on / is stacked on PR #15. Its implementation includes more than caption helpers: it changes the local media pipeline to require recorded download/edit/re-upload/monetisation permissions, stage one operator-provided media file, use activity markers for clip windows, reuse sidecar/embedded captions, render with FFmpeg, burn captions, and checkpoint/reuse outputs. It explicitly does not download URLs or upload/publish videos.
- PR #15 is a subtitle foundation only. It does not itself wire captions into the clipping worker. Bitmap and burned-in/OCR captions are not handled; Whisper is optional and not auto-downloaded.
- PR #16's own docs say it is a local/operator-staged adapter, not cloud/Kaggle-connected production processing; markers are not AI-selected highlights; real authorised media validation is still required.
- Existing CI passes are branch-level unit/synthetic-media evidence, not proof of a deployed worker or real GTA media processing.
- Decision: **do not merge either PR yet**. First resolve the branch/mergeability condition, review their full combined diff and tests, and confirm the target integration remains compatible with the cloud-only/no-local-Python requirement. PR #12 Windows 7/local setup stays excluded.
- Next: obtain a clean mergeable PR #15 onto main; after it is merged, rebase/retarget PR #16 onto the updated main and resolve any conflicts; rerun CI only for the changed integration commits. Then adapt the tested local renderer for remote Kaggle worker execution rather than claiming the local adapter is already cloud-ready.


## Audit refresh — 2026-11-18 11:53 Asia/Kolkata

- Reconciled GitHub closed/open PR collections and recent `main` history: merged PRs remain #1–#10; open PRs are #11–#18.
- The detailed [MERGE_AUDIT.md](MERGE_AUDIT.md) now records the merge-commit reconciliation, current open-PR inventory and repeatable audit triggers.
- Before substantial work, read both this dashboard and `MERGE_AUDIT.md`; after PR/test/deployment/rights/OAuth/provider/publishing changes, update the evidence and limitations. Do not rebuild merged #1–#10 foundations or repeat passed tests without a code/config change or failure.

## Latest progress checkpoint — 2026-11-18 15:10 Asia/Kolkata

### PR #17 control-plane status

- PR #17 was updated to include current `main` without rewriting its history. The latest `main` checkpoint is `992b16d`; its source-rights audit is incorporated below.
- The Cloudflare Worker/D1 draft remains metadata-only: no deployment, scheduler, durable media storage, or Kaggle/local worker bridge.
- TypeScript checking passed and all 19 local Worker tests passed after the code changes. No code/dependency changes were made in this latest documentation/merge update, so those checks do not need to be repeated.
- `npm audit` reported six high-severity transitive development/test dependency findings, including `picomatch` ReDoS. The required Vitest 4+ range has no compatible npm audit fix; keep deployment blocked and recheck upstream.
- Before syncing the latest `main`, GitHub marked PR #17 conflicting. After pushing the sync, GitHub reports the PR mergeable (`clean`). CI passed on head `3010d62` in [run 44278538688](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44278538688) at 2026-11-18 09:43 UTC. The PR remains open and in draft.
- No Cloudflare resources, deployment, billing, media transfer, or GitHub Actions run occurred.

### Rights/source status

- The GTA 5 / GTA Online rights-first scan found **zero qualifying source videos**. Do not download, process, or publish any candidate until creator permission, Rockstar commercial-use rights, and third-party audio/asset clearance are established.
- Do not reuse the screened-out Dope Gameplays video `foZp6irOkUY`; its re-upload scope is unclear and Rockstar commercial rights remain unresolved. See [GTA_SOURCE_RIGHTS_AUDIT.md](GTA_SOURCE_RIGHTS_AUDIT.md) for the evidence and permission matrix.
- The current publishing preference remains Public, but Public autopublishing stays disabled until rights, channel identity, quality, duplicate, quota, and recovery safeguards pass. Metricool Free's monthly allowance does not support five posts/day.

### What to skip

- Do not repeat the Cloudflare typecheck or 19-test suite unless code/dependencies change or a failure needs diagnosis.
- Do not repeat Kaggle connection test #4, Kaggle CPU worker smoke test #1, main CI #126, or the prior PR #15/#16 branch CI without a relevant change or failure.
- Do not create a Cloudflare D1 database, Worker, route, domain, or other remote resource until the exact step is approved after cost/billing implications are verified.
- Do not treat the Cloudflare draft as persistent orchestration, media storage, a scheduler, a Kaggle/local worker bridge, or a publishing service. Do not rebuild foundations already listed for merged PRs #1–#10.

### Next priorities

1. Resolve or obtain an upstream fix for the six high-severity test-tool dependency findings; keep deployment blocked until then.
2. Compare persistent zero-cost host, storage, and scheduler options against current account limits, and specify a secure control-plane-to-worker handoff. No billing/card or remote-resource action.
3. Secure a qualifying source with documented creator permission, separate game-publisher commercial rights, and third-party asset clearance before running intake or processing.
4. Review PRs #15 and #16 together for a safe integration path, preserving their local/operator-staged limitations and avoiding redundant CI runs.
5. Only then extend the metadata API for defined orchestration needs (durable state transitions, idempotent retries, leases/recovery, and auditability); do not add a browser token dashboard.

**Current status:** local Cloudflare validation is complete, but Priority #1 (a verified persistent zero-cost cloud control plane) is not complete. No qualifying GTA source is approved, and there is no deployed service or proof of persistent orchestration.


## Latest checkpoint — 2026-11-18 18:10 Asia/Kolkata

- PR #17 is merged into main. Post-merge main CI passed: [run 44295207875](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44295207875). This is CI only, not deployment or a live upload.
- Owner reports adding YouTube-related GitHub secrets. Secret names/values are not readable through the current GitHub connection; treat as unverified and never expose values. No current workflow consumes YouTube secrets: the repository has only CI and three Kaggle workflows. The app publisher expects runtime environment variables, so repository secrets alone do not connect a deployed publisher.
- Open PRs #15/#16 remain Draft; #16 is stacked on #15. PR #18 and #11–#14 also remain open. Do not repeat successful tests or merge the local-only renderer without checking cloud-only compatibility.
- Direct YouTube OAuth route needs an explicit decision because the previous detailed Control Tower selected already-authorised Metricool as the immediate publishing path. Metricool Free's 20 posts/month cannot meet five/day, and its ChatGPT-side connection is not proven worker-callable.
- No YouTube auth test, channel readback, upload, deployment, scheduler, public autopublish, or five/day run has been verified. Next: confirm secret *names only* and publishing route; then perform a safe non-publishing auth/channel validation if appropriate.


## Independent cross-check — 2026-11-18

- **PR #17 is merged**, not merely a draft: merge commit `75631e433114306d33266a36b0bc1794064c7113`; 29 files changed. It adds the local rights-gated intake, basic FFmpeg 9:16 renderer, gated YouTube API publisher, and Cloudflare metadata Worker prototype.
- PR #17 CI passed (run [44295040827](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44295040827)); post-merge main CI passed (run [44295207875](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44295207875)). The main Python suite contains 37 test functions. No live OAuth/upload/deployment is implied.
- The local renderer uses operator-selected timestamps and basic center crop; it is not yet the cinematic/AI-highlight/animated-caption system. Rights flags are attestations, not independent legal clearance. The publisher has channel and visibility readback code, but uses a local SQLite ledger, not a distributed daily lock.
- **Security:** the current OAuth helper prints the refresh token to stdout and uses a localhost InstalledApp callback. Do not run it in GitHub Actions or log-capturing automation; it needs a secure browser/cloud token handoff first.
- GitHub workflows remain CI plus three Kaggle workflows; none consumes YouTube secrets or runs scheduled YouTube publishing. The newly reported secrets cannot be inspected by the GitHub connection.
- PR #15, #16 and #18 remain open; #16 is stacked on #15. PRs #11–#14 were closed during the 2026-11-18 cleanup. PR #15/#16 branches are 84 commits behind main; #18 is a draft design branch, 56 commits behind main. The separate cloud-worker integration branch is 5 ahead/84 behind main with no PR.
- Quick Tower records the new `gta-next-6` project, YouTube Data API, OAuth consent/branding and `youtube.upload` scope as complete; detailed Tower still has older statements saying the fresh project was not verified. GitHub cannot inspect Google Cloud, so reconcile this as owner-recorded until console readback.
- No test rerun, secret read, OAuth attempt, deployment, cloud resource creation, download, or upload occurred in this audit.


## Copilot repository activity check — 2026-11-18

- Independently checked live GitHub commit search, branch inventory, pull-request inventory, main Control Tower, Project Control Tower, Merge Audit and source-rights audit after the owner confirmed Copilot access was working.
- No new Copilot-authored commit, Copilot audit branch, or Copilot-created pull request attributable to the newly connected read-only audit session was visible in the repository at this check. Existing Copilot co-authored commits relate to earlier PR #17 implementation/documentation and are not evidence that the newly requested audit was completed.
- The read-only audit instruction did not authorize code edits, commits, merges, deployments, secrets access or cloud changes. No such new activity was observed.
- A Chat-only Copilot answer is not stored in GitHub and is not visible through repository inspection; therefore its written findings cannot be graded unless they are provided in the conversation. Repository state itself has been independently checked.
- Current separate `work/free-cloud-worker-integration` branch compares as 5 commits ahead and 87 behind main, with one added file (`docs/USA_PUBLIC_AUTOPUBLISH_POLICY.md`) and no pull request. It remains unmerged and must not be treated as completed production work.
- Conclusion: repository verification is complete; Copilot's chat-only audit response remains unverified/not yet evidenced. Do not count this as new implementation progress.


## PR #15/#16 independent compatibility review — 2026-11-18

- Re-read the live PR metadata, complete per-file patches, review threads, discussion comments, changed-file lists, current `main` files, and branch CI records. No approval, review submission, merge, deployment, or code change was made.
- **PR #15** (`feature/automatic-subtitles`, head `7af59a9302cc2bfae5db7f8b1dd722b871696334`) remains open and Draft, based on the older `f4d8743` commit. It adds only `app/captions.py`, `docs/AUTOMATIC_CAPTIONS.md`, and `tests/test_captions.py` (375 additions; no dependency changes). Its branch CI succeeded in run [43935420019](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/43935420019). It is a reusable caption-helper foundation only; it does not wire captions into the worker. No review submissions, inline threads, or discussion comments were returned.
- Current `main` was `db048cd777ec6dc6c0d3f1117786960fdaa52231` at the branch comparison; PR #15 compared as 7 commits ahead / 88 behind, with merge base `f4d8743`. The first metadata read reported mergeable, but a subsequent fresh read after the documentation-only Control Tower update reported `mergeable: false`. Treat PR #15 as not mergeable until GitHub recomputes a clean result or the branch is refreshed; it remains Draft and unintegrated.
- PR #15 helper review notes: SRT/VTT sidecar parsing and selectable embedded text-track extraction are implemented; Whisper remains optional and is only invoked if called. Bitmap and burned-in/OCR captions are not handled. External ffprobe/ffmpeg calls have no explicit timeout, and segment normalization does not reject non-finite numeric timestamps; address these before treating the helper as production-hardened.
- **PR #16** (`feature/authorised-local-rendering-with-captions`, head `60ee67bf2e38aa2157d04ec5a8cdb762716770d6`) remains open and Draft, based on PR #15's head. Its branch CI succeeded in run [43951457635](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/43951457635). It compares as 29 commits ahead / 88 behind current `main`, with the same old merge base.
- **Blocking compatibility/security regression in PR #16:** current `main`'s `app/pipeline.py` uses PR #17's rights-gated `get_authorized_media` record, verifies the source SHA-256 against the intake record, enforces the six intake attestations (creator permissions, commercial game-publisher rights and third-party asset clearance), and calls the existing review-only renderer. PR #16 replaces that pipeline path with a separate `sources/<job_id>.<extension>` staging route and checks only four legacy permission booleans. It does not consume the current authorized-media record, does not verify the source hash, and bypasses the separate publisher/third-party rights evidence. Do not merge this replacement as-is.
- **Blocking workflow regression in PR #16:** its `process_job` returns `status: completed` after rendering, while current `main` returns `status: review` so the worker places rendered output into human review. The PR #16 return value would skip that review state and mark the job completed. It still does not upload, but it weakens the current review gate.
- PR #16 is explicitly a local/operator-staged adapter, not cloud/Kaggle processing. Its tests include synthetic FFmpeg media, not a real rights-cleared GTA source or playback-quality validation.
- **Decision:** do not approve PR #15 as a proxy for approving the full integration, and do not approve/merge PR #16 in its current form. Keep both drafts unchanged. Rework the caption integration on top of current `main`, preserving the six-field rights manifest, SHA-256 verification, existing renderer/output manifest and `review` state; then rerun only the affected CI. Do not rebuild the media intake or renderer.


## Repository cleanup checkpoint — 2026-11-18

### Obsolete proposals retired (closed, not merged)
- PR #11 resource-credit ledger / hybrid customer business model — closed. GTA NEXT is the user's own channel automation; packages, customer billing and credits are postponed and not a current requirement.
- PR #12 Windows 7 / Python 3.8 local dashboard experiment — closed. It conflicts with the cloud-only, browser-only operating requirement and relies on end-of-life software.
- PR #13 generic reusable development-team framework — closed. It is not GTA NEXT product code and the user's cross-project operating instructions are maintained separately.
- PR #14 proposed `PROJECT_STATUS.md` — closed. It duplicates the active GTA NEXT Control Tower and contains stale/conflicting project assumptions.
- These PRs were closed without merging. Their feature branches still exist; they were not deleted. No code from these proposals entered `main` through this cleanup.

### Retained intentionally — not obsolete yet
- PR #15 subtitle engine and PR #16 rendering/caption adapter — retain for a corrected integration. PR #16 must preserve the current six-field rights attestations, SHA-256 source verification and `review` state.
- PR #18 creative-intelligence design — retain as a future design reference, not production implementation. Its stale Cloudflare changes must not overwrite the current PR #17 implementation.
- Kaggle workflows/notebooks — retain as the only existing tested remote batch-dispatch foundation; no replacement worker has been verified.
- Cloudflare metadata API prototype — retain as an un-deployed control-plane experiment; no persistent worker/storage/scheduler replacement is operational.
- OBS/RTMP code and docs — retain for now as an optional authorised live-source intake path. It has not been replaced by a verified alternative and must not be described as deployed.
- Docker/Compose files — retain as packaging/development artifacts for the existing app/OBS receiver; they are not instructions to install Docker on the user's laptop.

### Cleanup rule
Do not delete code, workflows, tests, configuration or historical evidence solely because a stronger replacement is planned. First verify the replacement is merged, tested for the same responsibility, and referenced by no active path. Closed PR branches remain available as historical recovery points until a separate branch-pruning audit confirms they are safe to delete.

### Next cleanup targets
1. Reconcile stale README and legacy deployment/OBS/local-run instructions with the cloud-only current mission; label local tooling as developer-only, not user setup.
2. Audit open PR #18 for duplicate/stale Cloudflare files before any future merge.
3. Review inactive feature branches for safe deletion only after checking PR dependencies and preserving audit history.


## Automation readiness audit — 2026-11-18 (Issue #19)

- Created [Issue #19 — implement unattended daily publishing trigger](https://github.com/bloodymarry536-svg/youtube-clipping-factory/issues/19) as the single task/handoff point for Copilot or engineering work. The issue now contains an independent repository audit and zero-cost architecture evidence.
- Rechecked current `main`: `app/youtube_publisher.py` is a gated direct YouTube Data API adapter with six rights attestations, source/clip hashes, quality approval, expected channel check, upload readback, and a **local SQLite** five/day ledger. It has no verified live OAuth or production upload.
- Current GitHub Actions files are CI plus three manually dispatched Kaggle workflows. No scheduled YouTube publisher workflow exists, and none of the current workflows consumes YouTube OAuth credentials.
- `kaggle-worker/README.md` remains a scaffold; the existing smoke notebook does not render or upload. Cloudflare Worker/D1 remains an undeployed metadata-only prototype with no Cron trigger, media storage or Kaggle bridge.
- The first public Short is channel-level evidence only; the producing backend is not yet identified. Do not assume the direct API adapter made it.
- Source-rights audit remains at **zero qualifying GTA footage sources**. No unapproved gameplay/trailer may be used to satisfy the five/day target.
- **New leading scheduler candidate:** Kaggle's own Notebook Settings support time-based automatic scheduling daily/weekly/monthly. This may remove the need for recurring GitHub Actions or a Cloudflare Cron resource. Build and test a dedicated private Kaggle publishing notebook, attach Kaggle Secrets in the notebook UI, then configure its daily schedule only after rights, OAuth, idempotency, quota and authorized-media gates pass. Kaggle free compute is not an always-on SLA; verify account scheduling limits and actual run reliability. Official docs: [Kaggle notebooks and scheduling](https://www.kaggle.com/docs/notebooks), [Kaggle CLI secrets](https://github.com/Kaggle/kaggle-cli/blob/main/docs/kernels.md). Cloudflare Cron remains a fallback control-plane candidate, not the first choice.
- **No schedule enabled, no GitHub Actions workflow dispatched, no OAuth secret read, no Cloudflare resource created/deployed, no billing change, and no public autopublish gate changed.**
- Next engineering proof: identify the first upload's exact service/action; build a dedicated Kaggle notebook that uses the existing rights manifest, source SHA-256, quality gate and YouTube API uploader; add cross-run idempotency/five-per-day reconciliation; validate Kaggle Secrets and a manual test run; only then configure native daily scheduling. Verify account-specific free limits and rights-cleared media before activation.


### Connected publishing-service cross-check — Metricool

- Read-only check confirms the connected Metricool brand points to the GTA NEXT 6 channel ID `UCfCOU-kxYelUEfgMalbON_Q`.
- Metricool's published-video analytics includes the first Short: ID `cDme_9z3GC8`, title “2 DAYS LEFT… VICE CITY IS CALLING 🌴 | GTA NEXT”, timestamp `2026-11-17 12:05:41` as returned by Metricool.
- Metricool returned **zero scheduled posts** for 2026-11-18 through 2026-11-26. No posts were created, updated or scheduled during this check.
- This supports Metricool as the already-connected publishing/analytics route, consistent with the earlier MP4 transfer/Short queue workflow. It does not conclusively identify the exact API action that published the first Short; keep that distinction explicit.
- Metricool Free allows 20 published posts per calendar month. Five Shorts/day is approximately 150/month, so Free cannot meet the full target. Metricool API access is Advanced/Custom only; the connected Metricool MCP works on Free but remains subject to the same plan limits.
- Official plan evidence: [Free plan limits](https://help.metricool.com/main-differences-between-free-and-paid-plans-bl0v9), [API access](https://help.metricool.com/plans-add-ons-and-api-access-explained-xux1u), [MCP plan limits](https://help.metricool.com/mcp-limits-and-plan-requirements-h72jg).
- Operational decision: preserve Metricool as the connected authorized publishing route for any permitted Free-plan scheduling/analytics, but do not promise 5/day or bypass its limits. A separate zero-cost route is still required for the remaining capacity.


### Native Kaggle scheduling discovery — 2026-11-18

- Kaggle's official Notebooks documentation now explicitly supports time-based schedules: daily, weekly and monthly, configured from Notebook Editor/Viewer Settings → Schedule a notebook to run.
- Kaggle's official CLI documentation describes Kaggle Secrets: attach secrets in the Notebook UI (Add-ons → Secrets) and retrieve them at runtime through `UserSecretsClient`. The CLI metadata file does not carry secret values.
- Revised preference: test Kaggle's native daily scheduler before adding Cloudflare Cron or recurring private GitHub Actions. A dedicated private Kaggle notebook can be the media-processing/publishing worker and scheduler in one service, subject to account schedule/compute limits and verified reliability.
- The notebook must preserve the six rights attestations, SHA-256, quality approval, expected channel ID, upload readback, duplicate/retry handling and five/day cap. No schedule should be enabled while the source-rights audit has zero approved GTA footage.
- No Kaggle schedule was created or enabled during this audit.
- Sources: https://www.kaggle.com/docs/notebooks ; https://github.com/Kaggle/kaggle-cli/blob/main/docs/kernels.md


### YouTube Data API quota clarification — 2026-11-18

- Google's current docs reflect granular quotas: `videos.insert` has a separate 100-calls/day bucket and costs 1 unit per upload; other endpoints use a separate 10,000-unit/day allocation. Five Shorts/day is within the default upload-call bucket, subject to confirming the actual project Quotas page.
- This makes the existing direct YouTube API adapter quota-plausible for five/day, despite Metricool Free's 20/month cap. It does not prove OAuth, the adapter or the pipeline is production-ready.
- Remaining direct-API blockers: secure refresh-token setup, real channel readback, persistent/available media worker, durable duplicate/day-cap logic, eligible rights-cleared media and real end-to-end tests.
- Official sources: [videos.insert](https://developers.google.com/youtube/data/reference/rest/v3/videos/insert), [API overview](https://developers.google.com/youtube/data/getting-started), [revision history](https://developers.google.com/youtube/data/revision_history).


## Latest audit checkpoint — 2026-11-18

- PR #20 documentation-only update was reviewed and squash-merged; `MERGE_AUDIT.md` Section 10 records the merge. Main now includes the Metricool evidence, Kaggle native scheduler discovery, and YouTube Data API quota correction.
- Engineering handoff remains [Issue #19](https://github.com/bloodymarry536-svg/youtube-clipping-factory/issues/19). It is currently unassigned; native GitHub “Assign to Copilot” UI action is still required if the user wants Copilot coding agent to execute it.
- Leading ₹0 schedule candidate: Kaggle native daily notebook scheduling, rather than a recurring private GitHub Actions workflow or new Cloudflare Cron resource. No notebook uploader or daily schedule has been implemented/enabled yet.
- Metricool is connected to the correct GTA NEXT channel and analytics contains the first Short, but Free's 20-post/month cap cannot meet 5/day.
- YouTube Data API `videos.insert` currently has a separate 100-calls/day bucket; five/day is quota-plausible, pending actual project quota readback.
- Hard blockers remain: zero rights-cleared GTA footage sources; no secure verified direct-API OAuth/upload; no full remote render/publish worker; no cross-run idempotency; no unattended schedule test.
- No post was scheduled or uploaded during this audit. No secrets, OAuth, billing, or cloud resources were touched.


## Source discovery follow-up — 2026-11-19 15:15 Asia/Kolkata

- A new creator-policy lead was found: [No Copyright Gameplay](https://www.youtube.com/@nocopyrightgameplays). Its public channel description says gameplay may be used, edited and monetized in other videos, while forbidding standalone re-upload as another NoCopyrightGameplay / FreeToUseGameplay source channel.
- Direct GTA 5 video leads: [2026-09-14](https://www.youtube.com/watch?v=MoGEOc3kcz8), [2026-09-02](https://www.youtube.com/watch?v=-bGY8MV8IGQ), and [2026-07-08](https://www.youtube.com/watch?v=Q3mKtgUJpGY). A GTA Online lead exists from 2025-08-12: [GTA 5 Online - Free To Use Gameplay](https://www.youtube.com/watch?v=JLfSQnbgVVs). The July 8 video description specifically requires added original content such as commentary, montage or voiceover. No YouTube CC BY label was verified.
- **Still zero qualifying GTA sources for GTA NEXT.** Creator permission is only one layer: Rockstar's published policy describes non-commercial fan use and does not provide blanket commercial permission. Take-Two commercial rights remain unresolved. Download permission is not explicit, and video-specific audio/overlay/third-party asset clearance was not inspected.
- Public channel statistics show newer GTA 5 uploads on 2026-11-16 and 2026-11-18, but exact video URLs were not retrievable in this scan; they were not promoted as candidates.
- No creator was contacted. No reliable public reaction/chat timestamps were found. No footage was downloaded, processed or uploaded. Do not move this lead into the approved intake allowlist until separate publisher rights, per-video creator confirmation and third-party asset clearance are documented.
- Full evidence and permission matrix: [GTA_SOURCE_RIGHTS_AUDIT.md](GTA_SOURCE_RIGHTS_AUDIT.md).


## Latest merged-code checkpoint — 2026-12-01 (PRs #65–#80)

This checkpoint supersedes the older 2026-11-19 operational snapshot above for code-status purposes. The historical rights findings remain in force.

- **PR #65–#69:** upgraded the compositor and sound mix, model fallback, narration calibration, gamer-psychology script structure, OpenRouter fallback and original MIDI composition.
- **PR #70–#73:** added temporary scheduled-trigger test windows, random music slicing, emotional narration/caption alignment, production telemetry, persistent no-repeat music rotation, faster hooks, consumer-learning analytics and FLUX-outage procedural visual fallback.
- **PR #74–#78:** fixed the faster-whisper/PyAV decode path; strengthened image/script gates; added five creator-story formats; validated B-roll MP4s; improved Gemini model discovery and cinematic FFmpeg recovery.
- **PR #80 (merged 2026-12-01):** run #96 fixes include five distinct Pillow-generated Vice City fallback scenes with Ken Burns motion, decoded-video complexity checks, complete offline fallback sentences, safe missing-`items` learning lookup and public oEmbed verification when upload-only OAuth prevents `videos.list`. Merge commit: `98e24a0739bc991a1eee6d35d6cb133fcf485f6e`.

**Current code boundary:** the one-Short-per-run limit and upload workflow remain in main. PR #70 introduced temporary 07:00, 08:00 and 09:00 UTC test windows; do not assume the original 01:00/04:00/17:00 UTC schedule is restored without checking the live workflow schedule. The workflow currently still caps each run at one Short.

**Not proven by these merges:** a live oEmbed success for a newly published video, full channel readback with the upload-only OAuth token, cleared commercial rights for third-party GTA footage/music, five Shorts/day, a working streamer-highlight source lane, or durable cross-run storage. Keep these as open verification items, not completed features.

See [MERGE_AUDIT.md](MERGE_AUDIT.md) for the PR-by-PR change register and [README.md](README.md) for the repository overview.
