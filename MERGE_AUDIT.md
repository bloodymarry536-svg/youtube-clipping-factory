# GTA NEXT 6 — Merge & Achievement Audit

_Last verified: 2026-11-21 (Asia/Kolkata)_  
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
| [#17](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/17) | Rights-gated local intake, basic FFmpeg renderer, gated YouTube Data API publisher, and Cloudflare D1 metadata Worker foundation | Added allowlisted operator-supplied media intake with six rights attestations, SHA-256/ffprobe validation, local SQLite records, basic 9:16 H.264/AAC rendering, review manifests, YouTube OAuth/publisher modules with channel/visibility readback and local duplicate/daily ledger, plus a metadata-only Cloudflare Worker/D1 API and tests. 29 files changed; merged to main. | Does not independently verify legal rights; no automatic YouTube source downloading, AI highlight selection, animated captions, cloud media storage/worker bridge, persistent scheduler, distributed quota ledger, live OAuth/channel authorization, deployment, or real YouTube upload. Public remains doubly gated and disabled by default. |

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
- PR #17 is merged and contains both local media/publisher code and a Cloudflare metadata Worker prototype; none of these components is deployed as an operating cloud service. PR #18 remains a draft creative-intelligence design, not an operating discovery/selection engine.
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


## 7. Fresh repository audit checkpoint — 2026-11-18 11:53 Asia/Kolkata

Re-queried GitHub's closed and open pull-request collections and the recent `main` commit history.

### Merge register reconciliation
- Confirmed the complete closed/merged PR set currently visible is **#1–#10**.
- Confirmed their merge order and merge commits against GitHub metadata: #1 `288ad24b81f6082628fc5cfcbf59dbe497c8b3c1`, #2 `7cdb6a748a58284f401fd6b308c36d5a8cf67f54`, #3 `7738e27ead7dfbe4b03b8621582314e544f5da25`, #4 `a0f61e9f90a9308db19f35ff280b731dfb02be4f`, #5 `2771592e49822f9daa74a1e0d67f20d6b4ec9134`, #6 `64087eb1e05cb2047f91ee345936e556f1b443c2`, #7 `260500f11f56409b645bea72b673e856d00ed00f`, #8 `8365378c6a3cdc5c8f54cb0500d44c841ca2eefc`, #9 `73704d770238c4ea88c215d142e9159d084cec2b`, #10 `f4d8743ca0e1a6b508887622540b7bc8f7513202`.
- No additional merged PR appeared in the current closed-PR result or recent main history. The existing PR-by-PR capability/limitation register above remains the baseline; do not recreate these ten workstreams.

### Current open-PR inventory (not merged)
- #11 resource-credit ledger foundation — open, non-draft; internal accounting only.
- #12 Windows 7 local dashboard experiment — open, draft; explicitly excluded from our cloud-only path.
- #13 reusable development-team framework — open, draft; documentation only.
- #14 durable project status / operating agreement — open, draft; documentation only.
- #15 automatic subtitle foundation — open, draft; branch CI passed previously; not on main.
- #16 authorised local-media rendering/captions — open, draft; stacked on #15; not on main and not cloud-worker production.
- #17 Cloudflare zero-cost control-plane test foundation — open, draft; not deployed.
- #18 GTA NEXT creative-intelligence engine design — open, draft; design only, not an operating discovery/selection engine.

### Audit conclusion
- **Merged into main:** PRs #1–#10 only.
- **Proven execution:** retain the separately listed Kaggle auth, Kaggle CPU dispatch/result-collection and main CI run evidence; each proves only its stated scope.
- **Not proven:** real authorised-media processing, cloud video rendering, channel OAuth authorization/token refresh, public publishing, unattended schedule/recovery, or five-Shorts/day throughput.
- **No rebuild instruction:** treat the merged #1–#10 inventory as existing repository assets. First inspect/reuse the actual code and tests; create new work only for a documented gap or failing test.
- **Next audit trigger:** repeat this reconciliation after every PR merge/closure, material PR update, workflow run, deployment, credential/provider change, or real upload. Otherwise check before each substantial work session and update only when state/evidence changed.


## 8. Live checkpoint — 2026-11-18

- Confirmed connected GTA NEXT channel via Metricool and vidIQ: `UCfCOU-kxYelUEfgMalbON_Q` / `@gta69next`.
- Metricool scheduled-post lookup for 2026-11-18 (Asia/Calcutta) returned zero posts. This is limited to Metricool; YouTube Studio's native schedule was not checked.
- Started a dedicated Google Cloud Console sign-in handoff in a separate GTA NEXT browser context. No project/client/token was created and no VKBot settings were accessed or changed.
- Reviewed PR #15/#16 metadata and diffs. PR #15 is 37 commits behind current main from its common base and currently reports non-mergeable; PR #16 is stacked on #15 and reports mergeable, but its implementation is local/operator-staged and marker-driven, not cloud/unattended automation. Neither PR was merged or modified.
- No tests rerun, no deployment, no billing, no media download, and no upload occurred during this checkpoint.
- Next: complete fresh Google sign-in, verify no-billing project creation/API enablement, choose stable zero-cost HTTPS callback, and prepare a safe integration branch only after full code review.


## 9. Publishing-provider decision — 2026-11-18

Owner direction: use the already-authorized Metricool service before creating a fresh GTA NEXT Google Cloud/OAuth project.

### Verified
- Metricool brand ID `8154582` is connected to GTA NEXT channel ID `UCfCOU-kxYelUEfgMalbON_Q` / `@gta69next`; timezone `Asia/Calcutta`.
- Scheduled-post query for 2026-11-18 through 2026-11-25 returned an empty list.
- Metricool MCP is available on any plan, including Free, and supports scheduling from a connected AI client.
- Metricool's official plan documentation lists Free at up to 20 posts/month. Its YouTube help page separately lists up to 10 posts per 24 hours on Free. The monthly cap is the binding constraint for five Shorts/day (about 150/month).
- Metricool API access for external scripts/workers is restricted to Advanced and Custom plans. The owner's ₹0 rule prohibits upgrading for this project.

### Not verified / limitations
- No evidence yet that the repository's independent worker can invoke the ChatGPT Metricool MCP connection. Do not conflate ChatGPT's connected MCP with a programmatic worker API token.
- No Metricool API token was retrieved or stored; no paid API access was requested.
- No post was created or published during this decision.
- No autonomous five-per-day publishing, monthly quota sufficiency, or real YouTube publication has been proven.

### Decision
- Pause/defer the fresh GTA NEXT Google Cloud/OAuth setup as the immediate publishing route. Keep VKBot project and credentials untouched.
- Retain Metricool MCP for owner-directed ChatGPT-side scheduling within the actual plan quota.
- Treat worker-to-publisher integration as blocked until a genuinely free, authorized, supported route is verified. Do not bypass plan limits, scrape credentials, reuse VKBot, or silently introduce paid tools.
- Keep the pipeline modular and continue source discovery, rights checks, clip production, validation, and test work independently of the publisher adapter.

### Official evidence
- https://help.metricool.com/plans-add-ons-and-api-access-explained-xux1u
- https://help.metricool.com/basic-guide-for-api-integration-r97af
- https://help.metricool.com/schedule-and-publish-on-youtube-gof0k
- https://help.metricool.com/mcp-limits-and-plan-requirements-h72jg


## 10. Latest owner preference reconciliation — 2026-11-18

- Latest owner direction is **PUBLIC** publishing, with a target of **five Shorts/day** and USA/Tier-1 audience priority. This supersedes older private-first language in draft PR #17/#18; those drafts remain unmerged and are not the current product setting.
- Public mode remains gated by documented reuse rights, channel identity, content validation, and a proven authorized publisher. Preference does not authorize unlicensed media or bypass policy checks.
- Metricool Free's up-to-10-per-24h YouTube publishing ceiling is separate from its 20-post/month Free plan allowance. The latter prevents five/day (~150/month) on Free. Metricool API requires Advanced/Custom; no paid upgrade allowed.
- No new code, PR merge, test, deployment, or upload was performed in this reconciliation. The pipeline remains incomplete; no claim of unattended five/day publishing is permitted.


## 11. Independent re-audit — 2026-11-18 (after PR #17 merge)

### Merge register and repository state
- Re-queried GitHub's live pull-request collections and main history. The currently merged PR set is **#1–#10 plus #17 (11 merged PRs total)**. PR #17 merge commit: `75631e433114306d33266a36b0bc1794064c7113`, merged 2026-11-18 11:29:47 UTC. Its head was `ac916e8d48134b1b6037dd6ccf0cf3836eea8cfd`; base was `992b16da20f22933844dea395a84030769b93e3f`.
- PR #17 changed 29 files. The earlier register's #1–#10 entries remain valid; this entry corrects the previously missing PR #17 row.
- Current open PRs: #11 (resource-credit ledger, non-draft), #12 (Windows 7 experiment, draft/excluded), #13 (reusable team framework, draft/docs), #14 (project status agreement, draft/docs), #15 (subtitle foundation, draft), #16 (guarded local rendering/captions, draft and stacked on #15), and #18 (creative-intelligence design, draft).
- Current GitHub Actions workflow inventory remains only `ci.yml`, `kaggle-connection-test.yml`, `kaggle-media-intake.yml`, and `kaggle-worker-smoke.yml`. There is no YouTube OAuth, publisher, or scheduled autopublish workflow.
- A separate `work/free-cloud-worker-integration` branch exists but has no PR. GitHub compare against main reports 5 commits ahead, 84 behind, and one changed file; do not treat it as merged or integrate it without a fresh diff review.

### PR #17 code and test evidence
- Verified from the merged file list and main-branch source: `app/media_intake.py`, `app/rendering.py`, `app/youtube_auth.py`, `app/youtube_publisher.py`, SQLite updates, documentation, and Cloudflare Worker/D1 metadata API code are present on main.
- Media intake accepts only an operator-provided allowlisted folder and manifest. It requires creator download/edit/reupload/monetize attestations plus separate commercial game-publisher and third-party-asset attestations; checks safe paths, file types/size, clip windows, ffprobe duration and SHA-256. These are operator attestations, not independent legal verification.
- The renderer creates basic center-cropped 9:16 H.264/AAC MP4 clips from operator-selected timestamps. It is not an AI highlight detector, smart subject tracker, animated-caption system, or cinematic editor.
- The direct YouTube publisher is code, not a connected live service. It checks manifest rights attestations, quality approval, source/clip hashes, expected channel ID, upload enablement, public global gate and per-clip public approval; it performs channel lookup and upload readback. Its duplicate/daily cap is a **local SQLite ledger**, not a shared/distributed lock.
- `app/youtube_auth.py` uses an InstalledAppFlow localhost callback and prints the refresh token to stdout. Do **not** run this in GitHub Actions or any log-capturing environment; first redesign token handoff/storage for the user's browser-only, cloud-hosted workflow. No actual refresh token/channel readback has been verified.
- The Python test directory contains 37 test functions across eight files. GitHub confirms the PR #17 CI pytest step passed on run [44295040827](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44295040827), and post-merge main CI passed on [44295207875](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44295207875). This proves the repository test suite passed, not live OAuth, deployment, or publishing.
- The separate Cloudflare Worker validation (TypeScript check and 19 local Worker tests) is recorded in the Quick Control Tower. It is not a deployment or a GitHub Actions YouTube workflow. The control tower also records six high-severity transitive development/test dependency findings; keep deployment blocked until resolved/reassessed.

### Google Cloud and secrets reconciliation
- The latest Quick Control Tower records a dedicated project `gta-next-6`, YouTube Data API v3 enabled, OAuth branding/consent configured, and the `youtube.upload` scope visible. These are **owner-recorded account milestones**; GitHub access cannot independently inspect Google Cloud Console.
- The detailed Project Control Tower still contains earlier statements that no fresh GTA NEXT project/API setup was verified. This is now a documentation conflict: the Quick Tower is newer, but no Google Cloud readback evidence is available here. Treat project creation/API enablement as owner-reported pending a safe console readback; do not touch VKBot project `focus-union-492316-g9`.
- Owner also reported adding YouTube-related GitHub secrets. Secret names and values are not readable through this connection. The four current repository workflows do not consume YouTube secrets, and the publisher reads runtime environment variables. Repository secrets alone therefore do not activate the publisher.
- Never expose secret values. Confirm only secret **names** in GitHub Settings if needed; do not paste tokens into chat. Do not run the current auth helper in Actions because it prints the refresh token.

### Current verified boundary and next work
- **Merged code:** PR #17 is on main.
- **Passed test:** PR #17 CI and post-merge main CI passed; 37 Python test functions exist in the main suite.
- **Local prototype:** rights-gated local intake/basic render/YouTube dry-run and metadata-only Cloudflare Worker exist.
- **Not proven:** real authorized GTA source intake, live OAuth refresh, channel identity readback, a real upload, public autopublish, deployed Cloudflare service, durable media storage, cloud worker bridge, scheduler, distributed recovery/ledger, or five Shorts/day.
- Do not repeat the successful PR #17 pytest suite or the 19-test Cloudflare local suite unless code/dependencies change or a failure requires diagnosis. Review and safely integrate #15/#16 only after resolving their stacked/stale branches; PR #16's mergeable status is relative to its #15 base, not approval to merge directly to main.


## 9. Repository cleanup — 2026-11-18

The following proposals were reviewed and closed without merging because they do not belong in the current GTA NEXT implementation:

| PR | Proposal | Cleanup decision | Reason |
|---|---|---|---|
| #11 | Customer resource-credit ledger / hybrid business model | Closed, not merged | GTA NEXT is the user's own channel automation; customer billing, packages and credits are postponed. |
| #12 | Windows 7 / Python 3.8 local dashboard | Closed, not merged | Conflicts with cloud-only/browser-only operation and depends on end-of-life OS/runtime. |
| #13 | Generic reusable development-team instruction library | Closed, not merged | Not product code for this repository; cross-project working instructions are maintained outside the GTA product. |
| #14 | Duplicate `PROJECT_STATUS.md` source-of-truth document | Closed, not merged | Duplicates the active GTA NEXT Control Tower and includes stale/conflicting assumptions. |

No files were deleted from `main` as part of this retirement because these proposals were never merged. Their branches remain as historical recovery points and are not production dependencies.

### Retained work — do not prune yet
- PR #15/#16: relevant subtitle/rendering capabilities; retain pending safe integration on current main.
- PR #18: creative-intelligence design is relevant future work, but its branch contains stale Cloudflare files and must be reconciled before any merge.
- Kaggle workflow/notebook foundations: retain; no replacement remote batch worker has been proven.
- Cloudflare metadata API: retain as an un-deployed prototype; no operational control-plane replacement exists.
- OBS/RTMP intake: retain as optional authorised live-source capability until a replacement or explicit retirement decision exists.
- Docker/Compose packaging: retain as developer/deployment artifacts for existing app components, not as a requirement for the user's laptop.

**Branch cleanup is separate:** do not delete branches simply because their PRs are closed. Check whether any open PR is stacked on them, preserve recovery points, and verify exact branch heads before pruning.


## 10. Control Tower evidence refresh — PR #20 (2026-11-18)

| PR | Scope | Merge decision | Result |
|---|---|---|---|
| #20 | Documentation-only update to `GTA_NEXT_CONTROL_TOWER.md` and `PROJECT_CONTROL_TOWER.md` | Squash-merged after full two-file patch review; no runtime code changes | Merged commit `a6013d66fd85cc00e68b543f019e3f8b649bc102` |

Evidence recorded:
- Corrected first public Short status and kept channel-level publication evidence distinct from proof of which backend uploaded it.
- Recorded read-only Metricool connection/analytics check and empty scheduled-post window; documented Free-plan 20-post/month limit.
- Added Kaggle native daily notebook scheduling as the leading no-extra-infrastructure scheduler candidate, with Kaggle Secrets and one-time UI configuration.
- Corrected YouTube Data API quota notes using current official documentation: `videos.insert` has a separate 100-calls/day bucket, making five/day quota-plausible pending actual project quota readback.
- Reaffirmed zero qualifying GTA footage sources, no real direct API OAuth/upload proof, no live Kaggle renderer/uploader, no daily schedule and no public autopublish activation.

Validation:
- Compare showed the documentation branch was 7 commits ahead and 0 behind main.
- Reviewed the full two-file patch; documentation-only, so no code test rerun was required.
- No workflow dispatch, secret read, OAuth flow, cloud resource, billing change, scheduled post, media upload or publishing setting change occurred.


## 12. Live PR and beta requirements reconciliation — 2026-11-21

The current beta rule for link intake is explicit: arbitrary YouTube/Twitch URLs may be accepted for preview, but a URL alone does not authorise capture, clipping or republishing. Eligible media remains owner-created, creator-authorised, appropriately licensed or otherwise supported by a documented lawful basis for the intended use. This supersedes the 2026-11-19 D1 no-check proposal in the older TARGET history.

Live open PR inventory at this checkpoint: #28, #27, #24, #23, #22, #21, #18, #16 and #15. PR #28 CI passed on head `847201a10e2f72f76af03c89ec54ef0b41810faa` (run [44679370307](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44679370307)); it is a text-only B6 generator, not a publisher, and its temporary push and secret-check workflows must be removed before merge. #24 reports a dirty merge state. #27 is documentation-only but its D1 text requires reconciliation. #15/#16 are legacy caption branches; #21 is the current integrated caption candidate. #22's D1 adapter is not provisioned or connected. #23 is a draft renderer base for #28. #18 is design-only.

No PR was merged, closed, approved or modified in this audit. No workflow was dispatched, no OAuth secret was read, and no cloud resource or billing setting was changed. See `GTA_NEXT_CONTROL_TOWER.md` for the current review matrix and build order.

## 13. PR history #31–#64 and open PR matrix — 2026-11-30

Read live from the GitHub API on 2026-11-30. All listed PRs target `main` unless noted. Earlier rows (#28, #30, #32) were stacked/docs PRs: #28 merged into `feature/gta-next-creative-renderer` (not `main`); #30 and #32 are docs.

| PR | Title | State |
|---|---|---|
| #31 | Support unlisted YouTube test uploads | Merged 2026-11-28 |
| #32 | docs: status for reworked PR #28 (news lane) and locked streamer lane | Merged 2026-11-28 |
| #33 | Integrate GTA news, vertical renderer, and reviewed unlisted publishing | Merged 2026-11-28 |
| #34 | Automate daily GTA NEXT Shorts publishing | Merged 2026-11-28 |
| #35 | Upgrade GTA NEXT Shorts to cinematic Vice City style | Merged 2026-11-28 |
| #36 | Wire GTA NEXT news Shorts through cinematic Vice City renderer | Merged 2026-11-28 |
| #37 | Wire niche Shorts into shared Vice City cinematic renderer | open |
| #38 | Keep headline-only Google News stories and add optional AI Vice City visuals | Merged 2026-11-28 |
| #39 | Prevent GTA NEXT candidate starvation and upgrade Shorts hooks | Merged 2026-11-28 |
| #40 | Add seeded CPU-only Phonk audio engine for Shorts | Merged 2026-11-28 |
| #41 | Add high-retention visuals, YouTube niche radar, and peak slot | Merged 2026-11-28 |
| #42 | Build multi-agent GTA viral Shorts factory | Merged 2026-11-28 |
| #43 | Add FLUX photorealistic story frames and cinematic grading | Merged 2026-11-28 |
| #44 | Build 8-episode Vice City drama and auto-playlist engine | Merged 2026-11-28 |
| #45 | Add Tier-1 YouTube Shorts SEO and multi-playlist routing | Merged 2026-11-28 |
| #46 | Handle upload-only YouTube OAuth tokens safely | Merged 2026-11-28 |
| #47 | Fix GTA Shorts captions, storytelling, voice and music | Merged 2026-11-29 |
| #48 | Upgrade niche-daily factual scripts and CTA outro | Merged 2026-11-29 |
| #49 | Add GTA creator and streamer stories to niche-daily | Merged 2026-11-29 |
| #50 | Upgrade GTA Shorts with viral hooks and seamless four-beat loops | Merged 2026-11-29 |
| #51 | Fix niche-daily Gemini 404 and optional CTA failures | Merged 2026-11-29 |
| #52 | Build free-tier 1080p60 Shorts Studio with quota failover | Merged 2026-11-29 |
| #53 | Enable public niche autopilot and story-first Shorts | Merged 2026-11-29 |
| #54 | Add fresh Pollinations visuals and audible dark-trap sound design | Merged 2026-11-29 |
| #55 | Add automatic safety checkpoints and weekly ₹0 repo scout | Merged 2026-11-29 |
| #56 | Replace procedural audio with FluidSynth studio MIDI and CC0 SFX | Merged 2026-11-29 |
| #57 | Add modular Shorts recipe router and five-archetype gamer storyteller | Merged 2026-11-29 |
| #58 | Fix GTA Shorts narration gate and Edge Neural prosody | Merged 2026-11-29 |
| #59 | Fix Edge TTS plain-text synthesis and Kokoro fallback | Merged 2026-11-29 |
| #60 | Bound niche-daily rendering and upgrade story pacing + contextual SFX | Merged 2026-11-29 |
| #61 | Fix publisher duration gate and niche-daily scorecard syntax | Merged 2026-11-29 |
| #62 | Steady music bed, dramatic fallback stories, and Gemini scorecard | Merged 2026-11-29 |
| #63 | Add daily 4-in 4-out silent B-roll studio | Merged 2026-11-29 |
| #64 | Upgrade GTA Shorts writer to casino four-beat retention | Merged 2026-11-29 |

Open PRs: #21, #22, #23, #24 (all conflicting with `main`) and #37. Recommendations are in the Control Tower 2026-11-30 checkpoint. Nothing was closed or merged by this audit.

Anti-rebuild notes: the cinematic renderer, niche pipeline, voice/captions/music, provider routing, season/playlist engine, SEO limits, trend learner, publisher adapter and B-roll studio already exist in `main`. Do not rebuild them from PRs #21–#24 or #37.


## 14. Merged engineering changes #65–#80 — 2026-12-01

Verified against the live GitHub pull-request records. This section records changes that actually merged to `main`; it does not treat open, closed-unmerged, or proposed work as shipped.

| PR | Merged change | Recorded outcome |
|---|---|---|
| #65 | Pro Retention Editor | Four-beat punch zooms, short xfade transitions, chapter pills, revised music/SFX mix and 70/30 fresh-FLUX/rights-cleared-Veo visual weighting. |
| #66 | Documentation sync | Reconciled status, risks and PR inventory against main through #64. |
| #67 | Gemini fallback and run sizing | Updated Gemini model fallback, one Short per run and three scheduled windows/day; cleaner fallback phrasing. |
| #68 | Narration calibration | Made Edge TTS rate follow calibration and retimed near-boundary narration rather than repeatedly rejecting it. |
| #69 | Gamer scriptwriter and original music | Added the four-beat GTA gamer-psychology script structure, OpenRouter fallback/provider labels, and seeded original MIDI styles. |
| #70 | Schedule test windows and music slicing | Added temporary 07/08/09 UTC schedule windows and random music start-offset slicing. The PR explicitly notes the owner must add `assets/music/RIGHTS_CONFIRMED.txt` before owner-supplied tracks are eligible. |
| #71 | Emotional narration and production telemetry | Added emotion-specific narration, post-edit word-caption alignment, 16 FLUX frames, 70/30 visual allocation checks and production telemetry; music bed changed to -6 dB with the existing outro swell/mastering path. |
| #72 | Music rotation, fast hooks and learning | Added a persistent ten-track no-repeat cycle, 8–11-word fast hooks, twelve fallback story structures and consumer-learning analytics. |
| #73 | Render fallback and persistent state | Added procedural Vice City visual fallback during FLUX outages and persistence for the learning-state JSON files. |
| #74 | faster-whisper/PyAV crash fix | Decode WAV through FFmpeg to mono 16 kHz float32 and pass the array to faster-whisper; pin `av>=12.0.0`. |
| #75 | Image/script quality gates | Reject low-quality/duplicate imagery and fragmentary scripts; add Gemini → OpenRouter → Pollinations text failover and fail-closed script/video checks before publishing. |
| #76 | Creator story formats and prosody | Added five rotating creator-story formats and more natural Edge-TTS beat prosody with a 450 ms pre-reveal pause. |
| #77 | B-roll validation and Gemini 3.1 | Probe B-roll MP4 streams/duration/pixel format, replace invalid footage with procedural frames, log FFmpeg failure details, cap render attempts/time and update Gemini defaults. |
| #78 | Cinematic render recovery | Log FFmpeg stderr before the command, add procedural MP4 fallback through the standard renderer, and discover available Gemini models dynamically. |
| #80 | Run #96 visual, script and publishing fixes | Replace flat fallback plates with five distinct Pillow-painted Vice City scenes and Ken Burns motion; add decoded-video visual-complexity gates; generate complete offline fallback sentences; make workflow learning lookup tolerate missing `items`; use public YouTube oEmbed verification when upload-only OAuth blocks `videos.list`. |

PR #79 does not appear in the merged-PR inventory and is intentionally not listed as shipped.

**PR #80 evidence:** [PR #80](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/80), merge commit `98e24a0739bc991a1eee6d35d6cb133fcf485f6e`. The repository reported full CI green before merge (315 passed, 1 warning, plus workflow/Python validation and CLI smoke checks).

**Important boundaries:** these merges prove code is on main, not that every production dependency or external permission is configured. In particular, rights-cleared footage/music, real OAuth/channel readback, successful public verification on a live run, schedule reliability, durable state and the three-Shorts/day streamer lane must remain separately evidenced.
