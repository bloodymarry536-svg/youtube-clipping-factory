# Project Status — Source of Truth

Last reviewed: 2026-11-17
Repository: bloodymarry536-svg/youtube-clipping-factory

This is the live project record, not a historical dump. Keep only current decisions and active work in the main sections. When a plan is changed, remove it from active tasks and record the replacement decision briefly in Change Log. Do not keep abandoned ideas as upcoming tasks.

## Operating agreement
- ChatGPT is the central technical lead and orchestrator across the user's projects.
- Before asking about existing accounts, integrations, decisions, or completed work, check ChatGPT context, this file, relevant repository documentation, and connected tools.
- Do not ask the user to repeat information already available.
- After every meaningful action or milestone, update this file in the same work session: completed work, current statuses, changed decisions, removed/ditched plans, and next tasks.
- At the start of a new work session, read this file and verify relevant live state before proceeding.
- Distinguish user-reported, configured, verified, implemented, tested, and deployed. Never promote a status without evidence.
- Keep explanations plain and progress reports honest.
- Strict ₹0 unexpected-spending rule: no paid APIs, hosting, compute, storage, upgrades, card billing, auto top-ups, paid fallbacks, or credit-consuming actions without explicit approval.
- Do not add or enable billing/payment methods to access trials or free tiers without explicit approval.
- If free capacity is exhausted, pause safely; never silently switch to paid services.
- Public deployment, account/data permissions, publishing, destructive or irreversible actions, and consequential external actions require explicit approval.
- YouTube uploads default to Private. Public publishing requires manual approval of the exact content.
- Use only media the user/creator is authorised to download, edit, re-upload, and monetise. A URL or manifest declaration alone does not prove rights.
- Never store API tokens, passwords, publishing keys, or other secret values in this file, issues, PR descriptions, or chat summaries.

## User environment and constraints
- Laptop: Intel i3-3110M 2.40 GHz, 4 GB RAM (about 2.89 GB usable), Windows 7 Ultimate SP1, 32-bit.
- Laptop role: lightweight browser/control panel; avoid heavy local AI/video workloads.
- Python is not installed on the laptop.
- User has limited mobile data; avoid large downloads/uploads.
- Hard budget: ₹0 unexpected spending.

## Product direction — current
- User selected **hybrid cloud development**: keep the laptop lightweight and seek genuinely zero-cost hosting.
- First product priority: user's own private admin dashboard and authorised clipping workflow.
- Long-term core should be modular and reusable across YouTube, Instagram, Facebook, TikTok and other platforms, with platform-specific adapters and permissions.
- Payments, packages, credits, customer onboarding and public multi-user product are postponed until the user's own system works.
- No assumption that any platform permits automated download/re-upload; check platform terms and rights.

## Connected services and integration status
| Service | Current recorded status | Required verification |
|---|---|---|
| GitHub | Connected and used for repository work | Check repository, branches, PRs and CI live before action |
| Cloudflare | User confirms account/setup was successfully connected. GitHub secret names CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID were previously visible in a repository secrets screenshot | Do not ask user to reconnect. Inspect existing connected access first. Secret values are never stored here. Verify access, token scope, billing controls and harmless read-only API access before relying on it |
| Kaggle | Kaggle workflow/notebook foundations exist in repo | User dataset and actual media-intake run not confirmed |
| vidIQ | Connected; two YouTube channels previously returned as active/canPublish | Historical allowance was 150 renewable credits. Do not spend credits without explicit approval |
| Metricool | Connected; an earlier brand settings response said no social network was connected to the brand | Re-check live when needed; do not assume disconnected |
| Hugging Face | Considered as open-model source | No connected integration or validated free compute recorded |

## YouTube channels previously returned by vidIQ
- 10 NUMBRI MEMES — channel ID UCBaVa5HQG95Q6YEkhO7vjAQ.
- Cartoon kidsINDIA — channel ID UC3pPER40SBVsyhza86MoZZQ.
- Subscriber/view counts previously retrieved are historical and should not be used as current analytics.
- User has not selected the first channel for an audit.
- Do not run a credit-consuming vidIQ audit or generation without explicit approval.

