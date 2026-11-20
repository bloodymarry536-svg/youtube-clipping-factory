# GTA NEXT 6 — Project Control Tower (Historical Detail & Evidence)

_Last consolidated: 2026-11-18 (Asia/Kolkata)_

**Current operating source of truth:** read [GTA_NEXT_CONTROL_TOWER.md](GTA_NEXT_CONTROL_TOWER.md) first. This long file preserves detailed historical decisions, evidence and prior checkpoints; older sections are append-only history and may contain superseded plans/statuses. Do not follow an old next-step instruction or stale account/PR state without checking the Quick Control Tower and live GitHub state. Record new current decisions in the Quick Control Tower and append supporting evidence here only when useful.

This file exists to preserve audit history, not to keep every old plan active. Do not revive superseded local-machine, Windows 7, customer-credit, or duplicate status-document proposals.

## 1. Mission and success definition

Build a cloud-run, rights-first GTA Shorts publishing operation for the **GTA NEXT 6** YouTube channel.

Target:
- Prioritise GTA 5 and GTA Online gameplay sources. Other gaming/entertainment sources are secondary only.
- Target **5 Shorts per day** (about 150 per 30-day month), aimed primarily at a US audience.
- Discover and screen sources; obtain creator authorisation and verify relevant third-party rights before using footage.
- Create genuinely original, well-edited Shorts with strong storytelling, captions, hooks and appropriate metadata.
- Run production and scheduling in the cloud so the user's PC can be switched off and the user's home internet can be unavailable without stopping the cloud service.
- Keep the user in control of approvals. Do not automatically publish unreviewed or rights-uncleared content.

Success means a tested end-to-end system, not merely a repository, workflow diagram, scheduled task, or connected account.

## 2. Non-negotiable user constraints

- **The user's PC is low-powered ("potato").**
- **Do not ask the user to install Python, FFmpeg, Docker, or other heavy development/processing software locally.**
- No local rendering, transcription, or video processing.
- User's PC is browser/control-room only. All heavy work must run remotely.
- User selected a **zero-budget-first** approach. Do not enable billing, upgrade plans, create paid resources, or use paid fallback without explicit approval.
- User is tired of repeating context. Check this file and current project state before asking for information.
- Never ask the user to paste passwords, OAuth refresh tokens, client secrets, API keys, or private credential JSON into chat or commit them to Git.
- Do not claim a feature is built, deployed, tested, or running unless verified.

## 3. Decisions already made

| Area | Decision |
|---|---|
| Build strategy | Hybrid: reuse proven open-source components where appropriate; maintain GTA NEXT's own control system |
| Main repository | `bloodymarry536-svg/youtube-clipping-factory` |
| Publishing target | 5 Shorts/day, subject to YouTube rules, quota, and reliable capacity |
| Source priority | GTA 5 / GTA Online first |
| Rights policy | Exclude unclear-rights sources; public availability is not permission |
| Publishing policy | User's latest decision (2026-11-18): fully automated uploads should be Public without daily manual intervention, superseding the earlier Private/manual preference. Preserve rights-clearance, platform-policy, duplicate and quality safeguards; do not enable Public automation until end-to-end tests pass. |
| Hosting | Free tier first; no paid resource without explicit approval |
| Local machine | Browser only; no local Python/FFmpeg or heavy workload |
| Metricool | Optional assistant/analytics/backup, not the core publishing dependency |
| Automation | Cloud execution, persistent state, retry/checkpoint recovery; user's PC need not stay online |

## 4. Current state — verified

### User-side accounts and access
- Metricool shows a YouTube account labelled **GTA NEXT 6** connected.
- Metricool Planning calendar is accessible.
- The calendar screenshot showed a plan allowance of **20 posts/month** and one existing YouTube calendar card. Its exact publication mode (draft, notification/manual, or auto-publish) has **not** been verified.
- The Metricool connection is not proof that direct YouTube API OAuth is configured.
- Google Cloud Console access/project status is **unknown**. User has not yet provided a screenshot or confirmation.
- GitHub connector is authenticated as **bloodymarry536-svg**.

### Existing GitHub project
Repository: https://github.com/bloodymarry536-svg/youtube-clipping-factory

Repository contents inspected:
- FastAPI dashboard and SQLite job-queue foundation.
- Background worker foundation.
- Docker and docker-compose configuration.
- Provider-selection policy primitives.
- Deployment, authorised-media intake, free-provider and livestream documentation.
- README explicitly states that the full editing engine is not implemented and that publishing is manual in the MVP.
- README says jobs can wait for authorised source media; a public YouTube URL is not, by itself, permission to download or repost.
- Existing design defaults include vertical 9:16, animated captions, subtle branding, usually 30–45 seconds (with longer duration when the story needs it), and private/review-gated publishing. These are configuration/design intentions, not proof that the render pipeline is implemented.

### Existing research automation
- A scheduled task named **Daily GTA Clip Sources** exists and is active.
- Schedule: daily at approximately 14:35 Asia/Kolkata.
- Its purpose is GTA 5 / GTA Online source discovery and rights-first screening.
- This is research only; it is not an editing, rendering, or publishing pipeline.

## 5. Not yet built or not yet verified

Do not describe these as working until tested:
- Google Cloud project and YouTube Data API enabled.
- OAuth consent configuration and authorised channel upload scope.
- Secure OAuth token storage and refresh.
- Persistent cloud compute and storage actually provisioned.
- Always-on scheduler/worker deployed and monitored.
- Authorised source-media transfer/ingestion.
- Full transcription and moment-detection pipeline.
- Vertical reframing, captions, audio treatment, editing/rendering pipeline.
- Metadata generation and duplicate detection.
- Review/approval interface connected to rendered outputs.
- YouTube API upload and scheduled publication from our own service.
- End-to-end private upload test on GTA NEXT 6.
- Automated retries, failure alerts, backups, and recovery test.
- Sustainable free capacity for five rendered Shorts per day.

## 6. Next steps — ordered, no skipping dependencies

1. **Google account / Cloud Console check (user browser task).** Confirm the Google account can open Google Cloud Console and whether a project already exists. Do not create paid resources or enable billing.
2. **YouTube API feasibility and OAuth setup.** Verify current YouTube Data API project requirements, upload quota, OAuth consent/testing constraints, and channel identity. Keep secrets in the cloud host's secret manager/environment settings, never in Git.
3. **Free cloud hosting feasibility.** Compare currently available free options for persistent storage, long-running background jobs, CPU/RAM, bandwidth, sleep/reclamation rules, and signup/payment-card requirements. Prefer a real persistent worker. Do not assume free means reliable or unlimited.
4. **Deploy existing dashboard/queue remotely.** Configure authentication, HTTPS, persistent database/output storage, backups and health checks. Do not expose an unauthenticated dashboard.
5. **Implement authorised-media intake.** Record creator, source URL, permission evidence, permitted uses (download/receive, edit, Shorts, re-upload, monetisation), territory/duration, attribution requirements, and third-party exclusions. Block jobs with unclear rights.
6. **Implement/test editing worker.** Only process authorised files. Add checkpointed ingest, transcription, moment selection, vertical editing, animated captions, audio review, metadata, output validation and duplicate prevention.
7. **Implement review gate and YouTube Private upload.** First test one approved video as Private. Do not auto-publish Public until the user explicitly approves that change and the workflow has passed tests.
8. **Reliability and scale test.** Test restart recovery, duplicate prevention, quota handling, failed uploads, alerting, storage cleanup and actual processing throughput. Only then increase toward five Shorts/day.
9. **Optional Metricool comparison.** Keep it only if it adds value; do not let its 20-post/month allowance constrain the direct API pipeline.

## 7. Explicitly out of scope / do not propose again unless circumstances change

- Installing Python, FFmpeg, Docker, or a video editor on the user's PC.
- Using the user's PC as a 24/7 server or render machine.
- Buying Metricool solely to bypass its 20-post/month free allowance.
- Treating GitHub Actions as a permanently running video-processing server.
- Treating free Google Colab as a guaranteed unattended worker.
- Assuming Kaggle, Oracle Always Free, Cloudflare, Hugging Face, or any other free tier offers unlimited or guaranteed capacity. Verify current terms and test.
- Downloading/re-uploading gameplay solely because it is publicly viewable or labelled "no copyright".
- Assuming creator permission clears Rockstar/Take-Two rights, music/radio tracks, mods, overlays, or other third-party assets.
- Committing credential JSON, API keys, refresh tokens, passwords, or private source media to GitHub.
- Enabling billing, paid fallbacks, plan upgrades, or paid infrastructure without explicit user approval.
- Building extra dashboards, integrations, or features that do not unblock the ordered end-to-end pipeline.

## 8. Rights and publishing safeguards

- Obtain written creator permission that clearly covers the actual intended actions: download/receive, edit, clip into Shorts, re-upload, and monetise (if monetisation is intended).
- Separately assess game publisher policy and third-party content, especially radio/music, licensed tracks, mods, overlays, and embedded clips.
- Do not call a source "copyright-free" or "legally cleared" merely because it is public or marked Creative Commons. Confirm the licensor controls the relevant rights and record attribution/conditions.
- Default upload visibility is Private and requires human review.
- A YouTube API upload quota is not an unlimited publishing entitlement. Respect project quota, channel restrictions, platform policies, and monetisation/reused-content rules.

## 9. Working protocol for the assistant

At the start of each GTA NEXT work session:
1. Read this Control Tower and inspect relevant repository files/current state.
2. Report only what has changed since the last checkpoint.
3. Give the user **one concrete next action at a time**, only when a user action is actually required.
4. Do not ask for information already recorded here.
5. If a proposed step is unnecessary, duplicative, blocked, or conflicts with the zero-budget/low-PC constraints, skip it and explain briefly.
6. When adding a step, state why it is necessary and what dependency it unblocks.
7. When a feature is superseded, remove/deprecate it only after checking dependencies; record the removal here.
8. Update the status, decisions, blockers and next step in this file after meaningful progress.
9. Never imply background work continues unless an actual deployed automation/service is verified as running.

## 10. Change log

- **2026-11-17:** Created this Control Tower after the user requested one persistent project note to stop repeated questions and preserve the mission, decisions, completed work, pending work, additions and exclusions.
- **2026-11-17:** Recorded the hard constraint that the user's PC is low-powered and must not run Python, FFmpeg, Docker, or video processing. Cloud-only execution is mandatory.
- **2026-11-17:** Recorded Metricool connection/calendar evidence, 20-post monthly allowance shown in screenshot, existing GitHub repository and current code/documentation boundaries.


## 11. Exact resume handoff — read this first when returning

**Current checkpoint date:** 2026-11-17  
**Current project phase:** planning / repository foundation audit; cloud deployment has NOT started.  
**Current next action:** user opens Google Cloud Console in their browser and shows whether they can access it and whether a project already exists. No local installation is needed.

When the user says **"READ CONTROL TOWER"**, **"resume GTA NEXT"**, or otherwise returns to this project:
- Retrieve this exact file from the main repository before answering.
- Also inspect the repository root and relevant code/docs if the next step depends on implementation details.
- Do not ask the user to repeat the mission, five-Shorts target, USA priority, free-first budget, hybrid strategy, or low-powered-PC constraint.
- Do not start with a generic "what are we building?" question.
- State the current phase and the one next dependency in plain language.
- If the repository state contradicts this document, inspect the code/commit history and reconcile the document before proceeding.
- If GitHub cannot be accessed, say so plainly and ask the user to provide the Control Tower file; do not pretend memory is current.

## 12. User interaction contract

The user wants to act as CEO and prefers a guided build:
- Give **one actionable browser task at a time**, with exact page/link and what to look for.
- Assume the user can use a browser but cannot run local developer commands or install tools.
- Avoid asking for screenshots when the information can be checked directly through connected GitHub tools.
- When a screenshot is genuinely needed, say exactly which page/section to capture.
- Never ask the user to inspect code, edit YAML, run terminal commands, or install dependencies locally unless there is no viable browser/cloud alternative; explain why and seek agreement first.
- Do the repository inspection, documentation, code changes, and cloud/API research directly where connected tools permit.
- Keep explanations concise and practical. The user is frustrated by repeated questions and repeated explanations.
- Do not over-celebrate or claim "done" until a real commit, deployment, or test confirms it.

