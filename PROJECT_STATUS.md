# Project Status — Source of Truth

Last reviewed: 2026-11-16
Repository: bloodymarry536-svg/youtube-clipping-factory

This file is the durable technical record for this project. Update it when a connection, implementation, test, decision, PR, or deployment status changes. Never store secret values here.

## Operating agreement
- ChatGPT acts as central technical lead and orchestrator across the user's projects.
- Before asking about existing accounts, integrations, decisions, or completed work, inspect available memory, this file, relevant project documentation, and connected tools.
- Do not ask the user to repeat information already available.
- Distinguish user-reported setup, credentials present, credentials validated, integration implemented, tests passed, and deployment live. These are separate states.
- Keep explanations plain and progress reports honest.
- Zero unexpected spending: no paid APIs, hosting, compute, storage, upgrades, card billing, auto top-ups, paid fallbacks, or credit-consuming actions without explicit approval.
- Do not add or enable billing/payment methods to access trials or free tiers without explicit approval.
- If free capacity is exhausted, pause safely; never silently switch to paid services.
- Public deployment, account/data permissions, publishing, destructive or irreversible actions, and consequential external actions require explicit approval.
- YouTube uploads default to Private. Public publishing requires manual approval of the exact content.
- Use only media the user/creator is authorised to download, edit, re-upload, and monetise. A URL or manifest declaration alone does not prove rights.
- Report honestly what is implemented, tested, and deployed. Never imply a service is live without verification.

## User environment and constraints
- Laptop: Intel i3-3110M 2.40 GHz, 4 GB RAM (about 2.89 GB usable), Windows 7 Ultimate SP1, 32-bit.
- Laptop should remain a lightweight browser/control panel; avoid heavy local AI/video workloads.
- Python is currently not installed on the laptop.
- Python 3.8.10 32-bit was identified as the last official Python 3.8 Windows installer compatible with Windows 7 32-bit; it is end-of-life. Installation has not happened and is not the preferred long-term architecture.
- User has limited mobile data; avoid large downloads/uploads.
- Hard budget: ₹0 unexpected spending.

## Connected services and integration status
| Service | Current recorded status | Important distinction / next verification |
|---|---|---|
| GitHub | Connected and used for repository work | Check repository and PR state live before action |
| Cloudflare | User confirms account/setup was successfully connected. GitHub secret names CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID were previously visible in a repository secrets screenshot | Secret values are never stored here. Presence was not independently validated; account access, token scope, free-plan billing controls, and a harmless API test remain to be checked |
| Kaggle | Kaggle workflow/notebook foundations exist in repo | User dataset and actual media-intake run not yet confirmed |
| vidIQ | Connected; two YouTube channels were returned and marked active/canPublish | Account allowance previously read as 150 renewable credits; no credit-consuming action without explicit approval |
| Metricool | Connected, but earlier brand settings response said no social network was connected to the brand | This may have changed; re-check live before assuming disconnected |
| Hugging Face | Considered as an open-model source | No connected integration or validated free compute recorded |

Never store API tokens, passwords, publishing keys, or other secret values in this file, issues, PR descriptions, or chat summaries.

## YouTube channels previously returned by vidIQ
- 10 NUMBRI MEMES — channel ID UCBaVa5HQG95Q6YEkhO7vjAQ — 72 subscribers and 25,486 views at the time checked.
- Cartoon kidsINDIA — channel ID UC3pPER40SBVsyhza86MoZZQ — 126 subscribers and 12,016 views at the time checked.
- Counts are historical snapshots, not current analytics.
- User had not yet selected which channel should be the first audit/test channel.
- Do not run a 10-credit channel audit or other credit-consuming vidIQ action without explicit approval.

## Current application architecture and capability
Existing foundations:
- FastAPI application/dashboard.
- SQLite persistent job queue and job deduplication.
- Worker job-claiming foundation and activity markers.
- Rights-clearance gates.
- Single Basic Auth account; private admin use is the current priority.
- Kaggle media-intake foundation; requires a user-provided authorised dataset and manifest.
- YouTube URL/live-session identification and OBS RTMP receiver foundations.
- No public signup, multi-user system, billing, or customer checkout in current scope.