## Current application architecture and capability
Implemented foundations in repository:
- FastAPI application/dashboard.
- SQLite persistent job queue and job deduplication.
- Worker job-claiming foundation and activity markers.
- Rights-clearance gates.
- Single Basic Auth account; private admin use is current scope.
- Kaggle media-intake foundation; requires a user-provided authorised dataset and manifest.
- YouTube URL/live-session identification and OBS RTMP receiver foundations.

Not yet a complete working pipeline:
- End-to-end authorised media ingestion.
- Transcription, clipping/editing, rendering, captioning and output generation.
- Fully integrated and tested platform adapters.
- Persistent production worker and reliable hosting.
- Verified deployment of the dashboard or worker.

## Current hosting architecture investigation
Target design to evaluate, not deployed:
- Cloudflare Pages: browser dashboard.
- Cloudflare Workers: lightweight API/orchestration.
- Cloudflare D1: job metadata and durable queue state.
- Cloudflare R2: optional media storage only after verifying free limits and billing safeguards.
- Kaggle or other genuinely free batch compute: experiments and authorised batch jobs only, never assumed to be an always-on worker.
- Open-source models where licence, runtime, hardware and compute availability permit.

Constraints:
- Existing FastAPI + SQLite + long-running worker cannot simply be placed on static hosting or assumed to run unchanged on Workers.
- Cloudflare is not yet verified as production hosting for the complete video-processing worker.
- Do not provision resources or deploy until free-plan limits, billing settings, token scope, storage/egress, execution limits and security are verified.
- No public deployment or creator invitations without explicit approval.

## Pull requests and milestones — last known state (verify live)
- PR #5 — Kaggle CPU smoke notebook/workflow: merged.
- PR #6 — notebook title/slug metadata: merged.
- PR #7 — rights-gated Kaggle media intake: merged. Manifest is an operator declaration, not independent proof of rights.
- PR #8 — remove redundant workflow self-copy commands: merged.
- PR #9 — YouTube live URL identification and OBS registration: merged. URL recording does not mean media is received.
- PR #10 — OBS RTMP receiver foundation: merged, not deployed.
- PR #11 — hybrid resource ledger: open/parked; billing phase postponed. Do not resume unless user asks.
- PR #12 — Windows 7 local dashboard setup: open draft. GitHub Actions run 43910633472 passed, but no actual Windows 7 laptop test.
- PR #13 — reusable development team framework: open draft; not merged.
- PR #14 — adds this project status record: open draft; not merged.
- PR #15 — automatic subtitles: open draft; source-caption reuse-first logic and guard checks implemented. Added a safe-stop guard and regression test: if no sidecar exists and ffprobe is unavailable, do not assume embedded captions are absent or launch Whisper. Latest head: 7af59a9302cc2bfae5db7f8b1dd722b871696334; GitHub Actions CI passed (run 43935420019). PR #16 is stacked on this branch for worker integration; no merge or real-media validation yet.
- PR #16 — authorised local-media clipping: open draft, based on PR #15's subtitle branch. Adds operator-staged media discovery, all-four-rights gate, duration probing, marker-based clip planning, FFmpeg rendering, caption burn-in, retry reuse (requires both final MP4 and SRT), and checkpoints. Initial CI exposed two test issues; tests were corrected without weakening the rights gate. Latest commit: 727204ee8ffeb4fa78722c9c190763cc6e18bb48; CI for this head pending. Real-media validation pending; not deployed.