## 13. Verified repository inventory at checkpoint

Main repository: `bloodymarry536-svg/youtube-clipping-factory`, default branch observed as `main`.

Root files observed:
- `.env.example`
- `.gitignore`
- `Dockerfile`
- `README.md`
- `docker-compose.yml`
- `mediamtx.yml`
- `requirements.txt`
- `app/`
- `docs/`
- `kaggle/`
- `kaggle-worker/`
- `tests/`
- `.github/`

Application files observed:
- `app/config.py`
- `app/db.py`
- `app/main.py`
- `app/pipeline.py`
- `app/provider_controller.py`
- `app/worker.py`
- `app/templates/`

Documentation files observed:
- `docs/AUTHORISED_MEDIA_INTAKE.md`
- `docs/DEPLOYMENT.md`
- `docs/FREE_PROVIDER_CONTROLLER.md`
- `docs/LIVESTREAM_SUPPORT.md`
- `docs/OBS_RECEIVER.md`

Important implementation distinction:
- The repository contains a dashboard, queue/worker foundation and provider-selection policy.
- The provider controller is policy logic, **not** a live integration proving Kaggle/Cloudflare/Hugging Face capacity.
- The README explicitly says source downloading, full transcription/rendering and YouTube upload are not implemented in the current MVP.
- Never infer that a folder or configuration file means a production feature is working. Inspect implementation and tests.

## 14. Architecture principles and dependency rules

Preferred high-level flow:
1. Rights-first source research and creator permission record.
2. Authorised source media delivered through a permitted transfer route.
3. Persistent cloud object storage and job database.
4. Cloud scheduler/orchestrator creates jobs.
5. Remote worker processes media with resumable checkpoints.
6. Rendered Short enters review queue.
7. Human approval triggers YouTube Private upload.
8. Verify upload, metadata, visibility and processing status.
9. Only after reliable review-gated operation is proven, consider user-authorised public scheduling.
10. Monitoring, alerts, backups, retry policy and cleanup operate continuously.

Keep components replaceable. Do not tightly couple the project to one free provider. A provider is only a candidate until its current free limits, automation rules, persistent storage, session duration and real end-to-end performance are verified.

**Critical distinction:** Cloud execution independent of the user's PC is achievable. Operation during a total internet outage at the cloud/provider/YouTube end is not. The requirement means the user's home PC and home internet must not be dependencies; the cloud system itself still needs internet access.

## 15. Change-control policy

For every meaningful change, update this file with:
- Date and what changed.
- Evidence: commit, test output, deployment status, or user-confirmed screenshot.
- Status: planned / in progress / implemented / tested / deployed / blocked.
- Any new dependency or cost implication.
- The next action.

Use these status words precisely:
- **Planned:** designed but not implemented.
- **Implemented:** code exists; not necessarily tested.
- **Tested:** a relevant test ran and passed.
- **Deployed:** running on the target host.
- **Verified operational:** a real end-to-end test succeeded under expected conditions.

Never move a task to "completed" merely because a file was added or a diagram was written.


## 16. Change log addition

- **2026-11-17:** Expanded the Control Tower into a detailed session handoff and operating manual: exact resume behaviour, user interaction contract, verified repository inventory, architecture dependency rules, and strict status/change-control definitions. This remains the single authoritative project memory.

## 17. Google Cloud access checkpoint — 2026-11-17

**Status: access verified; project exists; no billing action authorised.**

User screenshot confirms:
- Google Cloud Console opens successfully in the user's browser.
- Selected project display name: **My First Project**.
- Project ID shown: `focus-union-492316-g9`.
- Project number shown in screenshot; do not repeat it unless needed.
- Console banner states: **"Your free trial requires a prepayment"** and offers "Make a payment".
- No evidence that a payment was made, billing was enabled, or any paid resource was created.

**Hard instruction:** Do not click "Make a payment", add/confirm payment, enable billing, or create paid resources. This project must remain zero-budget-first. The banner is a warning/offer; it does not establish that the project is unusable for all APIs. Verify the YouTube Data API's current requirements before asking the user to take any billing-related action.

**Updated next task (assistant-side first):**
1. Research the current official Google documentation for enabling YouTube Data API v3, OAuth consent setup, quota and whether billing is required for this specific use.
2. Identify the minimum browser-only steps the user must perform, avoiding billing.
3. If API enablement is possible without billing, guide the user through enabling only YouTube Data API v3 in this existing project.
4. If Google requires billing for a necessary step, stop and present a zero-cost alternative; do not ask the user to pay.

This replaces the previous "check whether a project exists" task, which is now complete.


## 18. YouTube API / Google billing research checkpoint — 2026-11-17

Official documentation checked:
- YouTube Data API getting started: https://developers.google.com/youtube/data/getting-started
- YouTube API authorization: https://developers.google.com/youtube/data/guides/authentication
- YouTube quota: https://developers.google.com/youtube/data/determine_quota_cost
- Google Cloud Billing overview: https://docs.cloud.google.com/billing/docs
- Google Cloud free trial FAQ: https://cloud.google.com/signup-faqs

Findings:
- YouTube Data API setup requires a Google Cloud project, enabling YouTube Data API v3, and OAuth 2.0 for uploads/private channel actions.
- Current official YouTube quota docs state the default `videos.insert` upload quota is 100 calls/day, at 1 quota unit per upload call. This is a quota allowance, not an unlimited guarantee.
- Google Cloud's general billing documentation says a valid Cloud Billing account must be linked to use Google Cloud services, even when using Free Tier resources. The user's console screenshot specifically shows a free-trial prepayment notice.
- Do **not** assume YouTube API enablement or OAuth will work without a valid billing account; also do not assume that creating/using an API key or enabling an API necessarily incurs a charge. Verify the actual console flow and stop if it asks for payment or billing activation.
- Google documents a Starter Tier for eligible accounts/projects without a payment method or Cloud Billing account, but eligibility and supported services are limited. Investigate whether this can cover any required part of our pipeline; do not assume it supports YouTube Data API uploads.

Next action:
- User should open the YouTube Data API v3 page for the already-selected project using this direct browser URL:
  https://console.cloud.google.com/apis/library/youtube.googleapis.com?project=focus-union-492316-g9
- If the page shows an **Enable** button without requiring payment/billing, user may click Enable.
- If Google asks to activate billing, make a prepayment, add a payment method, or upgrade, **stop and send a screenshot**. Do not proceed.
- After API enablement (if permitted), assistant will guide OAuth setup and verify any restrictions. No credentials should be pasted into chat or committed to Git.


## 19. Change log addition

- **2026-11-17:** Google Cloud project verified as existing (My First Project; project ID `focus-union-492316-g9`). Official YouTube API/OAuth/quota and Cloud Billing documentation reviewed. Next browser task is to inspect YouTube Data API v3 enablement; no prepayment, billing activation, or upgrade is authorised.


## 20. YouTube Data API enabled — 2026-11-17

**Status: API enablement verified by user screenshot.**
- Google Cloud project: `focus-union-492316-g9`.
- Product page: YouTube Data API v3.
- Screenshot shows green check and **API Enabled**, plus a **Manage** button.
- The console still displays the free-trial prepayment banner. The user did not make a payment; do not click payment/billing prompts.
- This verifies only that the API is enabled. OAuth consent, OAuth client credentials, channel authorization, token storage, upload access, and actual upload remain unconfigured/unverified.

**Next browser action:**
- Click **Manage** on the YouTube Data API v3 page.
- In the API details page, open **Credentials** (or use the left navigation APIs & Services → Credentials).
- Do not create an API key for video uploads: uploads require OAuth 2.0 user authorization, not a simple API key.
- Do not create/download credentials until the OAuth consent/app configuration and deployment callback strategy are chosen. The intended system is cloud-hosted, not a local desktop script.
- Send a screenshot of the Credentials page. Do not share any secret values or downloaded JSON file in chat.

Official setup reference:
- https://developers.google.com/youtube/v3/guides/auth/server-side-web-apps
- https://developers.google.com/youtube/v3/guides/auth/installed-apps

Important architecture note:
- Prefer OAuth client type **Web application** once a stable HTTPS callback URL exists on the selected cloud host. Do not create a Web client with a guessed localhost or temporary callback URL.
- Since hosting has not been selected/deployed, OAuth client creation is intentionally deferred until we know the real callback URL. Next inspect Credentials and consent configuration only; no secrets yet.


## 21. Change log addition

- **2026-11-17:** User screenshot verified YouTube Data API v3 is enabled in the existing Google Cloud project. No billing action taken. OAuth configuration remains pending; next step is inspect the Credentials page, while deferring client creation until a stable cloud callback URL is known.


## 22. Google Cloud API details page inspected — 2026-11-17

User screenshot confirms:
- YouTube Data API v3 is enabled (API details page shows **Disable API** and status **Enabled**).
- Left navigation exposes **Credentials** and **OAuth consent screen**.
- The API details page has a Credentials tab and a credentials filter/dropdown displaying a truncated item beginning "VKDesktop, Unspecifie...". This does not establish what credential exists or whether it belongs to this project/channel; inspect before reusing.
- No OAuth consent configuration or usable web OAuth client has been verified.
- No secret values were shared.

**Next user action:** click **OAuth consent screen** in the left navigation and show the page. Do not create or download credentials yet. Inspect whether the app is already configured, what audience (Internal/External) is selected, and whether the app is in Testing or Production. Avoid adding scopes or publishing the app until we inspect the existing setup.


## 23. Change log addition

- **2026-11-17:** Inspected YouTube Data API details page. API remains enabled. Credentials and OAuth consent screen navigation are visible; a truncated existing credential label is present but unverified. Next step is inspect OAuth consent configuration before creating/reusing any client.


## 24. Google Auth Platform overview inspected — 2026-11-17

User screenshot confirms:
- Google Auth Platform overview is accessible for project `focus-union-492316-g9`.
- New Auth Platform navigation is visible: Overview, Branding, Audience, Clients, Data access, Verification centre, Settings.
- Overview metrics state "No data is available for this project." This means no OAuth traffic/metrics are shown; it does **not** by itself prove that no OAuth client or branding configuration exists.
- No credentials, OAuth client secrets, or tokens were shared.

**Next step:** inspect **Branding** first (read-only). Ask user to click Branding and screenshot. Do not save changes. Then inspect Audience and Clients in sequence. We need to understand existing configuration before creating a client. Client creation is deferred until cloud hosting is chosen and a stable HTTPS redirect URI is available.


## 25. Change log addition

- **2026-11-17:** Google Auth Platform overview screenshot reviewed. Overview is accessible; no OAuth metrics shown. This does not prove whether clients exist. Next inspect Branding without making changes.


## 26. OAuth Branding page verified from screenshot — 2026-11-17

Observed directly in user's screenshot:
- Google Auth Platform → Branding page is open for project `focus-union-492316-g9`.
- App name field currently displays **VKBot**.
- User support email field displays an address (do not repeat it in project notes or responses unless necessary).
- Verification status panel explicitly says verification is not required because the app is in **testing status**; publishing status can be changed on the Audience page.
- App logo upload control is visible; no logo upload is evidenced.
- Screenshot shows only the upper part of the page. Developer contact email, domain configuration, saved state, and any other lower-page fields are not verified.
- Do not infer that this branding is complete, saved, or intended for GTA NEXT. It may be an existing app configuration called VKBot.
- Do not edit app name, support email, logo, domains, or save anything until existing Audience and Clients settings have been inspected and the user confirms intended changes.

**Next inspection step:** open Audience and capture the page. Read the current user type/audience and publishing status exactly as displayed. Do not change anything. Then inspect Clients. Only after those checks decide whether VKBot config/client can be reused or whether a separate OAuth app/client is required.


