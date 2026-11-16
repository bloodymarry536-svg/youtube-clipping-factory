# Project Status — Source of Truth

Last reviewed: 2026-11-16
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

## Active task queue
1. **Verify Cloudflare connection and account safeguards** using the existing connection. Check current billing controls and available read-only account/API access. Do not expose secrets or create billable resources.
2. **Map the Cloudflare free-tier architecture** against dashboard, API, database, queue, storage and worker requirements. Identify hard limits and whether each component can remain at ₹0.
3. **Design a safe migration/adapter plan** for the existing FastAPI/SQLite application. Preserve existing code until the replacement is tested.
4. **Select a genuinely free batch-processing approach** for authorised media. Do not represent notebooks as permanent workers.
5. **Continue the authorised media pipeline** with small fixtures, persistent checkpoints, deduplication and safe retries.
6. **Maintain this file** after every meaningful change and re-check current GitHub state before reporting progress.

## Parked work (not active tasks)
- PR #11 resource ledger, payments, packages and customer credits: postponed until user's own product works.
- PR #12 Windows 7 local dashboard route: secondary fallback only; do not ask the user to install Python now. Revisit only if cloud route proves infeasible or user requests it.
- vidIQ channel audit: waiting for channel choice and explicit approval for the 10-credit cost.
- Metricool publishing/scheduling: no scheduling or publishing without exact approval; verify social connections only when needed.

## Change Log
- 2026-11-16: User selected hybrid cloud development. Reprioritised cloud dashboard/hosting investigation; moved local Windows 7 installation to secondary fallback. No Python installation requested.
- 2026-11-16: User explicitly instructed that this file must be updated after each task/milestone, new tasks must be added, completed tasks marked complete, and changed/ditched plans removed from active lists. Main status is to remain concise and current.

## Status vocabulary
- User-reported: user says setup is complete; not independently checked.
- Configured: configuration or secret names exist.
- Verified: a live check succeeded.
- Implemented: code exists.
- Tested: relevant test passed; specify environment.
- Deployed: running in target environment and independently checked.

When a plan changes, remove it from active tasks; retain only a short decision in Change Log if needed to explain why.