Not yet implemented as a complete working pipeline:
- End-to-end authorised media ingestion.
- Transcription, clipping/editing, rendering, captioning and output generation.
- Fully integrated and tested platform adapters.
- Persistent production worker and reliable public hosting.
- Verified public deployment.

## Pull requests and milestones recorded on 2026-11-16
- PR #5 — Kaggle CPU smoke notebook/workflow: merged.
- PR #6 — notebook title/slug metadata: merged.
- PR #7 — rights-gated Kaggle media intake: merged. Manifest is an operator declaration, not independent proof of rights.
- PR #8 — remove redundant workflow self-copy commands: merged.
- PR #9 — YouTube live URL identification and OBS registration: merged. URL recording does not mean media is being received.
- PR #10 — OBS RTMP receiver foundation: merged. Not deployed; no live ingest or persistent recording confirmed.
- PR #11 — hybrid resource ledger: open/parked; billing phase postponed. Do not resume without user request.
- PR #12 — Windows 7 local dashboard setup: open draft. GitHub Actions test run 43910633472 passed, but no actual Windows 7 32-bit laptop test. Python is not installed.
- PR #13 — reusable development team framework: open draft; not merged.

Always check GitHub for current PR/branch/workflow status before relying on this historical snapshot.

## Hosting direction
User selected hybrid cloud development: keep the laptop lightweight and seek genuinely zero-cost hosting.
Proposed architecture to investigate, not deployed:
- Cloudflare Pages for the browser dashboard.
- Cloudflare Workers for lightweight API/orchestration.
- Cloudflare D1 for job metadata and durable queue state.
- Cloudflare R2 only if free limits and billing safeguards are verified.
- Kaggle or other genuinely free batch compute for experiments/authorised batch processing, never treated as an always-on worker.
- Open-source models where licensing, hardware and runtime constraints permit.

Important constraints:
- Existing FastAPI + SQLite + long-running worker cannot simply be placed on static hosting or assumed to run on Cloudflare Workers unchanged.
- Cloudflare is not yet a verified production host for the complete video-processing worker.
- Do not provision or deploy resources until free-plan limits, billing settings, account/token scope, storage/egress, execution limits, and security model are verified.
- No public deployment or external creator invitations without explicit approval.

## Product and business scope decisions
- First priority: make the user's own private admin dashboard and authorised clipping workflow work.
- Payments, packages, credits, customer onboarding and public multi-user product are postponed until the user's own system works.
- Long-term design should be modular and reusable across YouTube, Instagram, Facebook, TikTok and other platforms, with platform-specific adapters and permissions.
- Do not assume any platform permits automated download/re-upload; check platform terms and rights.

## Immediate next actions
1. Inspect Cloudflare account connection and billing controls using existing connected access; do not ask the user to reconnect.
2. Verify whether the previously noted Cloudflare credentials are present and usable without exposing values; check scopes and perform only a harmless, non-billable read test if possible.
3. Design a Cloudflare-compatible dashboard/API adapter while preserving existing FastAPI/SQLite code until a safe migration plan is tested.
4. Determine a genuinely free, durable queue/worker approach. If none exists, state the limitation and pause rather than inventing free capacity.
5. Continue building and testing the authorised media pipeline with small fixtures and checkpoints.
6. Re-check Metricool social account connections and vidIQ channel selection only when those workflows are needed.
7. Update this file after each verified milestone.

## Status vocabulary
- User-reported: the user says setup is complete; not independently checked.
- Configured: settings/secret names or configuration exist.
- Verified: a live check succeeded.
- Implemented: code exists.
- Tested: the relevant test passed; specify environment.
- Deployed: running in the target environment and independently checked.

Do not upgrade a status label without evidence.