## 27. Change log addition

- **2026-11-17:** Branding screenshot reviewed. Existing app name is VKBot; app is in Testing according to verification status notice. Support email is present. No changes made. Configuration completeness and whether this app is for GTA NEXT remain unverified. Next inspect Audience.


## 28. Historical VK YouTube bot context and VKBot reuse assessment — 2026-11-17

Additional prior-conversation evidence retrieved:
- User previously worked on a project called `vk-youtube-bot` / `main.py`, an automated Hindi kids-video pipeline (Chotu/Gudiya rhymes).
- That historical code used a Google OAuth token JSON via environment variable `YT_TOKEN_JSON`, containing `refresh_token`, `token_uri`, `client_id`, and `client_secret`.
- Code reportedly constructed `google.oauth2.credentials.Credentials`, called `creds.refresh(Request())`, built a YouTube API client with scope `https://www.googleapis.com/auth/youtube.upload`, and attempted upload of `vk_video/output.mp4`.
- This is evidence that a YouTube OAuth token/client was used or at least attempted in the prior bot workflow. It does **not** establish that OAuth consent app name `VKBot` in the currently selected Google Cloud project is that same app/client, nor prove a successful upload.
- User also mentioned prior Instagram bot attempts, but no retrieved evidence ties the visible `VKBot` Google OAuth app to Instagram API use.
- GitHub account inspection showed only one accessible repository, `youtube-clipping-factory`; its searchable code did not establish a historical VKBot/Instagram bot project or link its OAuth client to this Cloud project.
- Current Branding screenshot verifies app name `VKBot`, support email present, and Testing status. It does not show client IDs, redirect URIs, creation dates, scopes, project linkage history, or last-used evidence.
- Current OAuth Overview screenshot showed no metrics. This does not prove that the client was never used; historical usage may not be represented in that metrics view.

**Reuse decision: NOT YET VERIFIED. Do not rename, delete, rotate, or reuse the VKBot app/client yet.**
Potentially reusable if all of the following are verified:
1. The OAuth client is in the currently selected project `focus-union-492316-g9`.
2. Client type is appropriate for our future cloud-hosted web application, or we consciously choose a supported migration path.
3. Redirect URIs and authorised origins can be configured for the final stable HTTPS cloud host.
4. Existing OAuth grants/scopes and token ownership are understood.
5. The channel/account authorised by any existing refresh token is explicitly confirmed as GTA NEXT 6 before use.
6. Reuse will not break or compromise the older VKBot/Instagram/YT automation.

**Next verification sequence:**
- Inspect Google Auth Platform → Clients. Record client display names, client types, creation/status details, and redirect URI domains only. Never expose or copy client secret values.
- Inspect Audience and Data access for user type, publishing status, test users, and granted scopes.
- If an existing client is a Desktop app, do not assume it is suitable for the cloud web callback. Decide based on its type and intended workflow.
- The user may need to identify the Google account/channel authorised by the old token, but must never share the token itself.
- Until the exact client/project/channel relationship is proven, the safe status is **historical YouTube OAuth used; visible VKBot app linkage unproven; reuse suitability pending**.



## 29. Change log addition

- **2026-11-17:** Retrieved prior-chat evidence of the user's `vk-youtube-bot` using a YouTube OAuth refresh-token JSON and `youtube.upload` scope. This makes VKBot reuse plausible but does not prove the current Google Cloud VKBot app is the same client or that it is suitable for GTA NEXT. Recorded strict verification requirements; next inspect Clients.


## 30. OAuth Clients page verified from screenshot — 2026-11-17

Observed directly:
- Google Auth Platform → Clients page for project `focus-union-492316-g9`.
- Exactly one OAuth 2.0 client row is visible: name `VKDesktop`.
- Creation date displayed: **4 Apr 2026**.
- Client type displayed: **Desktop**.
- Client ID is partially visible; do not copy it into project notes or public messages.
- The page shows Create client, Delete, Restore deleted OAuth clients controls.
- No client secret is visible in the screenshot.
- This is not named VKBot; the Branding app name is VKBot, while the OAuth client is named VKDesktop. This mismatch is a plausible historical connection but not proof of purpose or actual use.
- Desktop client may support a one-time user authorization flow and refresh-token use in a cloud worker, but suitability depends on actual authorization state, account/channel, scopes, audience/publishing status, and Google's current OAuth token rules. Do not create a duplicate client before inspecting the existing VKDesktop client details.
- No evidence yet of successful YouTube upload or actual token use from this screenshot alone.

**Next step:** click the existing `VKDesktop` client name and inspect its detail page. Do not reveal/copy client secret. Capture client type and any redirect/URI or configuration fields (if displayed), but redact secrets and full client ID. Then inspect Audience and Data access. No create/delete/edit action yet.


## 31. Change log addition

- **2026-11-17:** Clients screenshot confirms exactly one OAuth client, `VKDesktop`, created 4 Apr 2026, type Desktop. Existing app branding is `VKBot`. Relationship remains plausible but unproven. Next inspect VKDesktop details before creating anything.


## 32. OAuth Audience page verified from screenshot — 2026-11-17

Observed directly:
- Publishing status: **Testing**.
- User type: **External**.
- UI says while status is Testing, only test users can access the app.
- UI states the allowed user cap prior to app verification is 100, counted over the entire lifetime of the app.
- Screenshot bottom indicates **1 user (1 test, 0 other) / 100 user cap**.
- Buttons visible: **Publish app** and **Make internal**. Do not click either without assessing consequences.
- App is External, so "Make internal" is not appropriate for a consumer YouTube channel unless the app is strictly restricted to a Google Workspace organization (not established).
- This Testing state is a blocker for dependable unattended operation if the app requests YouTube scopes: Google OAuth testing refresh tokens for external apps generally expire after 7 days. This must be verified against current official documentation and addressed before production use.
- The app may have been used for prior bot testing, but this page alone does not establish that the VKDesktop client or its tokens successfully uploaded to a channel.

**Next step:** inspect **Data access** to see the exact OAuth scopes configured. Do not add/remove scopes or publish the app yet. Then determine whether the app requires verification and what production review/audit process applies to YouTube upload scopes. Existing VKDesktop client remains untouched.


## 33. Change log addition

- **2026-11-17:** Audience screenshot verified External + Testing; user cap 100 lifetime, UI indicates one test user. Recorded that Testing status is not suitable for dependable long-lived unattended YouTube-scope refresh tokens. Next inspect Data access scopes; no publishing-status or audience changes made.


## 34. User decision: isolate GTA NEXT from VKBot — 2026-11-17

User explicitly clarified that VKBot was for another YouTube channel and instructed: **create new everything for GTA NEXT**.

Decision:
- Do not reuse, rename, edit, delete, or depend on VKBot branding, VKDesktop OAuth client, existing test-user list, scopes, or tokens.
- Keep the old VKBot setup untouched for the user's other channel.
- Create a dedicated GTA NEXT 6 Google Cloud project and a fresh OAuth app/client, separate from VKBot. This is the cleanest interpretation of "new everything" and avoids accidental impact on the other channel.
- The existing project `focus-union-492316-g9` has YouTube Data API v3 enabled, but it is the project currently containing VKBot/VKDesktop and should not be used for GTA NEXT credentials.
- The next browser task is to create a new Google Cloud project dedicated to GTA NEXT 6. Project creation itself should not require adding billing; if Google prompts for payment/billing, stop and report the screen. Do not create paid resources.
- After project creation, enable YouTube Data API v3 in the new project, configure new OAuth Branding/Audience/Data access, then create a new OAuth client only after the cloud host and HTTPS redirect URL are selected.
- Audience will likely be External because the YouTube channel is a consumer Google account; verify rather than assume. Keep Testing during development, then assess the official verification/production path for durable unattended access.
- Do not ask user to inspect old VKBot Data access further; it is out of scope.

Next step link:
`https://console.cloud.google.com/projectcreate`
Ask user to create project named **GTA NEXT 6** (or **GTA-NEXT-6** if naming rules require) and share the resulting project ID. No billing activation or payment.


## 35. Change log addition

- **2026-11-17:** User confirmed VKBot belongs to another channel and directed us to create a completely separate setup for GTA NEXT. Plan changed to a dedicated Google Cloud project + new YouTube API enablement + new OAuth app/client. VKBot remains untouched. Next action: create dedicated project without billing.


## 36. Dedicated GTA NEXT 6 Google Cloud project created — 2026-11-17

User screenshot verifies:
- Google Cloud Console project selector displays **GTA NEXT 6**.
- URL query contains `project=gta-next-6`, which is the visible project ID.
- User is in Cloud Logging → Logs Explorer for the new project.
- Logs table shows recent `EnableService` / `GetOperation` activity around 2026-11-17 18:54 local time. These appear to be project/service setup events; they do not prove YouTube Data API v3 is enabled.
- The screenshot does not show billing activation, payment, or a running compute resource.
- New dedicated project separation is now achieved; old VKBot project remains untouched.

**Next action:** enable YouTube Data API v3 in the new project only:
`https://console.cloud.google.com/apis/library/youtube.googleapis.com?project=gta-next-6`
Verify the page's project selector says GTA NEXT 6 before clicking Enable. If it shows Enable, click it. If it asks for billing/prepayment, stop and send screenshot. Afterward verify green **API Enabled** status.


## 37. Change log addition

- **2026-11-17:** User screenshot verifies dedicated Google Cloud project GTA NEXT 6 (project ID shown in URL as `gta-next-6`). This completes project isolation from VKBot. Next enable YouTube Data API v3 in this new project, with no billing/payment actions.


## 38. YouTube Data API v3 enabled in dedicated GTA NEXT 6 project — 2026-11-17

User screenshot directly verifies:
- Project selector: **GTA NEXT 6**.
- URL project parameter: `gta-next-6`.
- API page: **YouTube Data API v3**.
- Status: **Enabled**.
- Button shown: **Disable API**, confirming enabled state.
- No payment/billing prompt is visible in this screenshot; this does not prove billing status generally, but no payment action was taken by the user.

**Completed milestone:** YouTube Data API v3 is enabled in the dedicated GTA NEXT 6 Google Cloud project. VKBot remains separate and untouched.

**Remaining:** configure fresh OAuth app in this project (Branding, Audience, Data access), then select cloud hosting and stable HTTPS callback before creating the OAuth client. Do not create API keys for uploads; use OAuth 2.0. Do not create a client with guessed redirect URI. Do not enable billing or pay.

**Next user action:** open Google Auth Platform → Branding in the GTA NEXT 6 project:
`https://console.cloud.google.com/auth/branding?project=gta-next-6`
Inspect the fresh app configuration. If the page offers Get started / Configure consent screen, proceed with the minimum app details we can safely fill; use app name **GTA NEXT 6**, support/developer contact email controlled by the user, and avoid adding a logo or domains unless needed. Do not publish app yet. If an existing app configuration appears, inspect before editing.


## 39. Change log addition

- **2026-11-17:** User screenshot confirms YouTube Data API v3 is Enabled in the dedicated GTA NEXT 6 project (project ID `gta-next-6`). Next configure fresh OAuth Branding; OAuth client creation deferred until stable cloud callback URL is selected.


## 42. GTA NEXT OAuth Data access inspected — 2026-11-17

User screenshot confirms:
- Project is GTA NEXT 6 (`gta-next-6`).
- Google Auth Platform → Data access page is open.
- No configured non-sensitive scopes are listed ("No rows to display").
- Add or remove scopes button is visible.
- Screenshot shows start of Sensitive scopes section; its contents are below the visible viewport and not yet inspected.
- No scope has been added or saved yet.

**Next action:** user clicks Add or remove scopes and searches for the exact YouTube upload scope:
`https://www.googleapis.com/auth/youtube.upload`
Select only that scope if it is offered, then review the selected-scope list before saving. Do not add broad `youtube`, YouTube Analytics, or unrelated scopes. If the exact scope is not listed, stop and send a screenshot rather than selecting a substitute.


