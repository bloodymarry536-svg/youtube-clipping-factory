# GTA NEXT 6 — Quick Control Tower

_Last checked: 2026-11-18 18:10 Asia/Kolkata (Asia/Kolkata)
_Main project: `bloodymarry536-svg/youtube-clipping-factory` · branch: `main`_

This is the short, day-to-day dashboard. The detailed evidence and historical audit remain in [PROJECT_CONTROL_TOWER.md](PROJECT_CONTROL_TOWER.md) and the dedicated [MERGE_AUDIT.md](MERGE_AUDIT.md). Update these records whenever a PR, test, deployment, permission, provider, budget or publishing status changes. Never repeat a passed test without a relevant code/configuration change or failure.

## 1. Our goal

Build a **₹0, cloud-run, fully automated GTA NEXT 6 Shorts operation** that:

- Targets the **USA / Tier-1 audience**.
- Produces and publishes **5 Shorts per day**, with no daily manual intervention.
- Uses GTA 5 / GTA Online first, with genuinely authorised footage and separately checked third-party rights.
- Creates high-quality, cinematic, original edits with strong hooks, captions, audio and metadata.
- Publishes **every upload as Public**. This is a fixed system rule; there is no per-upload public approval step. Live uploading itself stays disabled until rights, quality, OAuth, duplicate, quota and recovery safeguards are proven.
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
8. **Enable live publishing** only after the safeguards and end-to-end tests above pass; every upload must use Public visibility.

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
- Do not enable live uploads until the end-to-end safeguards and tests pass. When enabled, every upload must be Public.

### Current honest status

**Foundation and several component tests are complete. The automated production system is not yet operational.** PR #17 now contains a local allowlist → render → YouTube dry-run path and a gated direct API adapter. The biggest real gaps are persistent cloud orchestration/storage, OAuth/channel authorization, a live end-to-end upload, unattended scheduling/recovery and proven five-Shorts-per-day capacity.

### Latest implementation checkpoint — local pipeline on PR #17

- Added an explicit `intake/allowlist.json` source allowlist and manifest validation for creator reuse, separate commercial game-publisher rights, and third-party asset clearance. Intake rejects unsafe paths/symlinks, unsupported/oversized media, invalid clip windows, and changed source bytes. This records operator attestations; it does not independently verify legal rights.
- Added local/mounted-folder ingestion, SQLite rights/media records, FFmpeg 9:16 H.264/AAC rendering, a review manifest, and an end-to-end generated-sample test. Jobs stop in `review`; rendering does not upload.
- Added an opt-in direct YouTube Data API v3 adapter to replace Metricool for API publishing. It requires `youtube.upload` and `youtube.readonly` OAuth scopes, a configured expected channel ID, a per-clip quality approval, and explicit upload enablement. All uploads are Public by fixed policy; no separate public-approval gate exists. The uploader checks channel identity and reads back visibility/processing; it has not been run with real credentials.
- Added a local upload ledger that caps at five/day and prevents duplicate retries. It is not shared across ephemeral runners. Interrupted attempts stay pending and require manual reconciliation.
- Added `.env.example` values with no credentials, FFmpeg CI installation, intake/publisher documentation, and README status corrections.
- Validation: `python -m pytest -q` — **37 passed** (including a synthetic 35-second source rendered to a 30-second 9:16 clip and passed through publisher dry-run). One existing Starlette/httpx deprecation warning remains. No real YouTube upload, OAuth, deployment, remote media transfer, or scheduled run was performed.

### Zero-cost architecture decision and blockers

- **Local processing/rendering:** works with the user's own machine and local/mounted folder, but is not cloud-independent and is not a reliable 24/7 scheduler.
- **Best-effort cloud candidate:** scheduled GitHub Actions + persistent object storage such as Cloudflare R2 + direct YouTube Data API v3. This is *not guaranteed zero-cost*: private-repository Actions minutes can be billed after included usage, and storage can charge beyond free allowances. No schedule, bucket, cloud credential, or distributed ledger has been created. Therefore the project cannot honestly meet the strict “never incurs spending” goal on this architecture without verified account-level limits and explicit acceptance of residual overage risk.
- **YouTube API:** the direct API is a plausible replacement for Metricool for five inserts/day, but quota alone does not provide authorization, rights, reliable scheduling, storage, retries, or five/day throughput. OAuth verification/channel authorization and account quota remain untested. No API credentials have been added.
- **Required exact environment values for later OAuth setup:** `YOUTUBE_OAUTH_CLIENT_ID`, `YOUTUBE_OAUTH_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN`, `YOUTUBE_EXPECTED_CHANNEL_ID`. The first three are sensitive credentials; the channel ID is configuration. Do not add them until the intended GTA NEXT channel and OAuth client are confirmed.
- **Safety flags/configuration:** keep `YOUTUBE_UPLOAD_ENABLED=false`, `YOUTUBE_DEFAULT_VISIBILITY=public`, and `YOUTUBE_DAILY_UPLOAD_LIMIT=5`. Visibility is fixed to Public; live uploads remain disabled pending the other safeguards.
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
4. Create/authorize the Desktop OAuth client for the intended channel; verify token refresh and channel read-back, then do a controlled Public upload with real cleared content.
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
- The publishing policy is fixed: every upload is Public. Live uploads stay disabled until rights, channel identity, quality, duplicate, quota, and recovery safeguards pass. Metricool Free's monthly allowance does not support five posts/day.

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