## Active task queue
1. **Verify Cloudflare account plan and billing safeguards**: no direct Cloudflare connector is available in ChatGPT. Public free-tier research is complete; private account plan, payment method, spending limits and existing resources still need a read-only dashboard check by the user. Request only a screenshot of the Cloudflare account plan/billing overview with email, account IDs, payment details and tokens hidden. Do not expose secrets or create billable resources.
2. **Cloudflare architecture assessment (research complete, account-specific verification pending)**: Pages can host a static dashboard; Workers Free provides 100,000 requests/day but only 10 ms CPU per invocation; D1 Free provides 5 million rows read/day, 100,000 rows written/day and 5 GB total storage; R2 Standard includes 10 GB-month, 1M Class A and 10M Class B operations/month, but usage above allowances is chargeable. Suitable for lightweight UI/API/metadata only with strict usage controls. Not suitable for FFmpeg/transcription or the existing persistent Python worker. No resources created.
3. **Design a safe migration/adapter plan** for the existing FastAPI/SQLite application. Preserve existing code until the replacement is tested.
4. **Select a genuinely free batch-processing approach** for authorised media. Do not represent notebooks as permanent workers.
5. **Complete PR #16 authorised local-media clipping**: synthetic-media end-to-end integration test now passes in GitHub Actions (run 43945138300 on commit 0374aae0503ce32947f3ac354dbf1b316009898e). Code review identified a stale-cache risk: outputs were reused based only on filenames and non-empty files, even if the source media or transcript changed. PR #16 now writes a per-clip manifest and only reuses output when source size/mtime, transcript size/mtime and clip window all match. Added a regression test for source replacement. Latest commits 10cc0877c03beb1141cfe184418ee8fab6dde29b and 10f45729e81c6c634451cf8c44d2050c079d2704; fresh CI pending. After CI, validate with a small authorised fixture. The currently uploaded authorised sample is only 8 seconds (below the 30-second default minimum) and has no sidecar or embedded captions; it supports the standalone FFmpeg smoke test but cannot complete a rendered app-pipeline job without a test-specific minimum-duration setting and caption cues.
6. **Apply the guard-clause standard across the codebase**: validate inputs, rights/permissions, prerequisites, cached results, free capacity and output state before expensive or external work. Apply incrementally during each touched module; do not add pointless conditionals to trivial pure helpers.
7. **Maintain this file** after every meaningful change and re-check current GitHub state before reporting progress.

## Parked work (not active tasks)
- PR #11 resource ledger, payments, packages and customer credits: postponed until user's own product works.
- PR #12 Windows 7 local dashboard route: secondary fallback only; do not ask the user to install Python now. Revisit only if cloud route proves infeasible or user requests it.
- vidIQ channel audit: waiting for channel choice and explicit approval for the 10-credit cost.
- Metricool publishing/scheduling: no scheduling or publishing without exact approval; verify social connections only when needed.

## Change Log
- 2026-11-16: User selected hybrid cloud development. Reprioritised cloud dashboard/hosting investigation; moved local Windows 7 installation to secondary fallback. No Python installation requested.
- 2026-11-16: User explicitly instructed that this file must be updated after each task/milestone, new tasks must be added, completed tasks marked complete, and changed/ditched plans removed from active lists. Main status is to remain concise and current.\n- 2026-11-16: User requested automatic subtitles for every clip. Added PR #15 caption-engine foundation.
- 2026-11-16: User clarified that existing captions should be reused. PR #15 now detects adjacent SRT/VTT sidecars, inspects selectable embedded text subtitle streams with ffprobe, extracts embedded text with FFmpeg, caches the source transcript, and uses Whisper only when no selectable text captions are found. Hardcoded/burned-in captions are not OCR-detected; this limitation is explicit. Latest commit: 6a1fbda22e93e1163f075bc9f9b81636eeda6883. CI result pending.
- 2026-11-16: User requested an if-condition safety check before functions. Adopted guard clauses as a project-wide engineering standard: validate inputs, permissions, prerequisites, cached outputs and resource availability before work, especially expensive/external actions; apply incrementally without unnecessary conditionals.


## Feature request intake and duplicate prevention
This process is mandatory for every new feature request, across every project in this repository.

Before proposing, coding, or creating a task for a requested feature:
1. Read this status file and inspect the current active task queue, parked work, and change log.
2. Search all open and closed GitHub issues, all open PRs (including draft PRs), relevant PR descriptions/diffs, and the repository code/docs for the capability and its synonyms.
3. Compare by user outcome and capability, not just matching words. Identify whether it is already implemented, in progress, planned, partially covered, deliberately parked, or genuinely new.
4. Report the match to the user in plain language. If it already exists, link the existing issue/PR/task and do not create duplicate work. If partially covered, describe the gap and update the existing task. If new, add it to the feature register before implementation.
5. Keep one canonical tracking item per feature. Link related PRs/commits to it. Never create a second task just because the user describes the same capability differently.
6. After implementation, update the same item through the states: Requested → Planned → In progress → Implemented → Tested → Deployed. Use only states supported by evidence; a PR being open is not proof of deployment.
7. When a feature is rejected, superseded, or postponed, remove it from active work and record the reason briefly in the change log. Re-check the register whenever scope changes.