## 43. Change log addition

- **2026-11-17:** Data access screenshot confirms no OAuth scopes configured in GTA NEXT 6. Next step is add only the exact `youtube.upload` scope, after verifying it is offered in Google's scope picker.


## 44. YouTube upload scope picker — selected, then Update reportedly clicked — 2026-11-17

Observed in the user's screenshot immediately before the latest confirmation:
- Google Auth Platform → Data access in project `gta-next-6`.
- The "Update selected scopes" side panel showed the exact filter `https://www.googleapis.com/auth/youtube.upload`.
- The checked result was YouTube Data API v3, scope suffix `.../auth/youtube.upload`, description "Manage your YouTube videos".
- The side panel's **Update** action was visible.
- User has now reported **"done"**, understood as having clicked Update.
- No post-click screenshot has yet been supplied. Therefore the scope's appearance on the main Data access page is **not yet independently verified**; do not claim it is saved until that page confirms it.

**Next user action:** send a screenshot of the main Data access page after the side panel closed. Verify that the exact `youtube.upload` scope appears in the configured scopes list. If it does, mark the scope milestone complete. If not, inspect the page for a further Save/Update action and guide only from what is visible.

Do not create an OAuth client yet. Cloud hosting and a stable HTTPS OAuth callback still need to be selected first.

## 45. Change log addition

- **2026-11-17:** User reports clicking Update after selecting only `youtube.upload` in the Google scope picker. Commit is awaiting post-click visual verification on the main Data access page. Next action: screenshot the resulting Data access page; OAuth client creation remains deferred.


## 46. Post-Update Data access screenshot — 2026-11-17

User supplied a screenshot after reporting they clicked Update in the OAuth scope picker.
Visible evidence:
- Project: GTA NEXT 6 (`gta-next-6`).
- Data access page is back on the main page; scope-picker panel is closed.
- "Your non-sensitive scopes" displays "No rows to display".
- "Your sensitive scopes" heading and table headers begin at the bottom of the screenshot, but the rows beneath are below the visible viewport.
- Therefore the screenshot does **not** yet prove whether `youtube.upload` was saved: it may be listed under sensitive scopes below the fold. Do not say the scope is missing or saved based on this partial view.

**Next user action:** scroll down to show the full "Your sensitive scopes" table (and "Your restricted scopes" if present). Verify whether the row for YouTube Data API v3 / `youtube.upload` appears. If it is present, mark saved. If no row appears, reopen Add or remove scopes and inspect whether the picker still has the scope selected, then use the visible Update action and recheck. No OAuth client creation yet.


## 47. Independent cross-check of YouTube upload OAuth scope — 2026-11-17

Official Google documentation checked:
- YouTube Data API v3 lists `https://www.googleapis.com/auth/youtube.upload` with description **"Manage your YouTube videos"**. Source: Google Developers, YouTube Data API OAuth scope guide and OAuth 2.0 scopes reference.
- This is a valid YouTube Data API v3 OAuth scope and matches the intended upload/manage-video capability.
- Google OAuth verification guidance says scopes are automatically grouped by the Cloud Console as non-sensitive, sensitive, or restricted; sensitive/restricted production use may require verification, subject to exceptions. The category must be read from the actual Cloud Console row; do not infer category solely from the scope name.
- The latest screenshot only shows "Your non-sensitive scopes — No rows to display" and the beginning of "Your sensitive scopes"; the actual sensitive-scope rows are cut off. It does not confirm whether the scope is present in the saved list.
- Therefore independent documentation cross-check passes for scope validity and description, but Cloud Console persistence remains **unverified**.

Official references:
- `https://developers.google.com/youtube/v3/guides/auth/client-side-web-apps`
- `https://developers.google.com/identity/protocols/oauth2/scopes`
- `https://developers.google.com/identity/protocols/oauth2/production-readiness/sensitive-scope-verification`

**Next action:** scroll down on Data access and inspect the Sensitive scopes table. Confirm the YouTube Data API v3 row and `youtube.upload` scope. If present, mark saved. If absent, reopen the scope picker and repeat the Update action; do not add wider scopes. OAuth client creation remains deferred until hosting and callback URL are chosen.


## 48. Definitive OAuth Data access check — 2026-11-17

User supplied a full screenshot of the lower portion of Google Auth Platform → Data access in project `gta-next-6`. It visibly shows:
- Non-sensitive scopes: "No rows to display".
- Sensitive scopes: "No rows to display".
- Restricted scopes: "No rows to display".
- A **Save** control and **Discard changes** control at the bottom.

**Conclusion:** The `youtube.upload` scope is NOT currently visible in any configured scope table. Its persistence is not verified; operationally, treat it as not added yet. Do not mark the OAuth scope milestone complete. The earlier scope-picker screenshot showed the matching API/scope result checked, but after the user clicked Update, no scope row appeared on the main page. The exact reason is not established.

**Next action (guided recovery):**
1. Click **Add or remove scopes** again.
2. Search the exact string `https://www.googleapis.com/auth/youtube.upload`.
3. Inspect the row carefully and ensure its actual selection checkbox is checked (do not mistake an API status/check icon for the selection control).
4. Click **Update**.
5. On the main Data access page, verify that a row containing YouTube Data API v3 and `youtube.upload` appears in the appropriate scope table.
6. Only after the row is visible, click **Save** at the bottom.
7. Re-open/refresh Data access and confirm the row remains visible.

Do not click Save while all three tables remain empty. Do not create OAuth client yet.


## 49. OAuth scope now visible in Data access — 2026-11-17

Latest user screenshot of Google Auth Platform → Data access for project `gta-next-6` now visibly shows one row under **Your sensitive scopes**:
- Scope: `.../auth/youtube.upload`
- User-facing description: **Manage your YouTube videos**
- Non-sensitive and restricted tables show no rows.
- The **Save** button is still visible at the bottom.

**Status:** Scope has been added to the Data access page, but the screenshot does not prove it has been saved. Next: user must click **Save**, wait for completion, then refresh/reopen Data access and confirm the row remains. Only then mark the scope configuration saved. Do not create the OAuth client until the save is confirmed and redirect URI/hosting choice is settled.


## 50. YouTube upload OAuth scope — save action reported complete — 2026-11-17

User confirmed they already clicked **Save** on Google Auth Platform → Data access after the screenshot showed the `youtube.upload` scope under **Your sensitive scopes**, with description **Manage your YouTube videos**.

**Status:** Save action completed per user. The preceding screenshot verified the scope row was present before Save. A post-save refresh/reopen screenshot has not been provided, so persistence after reload is user-reported but not independently screenshot-verified.

**Next step:** Continue with OAuth client setup only after confirming the intended application type and exact redirect/callback URI from the automation host. Do not invent a redirect URI. Keep the scope minimal; do not add broader YouTube scopes unless a required feature needs them.


## 51. OAuth client dependency review and current hosting research — 2026-11-17

User asked to proceed with OAuth client creation. Repository review confirms the app is not deployed and no stable public HTTPS callback URL exists. Creating a **Web application** OAuth client now would require guessing the authorized redirect URI, which is not acceptable. Therefore OAuth client creation remains correctly blocked until a host is selected and a stable callback URL is available.

Repository deployment note reviewed:
- Oracle Cloud Always Free VM is the current best candidate for a persistent cloud dashboard/worker.
- Render Free is not suitable for the persistent queue/worker because it sleeps and has no persistent disk.
- GitHub Actions is for CI/short jobs, not a permanent worker.

Official Oracle documentation checked on 2026-11-17:
- Always Free compute in home region includes up to 1,500 OCPU-hours and 9,000 GB-hours monthly for Ampere A1, equivalent to 2 OCPUs and 12 GB RAM; subject to capacity. https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm
- Oracle may reclaim an Always Free compute instance if CPU (95th percentile), network, and for A1 memory utilization are each below 20% during a 7-day period. This makes uninterrupted availability not guaranteed. Same official source.
- Oracle Free Tier signup usually requires a valid credit/debit card for identity verification; Oracle says it may place a temporary authorization hold and will not charge the card unless the user upgrades. India FAQ: https://www.oracle.com/in/cloud/free/faq/
- Oracle allows one free account per person; do not create duplicate accounts. Accounts inactive for 30 days may be suspended/terminated. Same FAQ.
- Oracle signup/payment verification instructions: https://docs.oracle.com/en-us/iaas/Content/GSG/Tasks/signingup_topic-Sign_Up_for_Free_Oracle_Cloud_Promotion.htm

**Decision pending user consent:** Ask whether the user is willing to use Oracle Free Tier with card verification only (possible temporary authorization hold), while strictly refusing any account upgrade, paid resource, or payment. If not, research no-card alternatives but clearly explain they may not provide a persistent always-on worker. Do not begin Oracle signup or ask for card details in chat.

**Next step:** Obtain user's answer on card-verification acceptability. If yes, proceed to Oracle account/region availability checks; if no, compare no-card options. Only after a host is provisioned and its stable HTTPS callback route is known should we create the Google OAuth Web application client.


## 52. Alternative hosting review — 2026-11-17

User asked for an easier alternative to Oracle Free Tier.

Verified official findings:
- This GitHub repository is private. GitHub Free currently includes 2,000 Actions minutes/month for private repositories; Actions minutes are free/unlimited for public repositories. https://github.com/pricing
- GitHub Actions supports scheduled workflows, but each hosted job runs in a fresh runner VM. https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax
- GitHub Actions may suit short scheduled tasks, CI and orchestration, but is not a persistent server; the private-repo allowance is unlikely to support reliable daily heavy video rendering. Do not expose private code merely to obtain public-repo minutes.
- Cloudflare Workers Free has Cron Triggers, but official limits include 10 ms CPU per Cron invocation, max 15-minute wall time, and 128 MB memory. https://developers.cloudflare.com/workers/platform/limits/
- Cloudflare Workers may handle lightweight scheduling/webhooks/API orchestration, not FFmpeg rendering or the existing FastAPI + SQLite persistent worker as-is.
- Google Cloud Run is not a no-card/no-billing alternative under the existing Google Cloud constraint; do not use unless billing is explicitly approved.
- The current architecture expects persistent database/state and remote media processing; a short-lived free scheduler alone is insufficient.

**Recommendation:** No verified simpler, no-card, zero-budget host currently satisfies the complete requirements (private dashboard, persistent queue/storage, unattended worker, video processing, and 5 Shorts/day). GitHub Actions is a possible lightweight orchestration experiment only, paired with separately verified compute/storage; not a complete deployment. Cloudflare Workers is scheduler/webhook only. Oracle Always Free remains the strongest single-VM candidate but has card-verification, capacity and reclamation caveats.

**Next step:** Do not ask the user to create another account yet. Inspect the existing deployment docs and worker/pipeline implementation to estimate whether processing can be split into short tasks and determine a realistic compute/storage architecture. Keep OAuth client creation blocked until a real HTTPS callback endpoint is deployed.


## 53. Day 3 resume and repository cross-check — 2026-11-18

The user returned on day 3 and asked to finish the GTA NEXT build while checking this Control Tower throughout the work.

### Fresh user-side progress from screenshots / confirmations
- The dedicated Google Cloud project remains GTA NEXT 6 (gta-next-6).
- YouTube Data API v3 was previously screenshot-verified as Enabled.
- The user completed the Google Auth Platform branding/configuration flow for the new GTA NEXT app (app name entered as GTA NEXT 6, support email selected); the OAuth overview subsequently showed no OAuth clients configured. This is consistent with consent/branding setup being created but no client yet.
- The exact https://www.googleapis.com/auth/youtube.upload scope was visible under Your sensitive scopes in a screenshot, with description Manage your YouTube videos. The user then confirmed clicking Save. A post-refresh persistence check has not been supplied; record as user-confirmed save, not independently re-verified after reload.
- Old VKBot remains separate and must not be reused or modified.
- A YouTube Studio channel customisation screen was shown with banner art crop open. The user's accompanying note said an upload had been Private but needed to be Public; the exact item (banner vs video) is ambiguous from the screenshot. Do not infer that channel/video privacy was changed. Verify the actual video visibility separately when needed.