## Standalone creative renderer — 2026-11-18

- Copilot reported it could not edit/run code in its environment; no Copilot renderer changes were made.
- ChatGPT created isolated branch `feature/gta-next-creative-renderer` from main and added a standalone JSON-scene-to-MP4 renderer.
- Files: `app/creative_renderer.py`, `tests/test_creative_renderer.py`, `docs/CREATIVE_RENDERER.md`, `scenes/sample_gta_next.json`.
- Renderer uses FFmpeg-generated color backgrounds, text overlays, accent bars, scene fades and optional operator-supplied audio only when `audio_authorized=true`. No external media, game footage, logos, music, paid API or extra Python dependency.
- Output defaults to 1080x1920 / 30 fps; scene duration is validated and total runtime capped at 60 seconds. Test fixture is reduced to 180x320 for speed.
- Renderer is standalone: it does not modify the authorised-media pipeline, uploader, OAuth, secrets, scheduler, or rights attestations. It does not approve quality or publish.
- Validation: GitHub Actions CI run [#198](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44364978659) completed successfully on commit `147cddac4051c845db5c017efdc892cb875a0e1d`. The FFmpeg install step and full `python -m pytest -q` step both passed, including the renderer test suite's MP4 render check. This is hosted CI evidence for the branch, not a merge, production deployment, or publishing proof.
- The earlier FFmpeg segmentation fault was resolved by simplifying the render filter graph to stable drawbox/drawtext/fade operations. Cinematic motion/glitch/grain effects are intentionally deferred until they can be reintroduced and tested incrementally.
- PR #23 remains Draft/open/unmerged. No upload, OAuth, secrets access, deployment, scheduler activation, or Public publishing occurred.


## Renderer HUD increment — 2026-11-18

- Added static neon HUD framing to `app/creative_renderer.py`: side rails, corner markers and a per-scene `TRANSMISSION // NN` label. This is deliberately built only from simple `drawbox` and `drawtext` primitives; no temporal expressions, zoompan, noise or glitch filters were introduced.
- First hosted run [#44366942861](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44366942861) failed in the real MP4 render test (47 passed, 1 failed). Diagnosis: the new drawtext label used `iw/ih`, which are not valid drawtext coordinate variables.
- Corrected label coordinates to drawtext's `w/h` variables in commit `ab96c5ab75ba3dbf0b347eeb9cd0ab8b230ede17`. Independently rendered a 180x320 MP4 with the corrected filter chain and verified dimensions using ffprobe.
- Corrected hosted CI [#44367251615](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44367251615) completed successfully on `ab96c5ab75ba3dbf0b347eeb9cd0ab8b230ede17`; FFmpeg install, dependency install and full pytest suite passed, including playable MP4 render and ffprobe dimension check.
- This verifies the HUD increment only. It does not yet add animated motion/glitch/grain, connect the renderer to the caption/media pipeline, approve content quality, or enable upload/publishing.
- PR #23 remains Draft/open/unmerged. No OAuth, secrets, deployment, scheduler, upload or public autopublishing action occurred.

## Public-only policy + renderer verification — 2026-11-19

- User's permanent publishing instruction: **every GTA NEXT upload must be Public**. No Private uploads and no per-upload public-approval prompt.
- Enforced in `app/youtube_publisher.py`: visibility must resolve to `public`; a Private setting is rejected. Default in `app/config.py` and `.env.example` is Public.
- Removed the extra `YOUTUBE_PUBLIC_AUTOPUBLISH_ENABLED` configuration gate and `public_publish_approved` per-clip manifest field. Existing rights attestations, channel identity, quality approval, duplicate/quota checks and upload enablement remain separate safeguards.
- Updated publisher tests, README, authorised-media documentation and this Control Tower to reflect Public-only behavior.
- A stale test fixture still set visibility to Private and caused one test failure (47 passed, 1 failed). Fixed in commit `c5061eea6154e0085f6bf9e142138cf3c4005486`.
- **Verified green:** hosted CI [run #44370553097](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44370553097) on `c5061eea6154e0085f6bf9e142138cf3c4005486`; FFmpeg install, dependency install and full pytest suite all passed.
- PR #23 remains Draft/open/unmerged. `YOUTUBE_UPLOAD_ENABLED` remains false; this is not live-publishing activation. No upload, OAuth, secret access, deployment, scheduler activation, billing change or merge occurred.
- Next: continue renderer integration and assess the already-existing caption/pipeline work without waiting idle. Keep Public-only policy intact. No public upload until rights-cleared source and end-to-end safeguards are genuinely verified.

## Upload-ledger quota review — 2026-11-19

- Reviewed PR #22's Cloudflare D1 reservation adapter and found a numeric-type defect in its five-per-day predicate: `daily_limit` was JSON-encoded as a string, while the SQL comparison requires an integer binding. SQLite comparison semantics confirm a text-bound limit can make the `< ?` predicate true regardless of the intended numeric cap.
- Fixed `app/d1_upload_ledger.py` to retain a numeric parameter and broadened the internal parameter annotation to accept JSON-compatible values. Added a regression assertion that the ninth D1 parameter is integer `5`, not text.
- Commits on `feature/durable-upload-ledger`: `d3ac0b67dea5f607ee05b831ccbcd031dbd9314b` (fix) and `eefe2fb4101d85799be4a2cc2acab0e506e2b201` (regression test). PR #22 remains open; no merge, D1 provisioning, token creation, or deployment.
- The previous green PR #22 CI run `44353220493` tested the earlier head `7fed6147d9ead735d3a5c22aaaf464f5f5374f64`, not this fix. No CI run for the new head was visible at this checkpoint; do not claim the new code passes until a fresh run completes.
- The D1 adapter remains an unconnected prototype. Do not rely on it for production quota enforcement until fresh CI and account-level zero-cost constraints are verified.
- **Fresh verification passed:** hosted CI [run #44371471679](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44371471679) on code/test commit `eefe2fb4101d85799be4a2cc2acab0e506e2b201`; `python -m pytest -q` reports **45 passed, 1 existing Starlette/httpx deprecation warning**. A later Control Tower-only commit records this result; runtime code is unchanged after the tested commit.
- **Rights-policy recheck (2026-11-19):** Rockstar's official general fan-content policy describes non-commercial use and says licensing requests are case-by-case; YouTube says game monetisation depends on publisher commercial-use rights. Creator-only CC/permission does not clear Rockstar's underlying game IP. Monetised GTA footage stays blocked pending written commercial clearance and separate audio/creator permissions. Qualified footage remains 0. Sources: https://support.rockstargames.com/articles/7bNaeoMFTV0iUDGhStTXvz/policy-on-posting-copyrighted-rockstar-games-material ; https://support.google.com/youtube/answer/138161?hl=en

## Cinematic renderer motion increment — 2026-11-19

- Added a short moving neon accent sweep to each scene using a time-based FFmpeg `drawbox` expression. It complements the existing scene-impact flash, HUD rails/corner brackets, transmission label, bold typography and fades.
- Kept the filter graph conservative: no zoompan, noise, vignette or complex temporal filter chains. Locally validated the drawbox expression with FFmpeg 7.1.5 and ffprobe; hosted render test then passed.
- **Verified:** CI [run #44372293338](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44372293338) on renderer code commit `c0a345e6e935e3d9a3e1e3f6c98b42350f9d1fec`; **48 passed, 1 existing warning**. The MP4 render/ffprobe test passed.
- This is still a standalone original-motion-graphics renderer, not GTA gameplay, not yet connected to the caption/media pipeline, and not a complete cinematic edit suite. No audio, game assets, gameplay, upload, OAuth, schedule, deployment or billing action occurred.
- PR #23 remains Draft/open/unmerged. Rights-cleared GTA footage count remains 0; monetised gameplay remains blocked pending documented commercial rights.

## GTA VI launch-day content pivot — 2026-11-19

- Rockstar's official GTA VI site currently lists **November 19, 2026** as the release date and PS5 / Xbox Series X|S as the listed platforms. Associated official Newswire announcement confirms the date. This is launch day; retire stale pre-launch countdown copy such as “2 days left.”
- Content direction should pivot to original launch-day explainers, platform/availability facts, spoiler-safe setting/character context, and clearly labelled commentary using original motion graphics and narration. Cite the official source in descriptions; do not download/re-upload the launch trailer or official artwork as a substitute for licensed assets.
- **Rights gate unchanged:** Rockstar's general fan-content policy is non-commercial; today's release does not grant blanket monetisation rights for gameplay. No GTA gameplay may enter the monetised pipeline without documented commercial clearance for the underlying game content, creator/recording rights and third-party audio/assets.
- Official sources: https://www.rockstargames.com/VI ; https://www.rockstargames.com/newswire/article/ak3ak31a49a221/grand-theft-auto-vi-is-now-set-to-launch-november-19-2026
- This is a content-planning pivot only. No footage downloaded, media rendered, video uploaded, OAuth used, scheduler enabled, or spend incurred.

## Shared-ledger integration dependency — 2026-11-19

- PR #22 (`feature/durable-upload-ledger`) now contains the D1-backed publisher integration and fails closed when shared D1 credentials are absent; its latest publisher CI passed 46 tests. This implementation is branch-only, D1 is not provisioned, and live uploads remain disabled.
- This branch does **not** yet contain PR #22's publisher/ledger integration. Do not merge or activate this branch as a live publisher by itself; integrate/rebase the verified PR #22 ledger work first, then rerun the combined suite.
- No D1 resources, tokens, OAuth, uploads, deployments, schedules or billing changes occurred.