### Feature register — known current capabilities and gaps
| Capability / outcome | Current status | Existing tracking / next action |
|---|---|---|
| Private admin dashboard | Foundation exists in FastAPI; cloud deployment not verified | Include in Cloudflare architecture evaluation |
| Authorised media intake | Kaggle intake foundation exists; full operational intake not verified | Active pipeline work; PR #7 merged |
| YouTube live URL identification | Implemented foundation; URL registration is not media capture | PR #9 merged |
| OBS RTMP receiving | Receiver foundation implemented; not deployed or end-to-end verified | PR #10 merged; deployment remains unverified |
| Persistent job queue and deduplication | SQLite foundation implemented; production worker not verified | Preserve in migration/adapter plan |
| Transcription | Not yet implemented end to end | Active media pipeline gap |
| Clip selection and editing | Not yet implemented end to end | Active media pipeline gap |
| Automatic subtitles and clip rendering | Caption source reuse and clip-relative SRT helpers in PR #15; PR #16 wires operator-staged authorised media, marker windows, FFmpeg segment rendering, caption burn-in, rights gate, retry-safe output reuse and checkpoints. Whisper/model download is not automatic; jobs wait if no reusable captions exist. | PR #15 + stacked PR #16; latest PR #16 CI pending, authorised fixture validation still required |
| Guard-clause engineering standard | User-requested standard added to caption module: validate inputs and prerequisites before expensive/external work; apply incrementally across modules | Active code-quality rule; audit each touched module and avoid unnecessary conditionals |
| Multi-platform adapters (Instagram, Facebook, TikTok, etc.) | Long-term requirement; integrated adapters not implemented/tested | Design modular adapter boundaries; no platform assumed authorised |
| Reliable hosted worker | Not verified; no production deployment | Evaluate safe zero-cost batch/worker options |
| Billing, packages and customer credits | Parked by decision | PR #11; do not reactivate without user direction |
| Windows 7 local dashboard | Secondary fallback, not tested on user's laptop | PR #12; only revisit if cloud approach fails or user requests |
| Reusable technical-team instruction library | Documentation draft exists, not merged | PR #13 |


## Status vocabulary
- User-reported: user says setup is complete; not independently checked.
- Configured: configuration or secret names exist.
- Verified: a live check succeeded.
- Implemented: code exists.
- Tested: relevant test passed; specify environment.
- Deployed: running in target environment and independently checked.

When a plan changes, remove it from active tasks; retain only a short decision in Change Log if needed to explain why.
- 2026-11-17: PR #15 review found that missing ffprobe was treated as no embedded captions, risking unnecessary Whisper transcription. Changed detection to stop safely, added a regression test that forbids Whisper fallback in this condition, and updated caption documentation. GitHub Actions CI passed on latest PR head 7af59a9302cc2bfae5db7f8b1dd722b871696334 (run 43935420019).

- 2026-11-17: Began the next active pipeline task in stacked PR #16, based on PR #15 to avoid duplicating its unmerged subtitle foundation. Added an operator-staged local media adapter, rights gate, duration probe, marker-based windows, FFmpeg clip rendering, caption burn-in, output reuse and safe checkpoints. Jobs wait rather than auto-download a Whisper model when reusable captions are unavailable. No media was downloaded or processed; CI and real-media tests are pending.

- 2026-11-17: PR #16's first CI run reported 2 test failures: a case-sensitive assertion and an older queue test that created a job without permissions. Corrected the assertion and updated the queue fixture to include all four permissions; the production rights gate was retained. Also tightened retry reuse to require both the final MP4 and its SRT. Latest head 727204ee8ffeb4fa78722c9c190763cc6e18bb48; CI pending.