### Latest publishing decision — supersedes earlier preference
The user explicitly wants the GTA NEXT system to run daily without intervention and publish Public, not Private. Target remains 5 Shorts/day, USA/Tier-1 audience, quality-first, zero budget, cloud-first, and PC-independent.

This supersedes the earlier preference for human review and Private upload. However:
- Public visibility does not waive copyright/creator permission, publisher/music rights, YouTube policy, monetisation/reused-content safeguards, duplicate detection, or output-quality validation.
- The system must not publish a source with unclear rights.
- The user wants no routine daily manual approval; design a safe automated eligibility gate instead.
- Public autopublishing is a target decision, not implemented or tested. Never claim it is active.

### Fresh repository audit — 2026-11-18
Files re-opened from main:
- README.md
- docs/DEPLOYMENT.md
- app/pipeline.py
- app/worker.py
- app/config.py
- docs/AUTHORISED_MEDIA_INTAKE.md
- docs/FREE_PROVIDER_CONTROLLER.md
- .github/workflows/kaggle-worker-smoke.yml
- .github/workflows/kaggle-media-intake.yml
- kaggle-worker/README.md

Findings:
- Existing app remains a dashboard + SQLite queue + worker foundation.
- app/pipeline.py does not download, transcribe, edit or render. It waits for authorised media and activity markers.
- app/worker.py is a polling loop, not a deployed cloud service.
- README still states manual publishing and Private-only upload. These docs/settings conflict with the user's latest Public-autopilot decision and must be reconciled before implementation.
- Kaggle workflow files exist for a manual CPU smoke test and authorised-media intake. The smoke test submits a private CPU notebook and retrieves a JSON result; it is not a video-rendering pipeline.
- kaggle-worker/README.md explicitly describes the future worker as a scaffold. It does not yet render or upload videos.
- Cloudflare Workers AI is not a video renderer. Provider-controller code is policy logic, not proof of live provider capacity.
- No verified always-on, no-card, $0 compute/storage host has been established for the full five-Shorts/day workload.
- OAuth client creation remains blocked until a real hosting/callback URL exists. Do not invent a redirect URI.

### Current status
- Dedicated Cloud project: verified created.
- YouTube Data API v3: verified enabled.
- OAuth branding/consent setup: user-confirmed completed.
- YouTube upload scope: visible in screenshot; Save action user-confirmed; post-refresh check pending.
- OAuth client: not created.
- Kaggle connection/smoke workflow: exists in repository; latest successful run not verified in this audit.
- Cloud hosting/deployment: not deployed.
- Rights-cleared source ingestion: not implemented end-to-end.
- Editing/rendering: not implemented.
- Public YouTube upload/scheduling: not implemented.
- Five Shorts/day throughput: not demonstrated.

### Next action — one browser task
Test the existing Kaggle connection without exposing any secret:
https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/workflows/kaggle-connection-test.yml

Use Run workflow on the default branch and share the run result/screenshot. This checks whether the already-configured GitHub secret can authenticate to Kaggle. Do not paste the Kaggle token into chat. If this passes, run the existing Kaggle CPU worker smoke test next. A successful smoke test proves only notebook dispatch/execution/output collection—not video rendering or production capacity.

### Change log
- 2026-11-18: Resumed day-3 build; re-read the Control Tower and audited the current README, deployment notes, pipeline, worker, provider policy, authorised-media intake, Kaggle workflows and worker scaffold.
- 2026-11-18: Recorded user's latest explicit decision for unattended Public publishing, superseding earlier Private/manual preference while retaining rights and platform safeguards.
- 2026-11-18: Recorded Google Cloud/OAuth progress from screenshots and user confirmations; OAuth client remains correctly deferred until a real callback URL is available.
- 2026-11-18: Identified documentation mismatch: README and current roadmap still specify manual/Private publishing. Must reconcile before enabling automation.

## 54. Kaggle connection test screenshot — 2026-11-18

User supplied a GitHub Actions screenshot for the Kaggle connection test workflow:
- Run #4: manually triggered on main; status was Queued at screenshot time. The workflow request was accepted by GitHub.
- Run #3: green success; completed on 2026-11-16 in 32m 2s.
- Runs #1 and #2: failed.
- The screenshot does not show run #4's completion or logs. Do not mark #4 as passed based on the queued state.
- The earlier successful #3 is evidence that at least one Kaggle connection test completed successfully. The screenshot alone does not reveal the exact step outputs.

Next: open run #4 and wait for completion; inspect the job steps/logs if it fails. If #4 passes, proceed to the existing Kaggle CPU worker smoke test workflow. That smoke test checks notebook dispatch/execution and output retrieval only; it does not prove video rendering or production-scale capacity.

Change log: 2026-11-18 — recorded screenshot evidence for Kaggle connection workflow runs #1–#4; run #4 queued, run #3 successful, #1–#2 failed.

## 55. Test duplication check — 2026-11-18

User correctly questioned whether most tests have already been run. Reconcile the existing evidence before requesting any new runs:

### Already completed / verified from Control Tower and screenshots
- Dedicated GTA NEXT 6 Google Cloud project created and isolated from the old VKBot project.
- YouTube Data API v3 enabled in GTA NEXT 6.
- OAuth branding/consent configuration entered for GTA NEXT 6; OAuth overview showed no OAuth clients.
- Exact `youtube.upload` scope appeared under Sensitive scopes; user confirmed Save. Post-refresh persistence was not independently verified.
- Kaggle connection test workflow exists. Run #3 is green/successful (32m 2s); runs #1 and #2 failed; run #4 was queued in the latest screenshot. Do not rerun the connection test just to repeat it; first inspect run #4's final state.
- Existing workflows visible in Actions include Kaggle authorised media intake and Kaggle CPU worker smoke test. Workflow existence is not proof of a successful run.

### Still not proven by those tests
- Kaggle CPU worker smoke-test success/result (unless an existing Actions run can be found and inspected).
- Video download/ingest from a rights-cleared source, transcription, clip selection, editing, captions, FFmpeg render, output validation.
- OAuth client creation, channel authorization/token refresh, actual YouTube upload, public visibility, scheduled publishing.
- End-to-end unattended daily operation, retries/alerts/recovery, and five Shorts/day capacity.

### Corrected next action
Do not blindly launch another test. First inspect the existing GitHub Actions history for **Kaggle CPU worker smoke test** and **Kaggle authorised media intake**. Reuse any successful run and inspect its job steps/artifacts. Only rerun a specific test if no relevant successful evidence exists or the implementation/configuration has changed. For connection test #4, inspect its current completion status before deciding whether a rerun is needed.

Change log: 2026-11-18 — added test-duplication checkpoint after user queried whether tests had already been run; future work must inspect existing runs before spending time/compute on repeats.


## 56. Cross-verified day-3 status — 2026-11-18

This section supersedes the pending-test statements in sections 54–55 wherever newer GitHub evidence below is available.

### Tests checked directly in GitHub Actions

| Test | Latest evidence | Correct status | What it proves |
|---|---|---|---|
| Kaggle connection test | Run #4, run ID 44244118444, completed successfully on main | **Passed — do not rerun** | GitHub Actions installed the Kaggle CLI and the step "Verify Kaggle authentication" passed |
| Kaggle CPU worker smoke test | Run #1, run ID 43870407235, completed successfully on main | **Passed — do not rerun** | Private CPU-only Kaggle notebook submission, wait/poll, output collection and artifact upload all passed |
| Kaggle authorised-media intake | Workflow file exists; no run for this workflow appears in the latest 100 Actions runs inspected | **Not run / not proven** | Do not describe authorised media intake as operational |
| CI | Latest run #125, run ID 44244388236, completed successfully | **Passed** | Repository CI passed; this is not an end-to-end video test |

Evidence links:
- Kaggle connection test #4: https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44244118444
- Kaggle CPU worker smoke test #1: https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/43870407235
- Latest CI #125: https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44244388236
- Actions workflow list: https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions

### User-reported upload milestone

- User reports that one Short has already been uploaded automatically and successfully.
- In the same project history, the user reported that the upload appeared as Private and wanted Public instead. Treat this as a successful single-upload test only; do not count it as proof of Public publishing, recurring automation, or five-per-day capacity.
- The precise upload run/log and current video visibility have not been independently checked through YouTube Studio/API in this audit.
- The latest desired state remains Public autopublishing, 5 Shorts/day, USA/Tier-1 audience, zero budget, cloud execution, no daily user intervention, with rights, duplicate and quality safeguards.

### Google / YouTube setup cross-check

- Dedicated Google Cloud project GTA NEXT 6 (gta-next-6) is created and separate from the older VKBot project.
- YouTube Data API v3 is enabled.
- OAuth branding/consent setup was completed by the user.
- The https://www.googleapis.com/auth/youtube.upload scope is now visible in the Data access page under Sensitive scopes after the user's Save action; this is stronger evidence than the earlier "save confirmation pending" note.
- OAuth overview still showed no OAuth clients configured. Client creation remains deferred until a real hosting callback/redirect URL exists; do not invent one.
- No evidence of an OAuth authorization grant, refresh-token storage, or unattended token refresh yet.

### What is genuinely complete vs still pending

**Verified complete**
1. Separate GTA NEXT 6 Google Cloud project exists.
2. YouTube Data API v3 is enabled.
3. OAuth consent/branding configuration is completed.
4. YouTube upload scope is saved and visible in Data access.
5. Kaggle API authentication passes in GitHub Actions run #4.
6. Kaggle CPU notebook dispatch and output-collection smoke test passes in run #1.
7. Repository CI run #125 passes.
8. One automated Short upload is reported successful by the user; its visibility was reported as Private.

**Still genuinely pending / not yet demonstrated**
1. A free, persistent cloud host with storage and an unattended scheduler/worker suitable for daily operation.
2. OAuth client creation against the actual deployed callback URL, channel authorization, secure token storage and refresh.
3. Rights-cleared GTA source acquisition and the authorised-media intake workflow run.
4. Actual video pipeline: transcription, moment detection, vertical reframing, captions, cinematic editing, audio treatment, rendering and output validation.
5. Automated title/description/hashtag generation and duplicate prevention integrated into production.
6. Public upload and scheduling verified on GTA NEXT 6.
7. Unattended daily execution, retries, alerts, restart recovery, storage cleanup and failure handling.
8. Sustainable free capacity for five Shorts/day.
9. End-to-end rights and platform-policy safeguards before Public publishing.

### Correct next action — no more duplicate Kaggle tests

Do not rerun Kaggle connection test #4 or CPU worker smoke test #1 unless code/configuration changes or a failure requires diagnosis. Those checks have passed.

The next engineering priority is to turn the tested Kaggle notebook execution into a real, resumable authorised-media processing job and to establish the zero-cost persistent orchestration/storage layer. Before asking the user for another browser action, inspect and compare the existing free-host/provider work already in this repository. OAuth client creation must wait until the callback URL is real.

### Change log
- 2026-11-18: Cross-checked Actions API: Kaggle connection test #4 passed, including the Kaggle authentication step.
- 2026-11-18: Cross-checked existing Kaggle CPU worker smoke test #1 passed, including private notebook submission, completion wait, output collection and artifact upload.
- 2026-11-18: Confirmed no authorised-media-intake workflow run appears in the latest 100 Actions runs inspected; workflow existence is not a successful test.
- 2026-11-18: Confirmed latest CI #125 passed.
- 2026-11-18: Recorded user's report of one successful automated Short upload, while preserving the reported Private visibility as distinct from the desired Public autopublishing goal.
- 2026-11-18: Updated OAuth scope status from pending to visible/saved based on the refreshed Data access screenshot; OAuth client remains uncreated.
- 2026-11-18: Replaced the previous pending Kaggle connection/CPU smoke-test actions with the next genuine engineering dependency. No duplicate Kaggle test should be requested.


