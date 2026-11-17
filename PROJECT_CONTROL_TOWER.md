# GTA NEXT 6 — Project Control Tower

_Last updated: 2026-11-17 (Asia/Kolkata)_

This is the single source of truth for the GTA NEXT 6 build. Read this file before proposing the next task. Update it whenever a milestone, decision, blocker, or scope change occurs. Do not make the user repeat constraints already recorded here.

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
| Approval policy | Human review before upload; default visibility Private |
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