- 2026-11-17: Verified PR #16 CI run 43939325235 completed successfully on commit 727204ee8ffeb4fa78722c9c190763cc6e18bb48; all workflow steps, including pytest, passed. Code review found a gap where an individual marker window with no subtitle cues could still be rendered as a captionless clip. Added a guard to pause before rendering that clip and a regression test in PR #16. Follow-up head: b7693125329919297ab805316736d48a4e5ec63d; follow-up CI not yet confirmed. PR #15 and #16 remain open drafts; no merge, real-media validation, deployment, upload or publishing.

- 2026-11-17: Follow-up PR #16 head b7693125329919297ab805316736d48a4e5ec63d passed GitHub Actions CI (run 43940213971). Added an integration test that generates a short synthetic test video and exercises the actual ffprobe, FFmpeg segment render, SRT import and subtitle burn-in path; added CI checks that ffmpeg/ffprobe are available. Latest PR #16 head: 269e1d72b3ff2e57c29876cbee06987e67b56d32. CI pending. This is synthetic test media, not the user's authorised footage; real fixture validation remains pending.

- 2026-11-17: PR #16 CI run 43940575790 failed at the media-tools check because `ffmpeg` was not installed on the GitHub-hosted Ubuntu runner; pytest did not run. Added an explicit `apt-get` installation step for FFmpeg before the ffmpeg/ffprobe checks in commit b84618589b4fcea2797d2f325e6c14fcc3af6af8. Awaiting fresh CI confirmation; no merge or deployment.

- 2026-11-17: Inspected PR #16 CI run 43940954303. FFmpeg/ffprobe checks passed; pytest then failed only in the synthetic integration test because its SRT fixture contained literal backslash-n sequences, not actual line breaks. Corrected the fixture in commit 0374aae0503ce32947f3ac354dbf1b316009898e. The parser was behaving correctly; this was a test-fixture defect. Awaiting fresh CI.

- 2026-11-17: PR #16 CI run 43945138300 passed on commit 0374aae0503ce32947f3ac354dbf1b316009898e. Verified all steps succeeded: dependencies installed, FFmpeg installed, ffmpeg/ffprobe checks passed, and full pytest suite passed, including synthetic-media real FFmpeg rendering and subtitle burn-in. This validates the synthetic test path only; no authorised user footage has been processed, and PRs remain unmerged and undeployed.

- 2026-11-17: After synthetic-media CI passed, reviewed PR #16 cache/retry safety. Found that existing MP4/SRT files could be reused even after the source media or transcript changed. Added per-clip manifest validation (source size and modification time, transcript size and modification time, exact clip window) and a regression test proving source replacement forces re-render. Commits: 10cc0877c03beb1141cfe184418ee8fab6dde29b and 10f45729e81c6c634451cf8c44d2050c079d2704. Fresh CI passed in run 43946763301 on latest commit 6404bfd1311a32ff7eb535c5234c11eefd913fae; all workflow steps and pytest succeeded. Next: inspect PR stack/current review state, then validate with a small authorised fixture.

- 2026-11-17: Further cache review found a second stale-data path: the source transcript JSON was reused without checking whether its media source had changed. Updated `prepare_source_transcript` to bind cached transcripts to source file size/mtime and preferred language, with atomic metadata writes; added regression coverage for cache reuse and source-change invalidation. Commits: 5604b7d7680228eae6785a76f8d4f8b0d0f8a136, 3b6c874982b4e0174446481c179fc9fac673e72b, 6404bfd1311a32ff7eb535c5234c11eefd913fae. Earlier cache-hardening CI run 43946544272 was still in progress when checked; the new transcript-cache commits need their own CI confirmation.

- 2026-11-17: Latest PR #16 commit 6404bfd1311a32ff7eb535c5234c11eefd913fae passed GitHub Actions CI (run 43946763301). Verified dependency install, FFmpeg install, ffmpeg/ffprobe checks and full pytest suite all succeeded. This includes cache invalidation tests for both rendered clips and source transcripts. No real authorised media test, merge, deployment, upload or publishing has occurred.