## 57. Full repository and Actions audit — 2026-11-18 (supersedes earlier incomplete status summaries)

This audit was performed against the current main branch, all 100 most recent GitHub Actions runs returned by the API, workflow YAML, open/merged pull requests, key application files, and CI job steps. The API returned 100 runs; this is not a claim that older history beyond that page was exhaustively inspected.

### A. Verified working/tested items

| Item | Evidence | Accurate status / boundary |
|---|---|---|
| Main-branch automated test suite | CI #126, run 44244750351, all steps green including `python -m pytest -q` | **Passed on main** |
| Kaggle API authentication | Kaggle connection test #4, run 44244118444; explicit "Verify Kaggle authentication" step green | **Passed**; no GPU workload |
| Kaggle private CPU notebook execution | Kaggle CPU worker smoke test #1, run 43870407235; submit, poll, collect `worker_result.json`, validate, artifact upload all green | **Passed as a smoke test**; not a video render |
| Automatic subtitle foundation | CI run 43935420019 on branch `feature/automatic-subtitles`; pytest green | **Tests passed on PR branch**, PR #15 remains open and unmerged |
| Guarded local-media clip/caption pipeline | CI run 43951457635 on branch `feature/authorised-local-rendering-with-captions`; FFmpeg install/version checks and pytest all green | **Tests passed on PR branch**, PR #16 remains open and unmerged; branch is stacked on PR #15 branch |
| Livestream URL intake / OBS feed registration | PR #9 merged; CI run 43874972021 green | **Code merged and CI passed**; not proof of a live public receiver/deployed service |
| Secure OBS RTMP ingest foundation | PR #10 merged; CI run 43876669303 green | **Code merged and CI passed**; not proof of production ingest deployment |
| Rights-gated Kaggle media intake implementation | PR #7 merged; CI #43 and fix PR #8 merged, CI #45 green | **Workflow and notebook code merged; not operationally exercised with a real authorised dataset** |
| Persistent job checkpoints / free-provider policy | PR #1 and PR #2 merged; CI #32 and #33 green | **Policy/checkpoint code merged and tested**, not live provider capacity integration |
| Main CI after this audit | Run #126 is green | **Passed** |

Useful run links:
- Main CI #126: https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44244750351
- Kaggle auth #4: https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44244118444
- Kaggle CPU smoke #1: https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/43870407235
- Subtitle PR branch CI: https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/43935420019
- Local clip/caption PR branch CI: https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/43951457635
- OBS registration CI: https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/43874972021
- OBS ingest CI: https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/43876669303
- Kaggle authorised intake CI: https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/43871206245

### B. Existing implementation — distinguish merged main from open PR branches

**Merged into main**
- FastAPI browser dashboard and SQLite job queue/background worker foundation.
- Queue status, retry/duplicate protections and waiting-for-authorised-source behavior.
- Provider-selection policy and safe-checkpoint allowlist.
- Kaggle notebook connection workflow and CPU worker smoke workflow.
- Rights-gated media-intake workflow and private CPU notebook scaffold.
- Livestream URL identification/OBS feed registration.
- Secure OBS RTMP ingest foundation.
- Resource-credit ledger foundation is NOT merged: see open PR #11.

**Implemented on open, unmerged PR branches**
- PR #15 `feature/automatic-subtitles`: subtitle sidecar/embedded-caption discovery, import, extraction, Whisper fallback, transcript persistence and clip SRT helpers. Its CI passed, but it is not in main.
- PR #16 `feature/authorised-local-rendering-with-captions`: guarded operator-staged local media processing, rights clearance checks, ffprobe/FFmpeg clip segment rendering and subtitle burn-in/caption workflow. Its CI passed, but it is not in main. It is stacked on PR #15, not directly on main; both need deliberate integration/rebase/merge review before main uses them.
- PR #17: Cloudflare D1/Worker control-plane draft, open and unmerged; a design/implementation draft, not deployed.
- PR #18: GTA NEXT Creative Intelligence Engine design, open and unmerged; design only, not an operating AI story-finding engine.
- PR #11: hybrid resource-credit ledger, open and unmerged; internal accounting foundation only, no payment or production billing.
- PR #12: Windows 7 local dashboard experiment, open and unmerged; requires local Python 3.8 and is explicitly not suitable for the user's cloud-only/no-install constraint. Do not ask user to install it.
- PR #13: reusable development-team instructions, open and unmerged; documentation, not autonomous agents.

PR links:
- https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/15
- https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/16
- https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/17
- https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/18
- https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/11
- https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/12
- https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/13

### C. Important limitations confirmed by current main code and docs

- `app/pipeline.py` on main still returns `awaiting_source`; it does not perform transcription, moment selection, clip rendering, captions, metadata, or upload.
- `app/worker.py` is a polling background-worker foundation, not a deployed always-on service.
- `app/provider_controller.py` is deterministic policy code. It does not call Kaggle/Cloudflare/Hugging Face or prove current free capacity.
- `kaggle-worker/README.md` explicitly describes a scaffold; it does not yet stage Drive/media, render video or upload output.
- The Kaggle CPU smoke notebook proves private notebook submission, wait/poll, result collection and artifact retrieval. It does not process GTA footage.
- The Kaggle authorised-media intake workflow is present but no execution for that workflow was found in the latest 100 Actions runs inspected. It still needs a real private test dataset containing a permission manifest and sample media; its success result must be inspected for `media_validated`.
- PR #16's local-media rendering code is not a Kaggle-connected production worker. The current main processing pipeline does not invoke it.
- Subtitle and rendering tests ran successfully in open PR branches, but tests are not evidence of a deployed renderer or production Shorts output.
- OBS/RTMP and livestream code merged with green CI, but no running endpoint, ingest session, capture, clip output or cloud deployment was verified.
- No main-branch implementation of automated source discovery, story selection, US time-zone scheduler, five-per-day production orchestration, or unattended YouTube publishing was verified.
- The user-reported one automatic Short upload remains a user-reported milestone. It was reported as Private; no YouTube API run or current Studio visibility readback was available in this repository audit.
- The YouTube Data API v3 and saved `youtube.upload` OAuth scope are confirmed by user screenshots recorded in earlier tower sections. OAuth client creation, channel authorization, secure refresh-token storage and automated token refresh remain unverified.
- README.md still documents manual/review-gated publishing and Private-only behavior. It conflicts with the user's newer 2026-11-18 preference for Public autopublishing. The new preference is recorded in section 3, but Public automation must remain disabled until rights gates, OAuth and end-to-end reliability checks exist.

### D. Do not repeat / do not mistake these for unfinished work

- Do not rerun Kaggle connection test #4 or Kaggle CPU worker smoke test #1 without a relevant code/config change or a failure.
- Do not rebuild dashboard/SQLite queue, provider policy, checkpoint primitives, OBS intake or Kaggle notebook submission from scratch; inspect and extend existing code.
- Do not call PR #15/#16 complete on main until reviewed and integrated. Their branch CI is already green; do not rerun just to "check again".
- Do not treat the existence of the media-intake workflow as a successful media-intake execution.
- Do not treat green CI as production deployment or as proof that an actual Short was rendered.
- Do not use the Windows 7 local setup as the production route.

### E. Correct next engineering sequence

1. Inspect/review PR #15 and PR #16 together as a stacked implementation; reconcile their branch relationship and tests, then integrate the subtitle + authorised local-rendering capability onto main safely (without merging the experimental Windows 7 branch).
2. Extend the rendering worker to run remotely using the existing Kaggle execution path, with secure staged authorised inputs and retrieved outputs; do not assume the smoke notebook already does this.
3. Run the existing Kaggle authorised-media intake workflow against a real private, permission-cleared sample dataset and inspect the artifact status. This is a genuinely untested workflow and is not a duplicate of the CPU smoke test.
4. Select/deploy a zero-cost persistent control-plane/storage solution only after reviewing the open Cloudflare draft and documented free-host constraints; no billing/card action.
5. Finish YouTube OAuth client and channel authorization once the actual callback/deployment URL exists.
6. Verify one end-to-end authorised GTA Short: source intake -> captions/transcription -> clip render -> output retrieval -> metadata -> YouTube upload. Confirm visibility in Studio/API.
7. Add the user's latest Public-publishing preference only after explicit rights, quality, duplicate, quota, OAuth and recovery safeguards are demonstrated. Then test unattended scheduling and capacity before targeting five Shorts/day.

### F. Audit change log
- 2026-11-18: Expanded the audit beyond the previous two Kaggle checks to include PR history, branch state, CI job steps, source files and workflow definitions.
- 2026-11-18: Corrected status: subtitle and local-media rendering/caption implementations exist on open PR #15/#16 branches and their CI passed; they are not merged to main.
- 2026-11-18: Confirmed PR #9/#10 OBS/livestream foundations are merged with green CI, but no deployed live ingest was proven.
- 2026-11-18: Confirmed PR #7 authorised-media intake code is merged, but its workflow has not been run against a real private authorised-media dataset in the latest 100 Actions runs.
- 2026-11-18: Confirmed current main `app/pipeline.py` remains a placeholder awaiting authorised source; no production video pipeline is live.
- 2026-11-18: Confirmed CI #126 completed successfully after the previous Control Tower update.


## Section 58 — Consolidated merged-PR audit (2026-11-18)

The dedicated [MERGE_AUDIT.md](MERGE_AUDIT.md) now records merged PRs #1–#10 individually, their exact repository contribution, explicit non-achievements, separately verified Actions runs, and a trigger-based maintenance protocol. Read that file before proposing rebuilds. The key distinction is maintained throughout: merged code is not the same as a passed workflow, deployment, or production result.

Audit maintenance rule: update the merge audit and Quick Control Tower after every material PR/commit/test/deployment/credential/provider/budget/publishing change. Record date, branch, evidence link, result, limits and next action. Do not rerun successful tests without a relevant change or failure.



## Section 59 — GTA NEXT OAuth isolation decision (2026-11-18)

**Owner decision: GTA NEXT must use a completely fresh, dedicated Google OAuth application and credentials.**

The existing Google Auth Platform branding labelled **VKBot** belongs to a separate/older program context and is NOT to be reused for GTA NEXT. This isolation is intentional to prevent configuration changes, token revocation/rotation, scope changes, redirect URI edits, account grants, or troubleshooting for GTA NEXT from disrupting another program.

### Mandatory separation rules
- Create a brand-new, dedicated Google Cloud project for GTA NEXT. Do not use the existing project `focus-union-492316-g9` for GTA NEXT, and do not modify its VKBot OAuth configuration.
- Create fresh GTA NEXT OAuth consent/branding configuration and a fresh OAuth client appropriate to the final cloud-hosted architecture.
- Use a dedicated GTA NEXT OAuth authorization grant and refresh token, explicitly authorized against the intended YouTube channel **GTA NEXT / @GTA69NEXT**.
- Store GTA NEXT credentials only in its own deployment secrets/environment. Never commit client secrets, access tokens, refresh tokens, or credential JSON to Git.
- Do not import, copy, share, rotate, revoke, rename, edit, or otherwise depend on VKBot credentials, OAuth clients, tokens, scopes, consent configuration, or redirect URIs.
- Do not alter the existing VKBot app or any other program's Google Cloud/OAuth settings during GTA NEXT setup.
- Keep the user's zero-spend rule: do not activate billing, prepay, add a payment method, or create paid resources. If fresh-project setup requires a billing action, stop and present a genuinely free alternative; never proceed without explicit owner approval.
- OAuth client creation remains deferred until the GTA NEXT hosting target and stable HTTPS callback URL are selected. Do not invent a temporary redirect URI.

