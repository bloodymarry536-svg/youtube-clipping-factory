# GTA NEXT 6 — Merge & Achievement Audit

_Last verified: 2026-11-18 (Asia/Kolkata)_  
_Repository: `bloodymarry536-svg/youtube-clipping-factory` · audited branch: `main`_

This is the durable record of what earlier merged pull requests actually added. A merged PR proves code entered `main`; it does **not** by itself prove a feature was deployed, exercised with real media, or operating unattended.

## 1. Merged pull-request register

| PR | Merged change | What is now in the repository | What it does NOT prove |
|---|---|---|---|
| [#1](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/1) | Conservative free-provider controller | Provider/task policy; rendering and transcription restricted to Kaggle candidate; metadata roles for Cloudflare/HF; fresh explicit free-capacity requirement; safe checkpoint allowlist; pause rather than paid/unverified fallback. | No live provider adapter, quota probe, automatic dispatch or rendering. |
| [#2](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/2) | Persistent provider status and job checkpoints | SQLite tables/functions for provider observations, `waiting_for_capacity`, safe checkpoint persistence/retrieval and validation tests. | No live provider observation or worker resumption in production. |
| [#3](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/3) | Kaggle API connection smoke test | Manual GitHub Actions workflow authenticating with existing `KAGGLE_API_TOKEN`; lists own kernels; worker scaffold README. | No notebook execution, GPU, media processing or upload. |
| [#4](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/4) | Kaggle CLI dependency fix | Adds missing `six` dependency so Kaggle CLI import/authentication works. | No additional worker capability; still API/auth test. |
| [#5](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/5) | Private Kaggle CPU worker smoke test | Private CPU / internet-disabled notebook; writes `worker_result.json`; manual Actions workflow submits, polls, retrieves and validates output artifact. | No GTA media, GPU, transcription, editing, rendering, YouTube upload or schedule. |
| [#6](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/6) | Kaggle notebook title/slug correction | Aligns notebook title with configured Kaggle kernel slug. | No new runtime feature. |
| [#7](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/7) | Rights-gated Kaggle media intake | Private CPU notebook validates `rights_manifest.json` and media metadata; manual Actions workflow attaches a private Kaggle Dataset, submits notebook and retrieves a 7-day report artifact. Requires explicit download/edit/re-upload/monetise permissions. | No transcription, clip selection, edit, render, upload or proven real-dataset execution. Green workflow alone is not rights clearance; inspect report and require `media_validated`. |
| [#8](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/8) | Media-intake submission bug fix | Removes redundant self-copy commands that could fail before Kaggle submission. | No new feature; workflow still needs a real dataset run. |
| [#9](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/9) | Livestream URL identification and OBS feed registration | Dashboard registration, YouTube video-ID parsing, creator/evidence/permission attestations, SQLite session records and authenticated read-only API. | URL registration is not a video feed; no live receiver, recording, AI detection or clipping. |
| [#10](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/10) | Secure OBS RTMP ingest foundation | Optional MediaMTX RTMP/HLS Docker service; one-time OBS key display; SHA-256 key-hash storage; RTMP publish-only auth callback; setup docs/tests. | Not hosted or deployed. Needs reachable machine, uptime, bandwidth, HTTPS/dashboard protection/firewall and private stream test. No recording, AI analysis, rendering, failover or YouTube upload. |

## 2. Verified real-world / workflow achievements

These are separately evidenced from the merged code:
- Kaggle API authentication workflow #4 passed: [run 44244118444](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44244118444).
- Kaggle CPU notebook dispatch/result-collection smoke test #1 passed: [run 43870407235](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/43870407235).
- Main CI #126 passed: [run 44244750351](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44244750351).
- PR #15 subtitle CI passed on its branch: [run 43935420019](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/43935420019); PR remains unmerged.
- PR #16 authorised local-render/caption CI passed on its branch: [run 43951457635](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/43951457635); PR remains unmerged and stacked on #15.
- One automatic YouTube Short upload was reported by the user, reported Private at the time. It is not an independently verified current Studio/API readback and does not prove public or recurring uploads.

## 3. Important main-branch foundations already built — extend, do not rebuild

- FastAPI dashboard and SQLite job queue.
- Job deduplication / retry / activity-marker foundations.
- Rights-clearance records and permission attestations.
- Provider-selection policy and persisted capacity/checkpoint primitives.
- Kaggle API auth workflow and notebook dispatch/result retrieval smoke path.
- Rights-gated Kaggle media-intake workflow.
- Livestream URL/OBS session registration and secure RTMP ingest code foundation.

## 4. Known gaps / do not overclaim

- Main pipeline still waits for authorised source media; no complete production transcription → story/highlight selection → render → metadata → upload chain is proven.
- Kaggle CPU smoke test is not a video renderer. The rights-gated intake workflow has not been proven with a real private authorised-media dataset.
- PR #15 and #16 are open, Draft, unmerged; tests on their branches are not main-branch production capability.
- PR #17 Cloudflare control-plane draft and PR #18 creative-intelligence design are not deployed/operating systems.
- No verified persistent free cloud host/storage/scheduler, channel OAuth client/authorization/token refresh, unattended retries/recovery, USA schedule, or sustainable five-Shorts/day throughput.
- OBS/RTMP is code only until deployed and privately tested.
- Public autopublishing remains blocked until rights, OAuth, duplicate, quota, quality and recovery controls pass.
- No billing, paid fallback, card-backed overflow or local Windows 7/Python installation.

## 5. Audit maintenance protocol

Update this audit and the Quick Control Tower **whenever** any of these happens:
1. A PR is opened, materially changed, merged, closed or abandoned.
2. A workflow/test is run; record run ID, branch/commit, result and what the test actually proves.
3. A feature is deployed or a real media/upload cycle is completed; record independent evidence and limits.
4. Credentials, scopes, provider limits, hosting, storage, scheduler, publishing visibility or budget assumptions change.
5. A failure, regression, conflict or security/rights issue is found.

For every entry record: date/time (Asia/Kolkata), PR/commit/run/deployment link, branch, status, evidence, limitations, next action and whether an earlier test can be skipped. Keep claims separated into **merged code**, **passed test**, **deployed**, **real production result**, and **user-reported**.

Before starting work, read this audit and the Quick Control Tower. Do not repeat a passed test unless relevant code/configuration changed or the failure requires diagnosis. Do not mark a feature complete from a green CI run alone.

## 6. Change log
- 2026-11-18: First consolidated review of merged PRs #1–#10, including each PR's actual scope and explicit non-achievements.
- 2026-11-18: Added verified Actions evidence and a trigger-based maintenance protocol to prevent duplicate work and inflated completion claims.