- 2026-11-17: Additional caption-cache review found that transcript reuse was tied to media file metadata but not to an adjacent SRT/VTT file. Updated the cache fingerprint to include caption source type and sidecar path/size/mtime (or embedded subtitle stream identity/language), and added a regression test for sidecar-only edits. Commits: 7879bd57f6c90520c6e80e0f43ef15a2d5166f13, 527e7e6bc9f35e255ff8d70835246eaec8b8860e, 60ee67bf2e38aa2157d04ec5a8cdb762716770d6. Latest CI not yet returned; prior run 43946763301 passed before these additional changes.

- 2026-11-17: PR #16 latest caption-cache fingerprint changes passed GitHub Actions CI run 43951457635 on commit 60ee67bf2e38aa2157d04ec5a8cdb762716770d6. Verified dependency install, FFmpeg install, ffmpeg/ffprobe checks and full pytest suite all succeeded. Includes sidecar-change cache invalidation regression. Ready for controlled real authorised fixture validation; a small authorised user video has now been locally smoke-tested with standalone FFmpeg, but the repository app pipeline has not yet been run against it. No merge, deployment, upload or publishing.

- 2026-11-17: User confirmed they own or have permission to edit/reuse `New_Designer_Dress_Excitement.mp4` and approved a local-only test. Inspected the 8-second, 1280×720 H.264/AAC source; used standalone FFmpeg to render a 5-second MP4 test segment and ffprobe to confirm video/audio streams and 5-second duration; full decode check passed. Output: `local_render_test.mp4` (5.7 MB). No SRT or embedded subtitle track was available, so this test intentionally covers only local video trimming/encoding/playback integrity, not subtitle burn-in or the repository's `app/pipeline.py` end-to-end path. No external transcription, model download, GitHub media upload, YouTube upload, publishing, merge or deployment.

- 2026-11-17: Inspected the live PR #16 pipeline, media, caption, config and worker modules before attempting the app-level test. Confirmed the uploaded 8-second authorised MP4 is below the configured 30-second minimum clip length; no sidecar or embedded text captions were found, and the pipeline requires activity markers plus all four rights flags. Therefore the existing fixture cannot produce a completed app-pipeline clip as-is. The standalone FFmpeg smoke test remains passed; no claim of app-pipeline execution. Next safe step: exercise the app's expected awaiting-source guard with missing captions, then use a longer authorised fixture (at least 30 seconds) with an authorised SRT/VTT or selectable embedded captions and timestamped markers for a full render test.


- 2026-11-17: Researched current official Cloudflare free-tier documentation. Workers Free: 100,000 requests/day and 10 ms CPU/invocation; D1 Free: 5M rows read/day, 100K rows written/day, 5 GB total; R2 Standard free allowance: 10 GB-month, 1M Class A and 10M Class B operations/month; Pages Free supports static hosting with 500 builds/month and 25 MiB per asset. Overages/plan changes can create charges, so no R2/Workers/D1 resources will be created until account safeguards are checked. Architecture conclusion: Cloudflare may host static dashboard + lightweight API + job metadata, but cannot host the existing persistent Python/FFmpeg worker. No Cloudflare account connection is exposed to current ChatGPT tools; account-specific billing and resource state remain unverified. Next user input, if needed: redacted screenshot of account plan/billing overview only (hide email, IDs, payment details and secrets).


- 2026-11-17: User explicitly reaffirmed strict ₹0 / no out-of-pocket policy. TinyFish is secondary only; do not consume its existing $8 wallet balance, do not run browser minutes/agent steps/research/monitor/dataset tasks, and do not enable wallet auto-reload or top up. Cloudflare account screenshots confirm Workers Free active, no payment method on file, and Spend Limits shows Workers + Durable Objects on Free tier with no activity yet. This is not a guarantee against all possible charges if paid products are deliberately activated, so continue to avoid paid plans/resources. Architecture preference: Cloudflare Free for static dashboard + lightweight API/job metadata only; avoid paid overages, R2 media storage, and persistent FFmpeg/transcription on Workers. GitHub-hosted Actions on private repo can exceed included allowance and be billed; avoid hosted Actions for production processing. Next: build and test only a no-billing Cloudflare Free control plane after reviewing exact D1/Pages Free limits and any no-card restrictions; keep media processing separate and seek a genuinely no-cost local or user-approved compute route. Do not create resources without explicit user approval.