### Current verified boundary
- Existing project `focus-union-492316-g9` has YouTube Data API v3 enabled and existing Auth Platform branding shows `VKBot`.
- This is historical/other-program configuration and is explicitly excluded from GTA NEXT.
- No fresh GTA NEXT OAuth project, consent screen, client, token, or channel authorization has yet been verified.
- No successful GTA NEXT YouTube API upload has been verified.

### Next steps
1. Leave the VKBot Google Cloud project and OAuth configuration untouched.
2. Decide whether a brand-new Google Cloud project can be created and YouTube Data API enabled without billing/prepayment; verify before asking the owner to act.
3. Select the zero-cost cloud hosting design and its stable HTTPS callback URL before creating the fresh web OAuth client.
4. Configure the new consent screen/client and authorize only GTA NEXT / @GTA69NEXT.
5. Verify channel identity and perform a controlled, owner-approved test upload before enabling any unattended publishing workflow.

**Change-control:** This decision overrides any earlier suggestion to inspect, reuse, rename, or adapt VKBot for GTA NEXT. Future project work must preserve this separation.


## Section 60 — 2026-11-18 live start checkpoint: OAuth handoff and publishing queue

### Today's publishing verification
- Connected channel verified through the Metricool brand record and vidIQ channel list: GTA NEXT 6 / @gta69next, channel ID `UCfCOU-kxYelUEfgMalbON_Q`.
- Metricool brand ID `8154582`, timezone `Asia/Calcutta`; scheduled-post query for 2026-11-18 00:00–23:59 Asia/Calcutta returned an empty list.
- Accurate status: **no Shorts scheduled in the connected Metricool planner for today**. This does not prove YouTube Studio's native scheduled queue is empty; that queue was not independently read. Do not claim today's five Shorts are aligned or scheduled.

### Fresh Google setup started
- A separate browser sign-in handoff was created for Google Cloud Console project creation, named for GTA NEXT. User must complete Google sign-in and save the session in the visible setup card before browser actions can continue.
- This handoff does not create a Google Cloud project, OAuth consent configuration, OAuth client, token, or YouTube channel authorization.
- VKBot project `focus-union-492316-g9` remains explicitly excluded and untouched.
- No billing, payment method, paid resource, or Cloudflare deployment action was taken.

### Engineering review checkpoint
- Re-read PR #15 and #16 and compared both branches with current `main`. Both feature branches share the old merge base `f4d8743ca0e1a6b508887622540b7bc8f7513202`; current main is 37 commits ahead of that base. PR #15 reports `mergeable=false`; PR #16 reports `mergeable=true` but is stacked on PR #15. Do not merge either blindly.
- PR #15 provides caption discovery/reuse, transcript caching, optional faster-whisper and clip-relative SRT helpers; it is not wired into the main worker.
- PR #16 adds a guarded **operator-staged local** media renderer using manual activity markers and requires reusable captions. It does not supply automatic source discovery, AI highlight detection, cloud/Kaggle rendering, or autonomous publishing. This is not yet the unattended daily system the owner requested.
- Existing PR branch CI remains the only validation evidence; no new tests were run in this review. Real authorised-media/FFmpeg playback validation remains outstanding.

### Next actions
1. Wait for the user to finish the Google sign-in handoff; then create a brand-new GTA NEXT Google Cloud project only if the flow does not require billing, card entry, or paid activation.
2. Select and verify the zero-cost hosting callback URL before creating the OAuth web client. Cloudflare Workers Free is a candidate, not yet selected/deployed; confirm account free-plan state and project limits before any remote resource creation.
3. Do not merge PR #15/#16 until a safe integration branch based on current main has been prepared, reviewed, and tested; preserve their local-render limitations explicitly.
4. Check YouTube Studio's native scheduled queue separately before making a definitive statement about all of today's scheduled Shorts.


## Section 61 — 2026-11-18 publishing-provider decision: Metricool first

### Owner direction
- Owner directed the project to use an already-authorized publishing service used previously rather than creating a fresh Google Cloud/OAuth project as the immediate next step.
- Existing Metricool brand is connected to GTA NEXT / @gta69next, channel ID `UCfCOU-kxYelUEfgMalbON_Q`, brand ID `8154582`, timezone `Asia/Calcutta`.
- Keep VKBot project `focus-union-492316-g9` and all its credentials/configuration untouched.
- Fresh GTA NEXT Google OAuth setup is **paused/deferred**, not deleted or completed. It is not currently required for scheduling manually through the connected Metricool MCP.

### Important integration boundary (do not overclaim)
- Metricool MCP is available on Free plans and can schedule posts through the connected AI client. This ChatGPT connector is not automatically callable by the repository's independent GitHub/Cloudflare worker; no worker-to-Metricool credential path has been established.
- Metricool's official plan guidance says the Metricool API is available only on Advanced and Custom plans. Do not upgrade or incur any cost under the owner's strict ₹0 rule.
- Metricool's current Free plan guidance lists up to 20 posts per month. YouTube's per-24-hour publishing ceiling (up to 10 on Free) is a separate limit; it does not override the 20-post monthly plan allowance. Five Shorts/day would require roughly 150 posts/month and therefore cannot be met through the Free plan alone.
- The existing ChatGPT-to-Metricool connector can be used for controlled/manual batch scheduling within the actual account quota, but it does not by itself prove unattended daily scheduling from our worker.
- No new Metricool post was created by this decision. The latest scheduled-post check for 2026-11-18 through 2026-11-25 returned zero posts.

### Architecture decision and next gates
1. Use Metricool as the preferred already-authorized publishing interface where its plan limits permit; do not request new Google OAuth solely to duplicate that manual scheduling path.
2. Before promising unattended five-per-day publishing, verify the actual Metricool account plan and quota in the account UI without upgrading, and establish whether a genuinely free, supported worker-to-publisher integration exists.
3. If no free worker integration and sufficient monthly quota exist, present the owner with the exact constraint. Do not silently fall back to paid Metricool API, paid automation tools, VKBot credentials, or another account's OAuth.
4. Keep the production pipeline modular: discovery/rights validation → clip selection/edit/render → output validation → publisher adapter → schedule verification. Metricool MCP is currently a ChatGPT-side adapter, not a proven worker adapter.
5. Continue engineering the source/creative/rendering pipeline and maintain the five-per-day target as the goal, but label unattended publishing as **blocked pending a free authorized publisher route** until proven end-to-end.

### Evidence references
- Metricool official plan/API guidance: https://help.metricool.com/plans-add-ons-and-api-access-explained-xux1u
- Metricool official API integration guide: https://help.metricool.com/basic-guide-for-api-integration-r97af
- Metricool official YouTube scheduling limits: https://help.metricool.com/schedule-and-publish-on-youtube-gof0k
- Metricool official MCP plan limits: https://help.metricool.com/mcp-limits-and-plan-requirements-h72jg

### Change log
- 2026-11-18: Owner selected the already-authorized Metricool connection as the preferred immediate publishing route. Corrected prior overstatement: Metricool Free monthly quota is 20 posts/month; its API is Advanced/Custom only; MCP is AI-client-side and not proven callable from our worker. Fresh OAuth setup paused pending a genuinely free route decision.


## Section 62 — 2026-11-18 latest operating preferences and correction

- Latest owner publishing preference remains **PUBLIC** (not private-first) and the target remains **five Shorts per day**, aimed primarily at the USA/Tier-1 audience. This supersedes older draft language in PR #17/#18 that says private-first or prohibits public publishing. Do not treat those older draft defaults as the current owner preference.
- Public preference does not waive rights clearance, quality checks, YouTube/Metricool policy compliance, or proof that the publishing route is authorized and working. Do not publish until source rights and destination/channel are verified.
- Correction to the immediately preceding Metricool discussion: the Free-plan YouTube daily limit of up to 10 posts/24h is not the overall plan allowance. Metricool's official Free plan currently lists up to 20 posts/month. Five Shorts/day (~150/month) is therefore **not supported by the Free monthly quota**. Do not represent the five/day goal as currently achievable through Metricool Free.
- The Metricool MCP connection remains usable from ChatGPT for posts within account limits; external worker automation remains unproven and Metricool's API requires Advanced/Custom, which is disallowed under ₹0.
- No post, OAuth client, new Google project, deployment, or media-processing test was created by this preference correction. VKBot remains untouched.


## Section 63 — 2026-11-18 source discovery and rights gate

- Completed a fresh GTA 5 / GTA Online-first source scan. No video passed the complete rights gate; the qualified shortlist is zero.
- Screened out Dope Gameplays’ 2025-09-10 GTA 5 stunt-race upload (`foZp6irOkUY`). The description claims free-use/CC licensing but prohibits re-upload as “No Copyright Gameplay”; exact permission for our edited Shorts format is unclear. More importantly, creator-level terms do not clear Rockstar’s underlying game IP for monetized use. Embedded audio/overlays were not inspected and remain unverified.
- Rockstar’s official fan policy is non-commercial in scope and provides a separate case-by-case licensing contact. Do not interpret it as blanket commercial permission.
- No source downloaded, processed or uploaded; no creator contacted. Reaction/chat timestamps unavailable.
- Detailed video, permission-by-action matrix, source links and next gate are in [GTA_SOURCE_RIGHTS_AUDIT.md](GTA_SOURCE_RIGHTS_AUDIT.md).
- Future source scans must check this log first and add candidates only when original ownership, download/edit/re-upload/monetization rights, Rockstar rights and third-party audio/visual rights are evidenced. Keep rejected leads marked excluded.


## Section 64 — 2026-11-18 18:10 Asia/Kolkata GitHub YouTube secrets and PR #17 reconciliation

- Owner reports that YouTube-related secrets were just added in GitHub repository settings. The GitHub connection cannot read secret names or values, and secret values must never be pasted into chat, committed, printed in workflow logs, or exposed in artifacts. Record this as **owner-reported / not independently verified**; do not claim OAuth credentials are valid or channel-authorized.
- Inspected `.github/workflows/`: the only workflows currently present are `ci.yml`, `kaggle-connection-test.yml`, `kaggle-media-intake.yml`, and `kaggle-worker-smoke.yml`. There is no YouTube upload/auth/smoke-test workflow and no evidence that GitHub Actions currently consumes the newly added YouTube secrets. The current CI workflow only installs Python/FFmpeg and runs pytest.
- `docs/AUTHORISED_MEDIA_INTAKE.md` documents the direct YouTube publisher as an application-runtime environment-variable integration. Adding repository Actions secrets alone does not inject them into a deployed runtime or establish a publishing path.
- PR #17 is **merged** into `main` (merge time 2026-11-18 11:29:47 UTC / 16:59:47 IST). The main-branch CI run [44295207875](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44295207875) completed successfully at 11:30:23 UTC. This is a repository test result, not a deployment or live YouTube upload.
- Open PRs at this audit: #11, #12, #13, #14, #15, #16, and #18. PR #15 (subtitles) and stacked PR #16 (local authorised rendering/captions) remain Draft and must be reviewed/integrated in dependency order. PR #12 Windows 7 local setup remains out of scope.
- Existing project decision to prefer the already-authorised Metricool route for immediate controlled scheduling remains in the detailed history; Metricool Free is limited to 20 posts/month and its MCP connection is not proven callable by an independent worker. The five/day unattended goal is still blocked. Do not silently switch to a new GitHub Actions OAuth uploader just because secrets exist.
- **Next safe step:** identify only the *names* of the configured GitHub secret keys (never their values), compare them against the expected names in `docs/AUTHORISED_MEDIA_INTAKE.md`, and confirm whether the owner intends to resume direct YouTube OAuth publishing rather than the previously selected Metricool-first path. Then add a minimal, non-publishing credential/channel-readback validation only if it can run without printing credentials and after the intended channel is confirmed. No upload, schedule, public-autopublish, cloud resource, billing, or paid service is authorized by this checkpoint.
- **Current honest status:** PR #17 merged and main CI green; YouTube secrets are owner-reported but unverified and unused by any current workflow; no verified live OAuth/channel readback, deployment, unattended scheduler, or five-per-day operation.


## Section 65 — 2026-11-18 independent GitHub merge/code and account-status reconciliation

