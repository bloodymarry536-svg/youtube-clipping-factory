# GTA NEXT 6 — Quick Control Tower

_Last checked: 2026-11-18 (Asia/Kolkata)_  
_Main project: `bloodymarry536-svg/youtube-clipping-factory` · branch: `main`_

This is the short, day-to-day dashboard. The detailed evidence and historical audit remain in [PROJECT_CONTROL_TOWER.md](PROJECT_CONTROL_TOWER.md) and the dedicated [MERGE_AUDIT.md](MERGE_AUDIT.md). Update these records whenever a PR, test, deployment, permission, provider, budget or publishing status changes. Never repeat a passed test without a relevant code/configuration change or failure.

## 1. Our goal

Build a **₹0, cloud-run, fully automated GTA NEXT 6 Shorts operation** that:

- Targets the **USA / Tier-1 audience**.
- Produces and publishes **5 Shorts per day**, with no daily manual intervention.
- Uses GTA 5 / GTA Online first, with genuinely authorised footage and separately checked third-party rights.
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

### User-reported milestone (not independently read back)

- One Short was uploaded automatically and successfully.
- The user reported that upload as **Private**. This proves one upload milestone only; it does not prove Public publishing, recurring automation or five Shorts/day.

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

**Foundation and several component tests are complete. The automated production system is not yet operational.** The biggest real gaps are persistent cloud orchestration/storage, tested authorised-media intake, integrated remote video processing, channel OAuth, verified Public upload, unattended scheduling/recovery and proven five-Shorts-per-day capacity.

### Next action

Inspect and review open PRs **#15 and #16 together** (they are stacked), then decide the safe integration path. In parallel, inspect the existing Cloudflare PR #17 and provider notes before selecting the zero-cost persistent control plane. Do not ask the user to rerun Kaggle connection or CPU smoke tests.

---

**Detailed source of truth and historical evidence:** [PROJECT_CONTROL_TOWER.md](PROJECT_CONTROL_TOWER.md).  
**Merged-work register and anti-rebuild audit:** [MERGE_AUDIT.md](MERGE_AUDIT.md).  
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

## PR #17 control-plane validation checkpoint — 2026-11-18

### Completed

- Brought PR #17's branch up to date with current `main` without rewriting its history.
- Reviewed the Cloudflare Worker/D1 draft and the existing free-provider constraints before choosing any hosting or storage. The Worker remains metadata-only and is not a deployed or complete persistent control plane.
- Fixed the local Worker test binding types and D1 test setup; made request JSON handling type-safe and duplicate detection specific so unrelated database errors are not mislabeled as duplicates.
- Local `npm run typecheck` passed and `npm test` passed all 19 tests, including malformed JSON, duplicates, and database failure behavior.
- Updated the Cloudflare proposal to reflect Public as the current preference while preserving explicit safety gates. No Cloudflare resources, deployment, billing, media transfer, or GitHub Actions run occurred.
- `npm audit` reported six high-severity transitive development/test dependency findings, including `picomatch` ReDoS. The current Cloudflare Vitest plugin requires Vitest 4+, and no compatible npm audit fix was available during this check. Treat this as a deployment blocker and recheck upstream packages.

### What to skip

- Do not repeat the Cloudflare typecheck or 19-test suite unless code/dependencies change or a failure needs diagnosis.
- Do not repeat Kaggle connection test #4, Kaggle CPU worker smoke test #1, main CI #126, or the prior PR #15/#16 branch CI without a relevant change or failure.
- Do not create a Cloudflare D1 database, Worker, route, domain, or other remote resource until the exact step is approved after cost/billing implications are verified.
- Do not treat the Cloudflare draft as persistent orchestration, media storage, a scheduler, a Kaggle/local worker bridge, or a publishing service. Do not rebuild foundations already listed for merged PRs #1–#10.

### Next priorities

1. Resolve or obtain an upstream fix for the six high-severity test-tool dependency findings; keep deployment blocked until then.
2. Compare the actual free-host, persistent-storage, and scheduler options against current account limits, and specify a secure control-plane-to-worker handoff. No billing/card action.
3. Extend the metadata API only for defined orchestration needs (durable state transitions, idempotent retries, leases/recovery and auditability); do not add a browser token dashboard.
4. Review PRs #15 and #16 together for a safe integration path, preserving their local/operator-staged limitations and avoiding redundant CI runs.
5. Continue toward a private authorized-media intake/processing proof; leave Public autopublishing disabled until rights, OAuth/channel identity, quality, duplicate, quota and recovery safeguards pass.

**Current status:** local Cloudflare validation is complete, but Priority #1 (a verified persistent zero-cost cloud control plane) is not complete. The Worker/D1 code is still a draft, and there is no deployed service or proof of persistent orchestration.