- GitHub confirms PR #17 merged into main at 2026-11-18 11:29:47 UTC (merge commit `75631e433114306d33266a36b0bc1794064c7113`). The merge contains 29 changed files, including allowlisted local media intake, basic FFmpeg rendering, YouTube OAuth/publisher modules, and a Cloudflare D1 metadata Worker prototype.
- PR #17 CI passed on [run 44295040827](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44295040827); post-merge main CI passed on [run 44295207875](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44295207875). The main Python suite currently contains 37 test functions across eight test files. These are code-test results only.
- Verified capability: operator-supplied allowlisted media with six explicit creator/game-publisher/third-party rights attestations, ffprobe/SHA-256 checks, basic center-cropped 9:16 H.264/AAC rendering, review manifest, and a gated YouTube Data API publisher with channel/visibility readback code and a local duplicate/daily ledger.
- Limitations: no independent legal verification, no automatic source download/highlight selection, no animated captions/cinematic editing in this renderer, no real OAuth/channel readback, no live upload, and no deployed persistent cloud worker/storage/scheduler. Public requires both global and per-clip gates and remains disabled by default.
- Security note: `app/youtube_auth.py` uses localhost InstalledAppFlow and prints the refresh token to stdout. Do not execute it in GitHub Actions or another log-capturing workflow. Redesign secure browser-based token handoff before use.
- Current workflows: CI plus three Kaggle workflows only; none consumes YouTube secrets or schedules YouTube publishing. The user-reported repository secrets are not readable through the GitHub connection.
- Current PR state: #11–#16 and #18 remain open; #17 is merged. PR #16 is stacked on #15. PR #15/#16 branches are stale relative to main (compare reports main 84 commits ahead); do not merge blindly. PR #18 is a draft design branch, also stale relative to main. The separate `work/free-cloud-worker-integration` branch has 5 commits ahead/84 behind main and no PR.
- Google Cloud reconciliation: the Quick Control Tower records `gta-next-6`, YouTube Data API v3, OAuth branding/consent and `youtube.upload` scope as completed. The detailed tower contains older statements that the fresh project was not yet verified. GitHub cannot inspect Google Cloud; classify the newer account milestones as owner-recorded until a safe console readback is available. Keep VKBot project untouched.
- No tests were rerun, no secrets were read, no OAuth was attempted, no cloud resource/deployment was created, and no media was downloaded or uploaded during this audit.
- Next: reconcile Google Cloud status in the two towers; redesign OAuth for browser/cloud operation without printing tokens; resolve stale PR #15/#16 dependency; then test one properly authorized sample through intake/render/dry-run before any live upload.


## Section 66 — 2026-11-18 repository cleanup and source-of-truth consolidation

- Reclassified this 100 KB document as historical detail/evidence, not the live operational source. The concise `GTA_NEXT_CONTROL_TOWER.md` is the first-read current source; historical sections below/above may contain superseded decisions and must not be followed without live reconciliation.
- Closed, without merging, obsolete PR #11 (customer credit ledger), #12 (Windows 7 local setup), #13 (generic reusable team framework in this product repo), and #14 (duplicate `PROJECT_STATUS.md`). Their branches remain as recovery/history references; no branch deletion was performed.
- Updated the root README to remove local setup as user guidance and clearly distinguish merged foundations from unbuilt cloud/autopublishing capability.
- Retained PR #15/#16 for corrected subtitle/rendering integration, PR #18 as future design only, Kaggle as the existing batch-worker candidate, Cloudflare as metadata-only prototype, and OBS/RTMP as optional undeployed live-source intake. None has a verified stronger replacement yet.


## Section 67 — 2026-11-18 live publishing route and unattended-trigger audit

### Channel and Metricool evidence
- The connected Metricool brand was read successfully and its YouTube network ID matches GTA NEXT 6: `UCfCOU-kxYelUEfgMalbON_Q`.
- Metricool's published-video analytics includes Short `cDme_9z3GC8`, “2 DAYS LEFT… VICE CITY IS CALLING 🌴 | GTA NEXT”, with the returned publish timestamp `2026-11-17 12:05:41`.
- Metricool's scheduled-post query returned zero entries for 2026-11-18 through 2026-11-26. No post was created, updated or scheduled in this audit.
- This confirms the existing Metricool account is connected to the channel and sees the published Short. Prior workflow notes record MP4 transfer and a Short queue in Metricool. It is the existing authorized route to preserve; however, analytics visibility alone does not conclusively prove which exact Metricool action submitted the upload.
- Metricool Free allows 20 published posts per calendar month; the current target of five/day is about 150/month. Metricool Free cannot satisfy the full volume. Metricool API access is limited to Advanced/Custom, while Metricool MCP is available on Free but still respects the same 20-post cap. Do not upgrade or suggest a paid workaround under the ₹0 rule.
- References: https://help.metricool.com/main-differences-between-free-and-paid-plans-bl0v9 ; https://help.metricool.com/plans-add-ons-and-api-access-explained-xux1u ; https://help.metricool.com/mcp-limits-and-plan-requirements-h72jg

### Repository automation findings
- Current `main` direct YouTube API adapter is a separate implementation from the already-connected Metricool route. It has no verified real OAuth/channel readback or production upload; it uses a local SQLite daily cap/idempotency ledger, not a distributed cross-run ledger.
- Current GitHub workflows are CI and three manually dispatched Kaggle workflows. No daily YouTube publishing schedule exists; no current workflow consumes YouTube OAuth credentials.
- Kaggle worker scaffold and smoke notebook do not render or upload. Cloudflare Worker/D1 remains an undeployed metadata-only prototype with no Cron handler, durable media storage or Kaggle bridge.
- Source-rights audit still has zero qualifying GTA gameplay sources. Do not use public gameplay/trailers or rejected candidates to meet volume targets.
- Cloudflare Workers Free documents Cron Triggers and a 10 ms CPU limit per invocation; this is suitable only for lightweight orchestration, not video processing. Private GitHub Actions usage beyond included allowance can be billed. Kaggle free notebook hardware/session access is not an always-on SLA or guaranteed capacity signal.
- References: https://developers.cloudflare.com/workers/platform/limits/ ; https://docs.github.com/en/actions/concepts/billing-and-usage ; https://www.kaggle.com/docs/notebooks

### Work record
- Created Issue #19 as the engineering/Copilot handoff for the unattended daily trigger: https://github.com/bloodymarry536-svg/youtube-clipping-factory/issues/19
- Added two independent audit comments to Issue #19: repo workflow/publisher/Kaggle/Cloudflare/rights findings, then Metricool connection, first-Short analytics and Free-plan limits.
- Created documentation-only PR #20 on branch `ops/gta-next-automation-readiness-2026-11-18`, updating both Quick Control Tower and this detailed tower. PR: https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/20
- PR #20 was reviewed as a two-file documentation-only patch, marked ready, and squash-merged on 2026-11-18. Merge commit: `a6013d66fd85cc00e68b543f019e3f8b649bc102`. It contained no runtime code changes; no code test rerun was needed.
- `MERGE_AUDIT.md` Section 10 records the merge evidence and confirms no workflow, secret, OAuth, billing, Cloudflare, Kaggle schedule, media or publishing changes were made.
- Issue #19 is currently unassigned; the GitHub connector has no Copilot assignment action. The native “Assign to Copilot” action must be clicked in the GitHub issue UI if the user wants Copilot Agent to take it. No Copilot coding-agent run/branch/PR has been observed yet.

### Current decision
- Preserve Metricool as the existing authorized publishing/analytics path within its Free limits.
- Do not add a recurring GitHub Actions schedule while private-repository overage exposure is unverified.
- Investigate Cloudflare Free Cron as a possible lightweight trigger and Kaggle as the batch worker, but keep it design/local-test only until the real dispatch/result adapter, secure token handoff, persistent shared five/day ledger, account-specific free-capacity evidence, and rights-cleared media are proven.
- No workflow was dispatched, no secrets were read, no OAuth was attempted, no Cloudflare resource was created/deployed, no billing setting changed, no post was scheduled, and no Public autopublish flag was enabled.


## Section 68 — 2026-11-18 native Kaggle scheduler discovery

- Kaggle's official Notebooks documentation supports time-based automatic scheduling at daily, weekly or monthly frequency. The control is in the Notebook Editor/Viewer Settings → Schedule a notebook to run. Official source: https://www.kaggle.com/docs/notebooks
- Kaggle's official CLI documentation supports Kaggle Secrets configured in the Notebook UI (Add-ons → Secrets) and read at runtime via `UserSecretsClient().get_secret("LABEL")`. Secret values are not included in `kernel-metadata.json`. Official source: https://github.com/Kaggle/kaggle-cli/blob/main/docs/kernels.md
- **Architecture decision update:** test native Kaggle notebook scheduling before implementing a separate Cloudflare Cron or recurring GitHub Actions trigger. A private Kaggle notebook may combine daily scheduler + batch processing worker, removing the need for an external scheduler and recurring GitHub Actions runner.
- Initial notebook code can be pushed through the already-tested Kaggle CLI workflow; after the first code push, attach required secrets in Kaggle UI and configure the schedule in Kaggle UI. Verify that the scheduled run retains attached secrets before any live publishing.
- This does not make the pipeline production-ready: current Kaggle worker is still a smoke-test scaffold, no video render/upload notebook exists, no real YouTube OAuth token/channel readback has been tested, and no eligible GTA footage is approved.
- The notebook must preserve six rights attestations, source SHA-256 verification, quality approval, expected channel ID verification, YouTube upload readback, durable duplicate/retry/day-cap logic and safe stop on no eligible media.
- Kaggle's published notebook resource details include 12-hour CPU/GPU sessions and 20 GB saved output; free capacity is not guaranteed and account-specific scheduling limits must be checked. Do not claim an SLA or unlimited compute.
- Cloudflare Workers Free Cron remains a lightweight fallback if Kaggle scheduling proves insufficient; GitHub Actions remains suitable for initial CI/code push only, not a daily runner unless the account's free allowance and hard-stop budget are verified.
- No Kaggle schedule was created/enabled and no secret was read or changed in this audit.


## Section 69 — 2026-11-18 YouTube Data API upload quota clarification

- Google's current YouTube Data API documentation reflects the granular quota model: `videos.insert` has a separate default 100-calls/day bucket and costs 1 unit per upload; other endpoints use a separate 10,000-unit/day allocation.
- Five Shorts/day is within the default upload-call bucket, provided the actual Google Cloud project's Quotas page still shows the default allocation. Do not use the older 1,600-units-per-upload assumption.
- This makes the existing direct YouTube API adapter quota-plausible for the target volume and is a possible complement to Metricool Free (20 published posts/month). It does not prove the adapter works in production.
- Remaining blockers for direct API: secure refresh-token setup in the worker, real expected-channel readback, persistent available media worker, durable cross-run duplicate/day-cap handling, eligible rights-cleared media, and end-to-end live tests.
- Official sources: https://developers.google.com/youtube/data/reference/rest/v3/videos/insert ; https://developers.google.com/youtube/data/getting-started ; https://developers.google.com/youtube/data/revision_history
- No quota setting or OAuth credential was changed/read during this audit.


## Current status pointer — 2026-11-21

The detailed historical log above is retained as evidence and may contain superseded status statements. For current operational decisions, use `GTA_NEXT_CONTROL_TOWER.md` (live PR matrix and build order), `TARGET.md` (current beta requirements and resolved D1), `README.md` (current capabilities), and `GTA_SOURCE_RIGHTS_AUDIT.md` (source eligibility). The 2026-11-19 proposal to clip any submitted YouTube link without an eligibility check is superseded: links may be accepted for preview/metadata, while capture/edit/re-upload requires owner-created media, creator authorisation, a suitable licence or another documented lawful basis for the intended use. PR #28 is the current B6 text-only candidate; it is not merged, does not upload, and its temporary workflows require removal before merge. No study-branch files were changed.
