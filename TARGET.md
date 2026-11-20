# TARGET.md — What the owner wants built

_Created: 2026-11-19 · Updated: 2026-11-21 · Owner: bloodymarry536-svg · Repo: `youtube-clipping-factory`_

> **Current rule (2026-11-21):** YouTube/Twitch URLs may be accepted for preview and public metadata. A URL, public visibility, or attribution is not permission to capture or republish. Clipping is enabled only for owner-created media, creator-authorised feeds, appropriately licensed material, or another documented lawful basis that covers the intended use. The old 2026-11-19 D1 no-check proposal is superseded.

**This file is the owner's requirement spec.** When the owner says "remember what I want", read this file first, then
[GTA_NEXT_CONTROL_TOWER.md](GTA_NEXT_CONTROL_TOWER.md) (live status) and [MERGE_AUDIT.md](MERGE_AUDIT.md) (anti-rebuild
inventory). Do not make the owner repeat the vision.

How the files relate:

| File | Role |
|---|---|
| `TARGET.md` (this file) | **What** the owner wants. Vision, constraints, open decisions, gap table. |
| `GTA_NEXT_CONTROL_TOWER.md` | Day-to-day status, tests passed, what not to rebuild. |
| `PROJECT_CONTROL_TOWER.md` | Long historical evidence (append-only, may be stale). |
| `MERGE_AUDIT.md` | What merged PRs #1–#10 actually delivered. |
| `GTA_SOURCE_RIGHTS_AUDIT.md` | Source/rights screening. Currently **zero** approved sources. |

---

## 1. The vision (owner's words, 2026-11-19, cleaned up)

An all-in-one **super app / website dashboard** for GTA 6 content:

1. **Stream Dashboard.** Opening the site shows the **top live GTA 6 streams from Twitch and YouTube right now**,
   playable in the page. The owner can **add their own links** for clipping.
2. **Clipper Engine.** It **picks the best streams by itself** and **watches the chat** beside the video.
   **Stars = hype meter.** When chat explodes, it **clips the best moment automatically**.
3. **Manual clipping.** The owner can also pick start/end timestamps by hand.
4. **Up to 50 clips from one stream**, easy to select.
5. **Auto-editor.** It edits each clip and the owner can **watch the edit happen live** on the page.
6. **Clip Garage.** A library where every clip lands. Every clip exports in **two formats: 16:9 widescreen and 9:16
   vertical** (Reels / Shorts).
7. **Autopilot.** When nobody is using it, it **creates GTA 6 shorts and uploads them automatically every day**,
   with no intervention, whether or not the owner is running anything.
8. **No sign-up / login** to use it.

### Inherited requirements (already decided earlier in this repo; still in force unless the owner overrides)

- **Channel:** GTA NEXT 6 / @gta69next, channel ID `UCfCOU-kxYelUEfgMalbON_Q`.
- **Volume and audience:** target **5 Shorts/day**, aimed mainly at a **US / Tier-1 audience**.
- **Priority:** quality over volume. A weak clip is held back, not published to hit a quota.
- **Publishing:** owner's latest preference (2026-11-18) is **Public**, with no daily manual approval. It stays
  switched off until rights, channel identity, quality, duplicate, quota and recovery checks are proven.
- **Separation:** GTA NEXT is a fresh project. Never reuse VKBot (the owner's other channel) or its Google OAuth client.
- **Style:** vertical 9:16, strong hook, captions, original edit, usually 30–45 seconds.

## 1A. BETA scope (owner decisions, 2026-11-19): build this first

**Dropped from the beta:** the live stream dashboard (item 1) and the hype-star meter. The owner does not want to spend
resources on them. They are not deleted from the vision; they can return in the advanced version.

| # | Beta task | What it means |
|---|---|---|
| B1 | **Add an external link** | The owner pastes a YouTube or Twitch link. The app can preview it and collect public metadata. Capture/clipping is available only for owner-created media, creator-authorised feeds, appropriately licensed media, or another documented lawful basis covering the intended use (D1). |
| B2 | **Find peak moments** | Detect the best moments in the video so clips start and end in the right place. Method to be chosen during build (proposal: chat replay where available, plus audio and motion energy). |
| B3 | **Viral-potential rating** | Each clip gets a score with a short reason, replacing the hype stars. It is an estimate, not a promise of views. |
| B4 | **Auto-edit** | 9:16 vertical and 16:9 widescreen, with captions and a hook. Editing choices are left to Claude. |
| B5 | **Publish** | After the owner connects YouTube and grants permission once, selected clips publish **automatically**. A **Publish button** sends a clip straight to the linked channel. Manual download also stays available. |
| B6 | **Daily niche autopilot** | If no command is received, the app makes **at least 5 Shorts a day** about the niche from news, gossip, thrilling facts and data, with strong SEO (title, description, tags), and posts them automatically. |

**Source rules for B6.** Allowed sources: authentic websites, official social-media accounts, YouTube. (Wikipedia was dropped by the owner on 2026-11-19.) Rules I propose:
- Record the source URL for every factual claim.
- State a claim as fact only when it is confirmed. Label rumours and gossip as rumours.
- Paraphrase and credit; never copy article text.
- Nothing about private individuals.
- Vary the formats. YouTube's policy treats mass-produced, template-like content as ineligible for monetisation (see below).

**Verified on official pages (2026-11-19):**
- YouTube's [`videos.insert` page](https://developers.google.com/youtube/v3/docs/videos/insert?authuser=1) (last updated 2026-10-15) says videos from unverified API projects are **not** restricted to private viewing. An earlier assumption that they would be forced private was wrong.
- YouTube's [monetisation policy](https://support.google.com/youtube/answer/1311392?hl=en) says channels must not be mass-produced, generic, repetitive or manipulative, and that reused content needs significant original commentary or substantive modification.
- YouTube [quota page](https://developers.google.com/youtube/data/determine_quota_cost): `videos.insert` is capped at 100 uploads a day, 1 unit each, so 5 a day fits.

**Not verified yet:** free text-to-speech, free footage and free AI-script options for B6; where the beta runs for ₹0 (D8); how to read Twitch chat for free.

**Advanced version (my suggestions, after the beta works):** a feedback loop that uses each Short's real views to improve the viral score; A/B testing of titles; trend discovery for B6 topics; failure alerts and automatic retries; an optional review queue switch; the dashboard, live capture and watch-the-edit-live from the original vision; more platforms (research needed first).

## 1B. Beta vs. what already exists (read this before building anything)

Checked 2026-11-19 against live GitHub: `main`, all PRs, Issue #19 and recent Actions runs. **Much of the video work is in
open PRs that are not on `main` yet.** Reuse it; do not rebuild it.

| Beta task | Already exists | Still to build |
|---|---|---|
| **B1** Link to clips | On `main`: YouTube URL parsing and session registration (PR #9). Nothing downloads a link; renderers work on files supplied by the operator. | Link preview/metadata and a compliant source-to-media handoff. Capture only owner-supplied media, creator-authorised feeds, or media whose licence/lawful basis covers capture, editing and intended publication. |
| **B2** Peak moments | Operator picks clip windows by hand. PR #18 (draft) is a design for a "creative intelligence" engine; not read in detail yet. | Automatic peak detector. |
| **B3** Viral rating | Nothing. | Scoring with reasons. |
| **B4** Auto-edit | `main`: basic 9:16 crop render. **[PR #21](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/21)** (draft): captions on the render path, CI 51 tests passed. **[PR #23](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/23)** (draft): scene-script renderer for original text/motion Shorts, plus a footage renderer with lower-thirds and optional music; CI passed. **[PR #24](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/24)** (draft, stacked on #21): adds a `POST /motion-graphics` queue route. | 16:9 export. Beta link intake feeding these renderers. Merge order and review. |
| **B5** Publish | `main`: direct YouTube API publisher with channel and visibility readback, never run live. **[PR #22](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/22)** (ready for review): durable upload ledger plus a Cloudflare D1 adapter that is not connected. The open PR branches set uploads to Public by fixed policy. | OAuth client and the one-time YouTube connect, the Publish button, auto-publish of selected clips, a real test upload. |
| **B6** Daily niche Shorts | Open PR #28 adds a source-backed, text-only niche Shorts engine, with Google News feed collection, content cards, planning, SEO metadata and rendering. Its PR reports 5/5 outputs and 32 tests; latest CI on head `847201a` passed. It does not upload, provide voice-over, or provide durable scheduling/ledger storage. | Review and remove temporary workflow triggers, verify source quality and originality, add durable scheduling/ledger and only later connect the authorised publisher. |

**Current PR review (2026-11-21):** do not merge by age or prior suggested order. PR #28 is the newest B6 candidate and has a green CI run, but is stacked on #23, includes temporary push-trigger workflows (including a secret-testing workflow), and does not publish. Remove those temporary workflows and review its sources, output quality, and durable scheduling before merge. PR #23 is the renderer base for #28 and remains draft; PR #21 is the caption integration candidate; PR #22 is an unconnected D1 ledger adapter; PR #24 is stacked on #21 and currently reports a merge conflict. PR #27 is documentation-only but contains the superseded D1 statement and must be reconciled before merge. PRs #15/#16 are legacy caption branches and should not be merged over #21. PR #18 remains design-only. The resolved D1 decision keeps link submission friction low while preserving the media-eligibility gate; no beta route may bypass it.

## 1C. Feasibility findings for a ₹0 build (checked 2026-11-19)

**Verified on official pages:**
- GitHub Pages on the Free plan is for **public repositories only**; private Pages sites need an organization on Enterprise Cloud ([GitHub plans](https://docs.github.com/en/get-started/learning-about-github/githubs-plans)). This repo is private, so a public website needs a public repo or another host.
- The same page lists **2,000 Actions minutes a month** for Free personal accounts. It does not split that between public and private repos.
- Cloudflare Workers Free: **100,000 requests/day**, **10 ms CPU** per request, **50 subrequests** per call, **5 Cron Triggers** per account ([limits](https://developers.cloudflare.com/workers/platform/limits)). Enough for a "paste a link" front door that hands work to a heavier worker. Not enough to process video.

**Reported, not official:** a developer's write-up says YouTube blocked yt-dlp downloads from a cloud/datacenter IP ("Sign in to confirm you're not a bot"), even with valid cookies, and only a paid residential proxy worked ([DEV article](https://dev.to/osovsky/i-was-building-a-cloud-video-service-youtube-turned-me-into-an-ip-trafficker-1l9o)). autoclip's own README also warns YouTube downloads sometimes hit a bot check. I could not test this from Kaggle or Actions, so the scope is unverified, but it puts **B1 for YouTube links at real risk** in a free cloud worker.

**Tested 2026-11-19 (probe run on GitHub Actions, since deleted):** yt-dlp 2026.10.26 tried to download 10 seconds of a Creative Commons video from the Blender Foundation channel on a free GitHub runner (network owner: Microsoft, AS8075). **All four YouTube client modes (default, tv, web_embedded, mweb) failed** with "Sign in to confirm you're not a bot." Caveat: the runner had no JavaScript runtime installed (yt-dlp warned), which I did not rule out as a factor. Run log: https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/44501360312

**Verified on official pages (alternatives):**
- Rockstar's [video policy](https://support.rockstargames.com/articles/200153756/Policy-on-posting-copyrighted-Rockstar-Games-material) allows gameplay videos for **non-commercial** use without spoilers, and treats earning money from the footage as commercial. It bans leaked footage, spoilers, isolated cinematics and mods. The page does not mention GTA VI. Conflict to resolve before using any real game footage on a monetised channel.
- yt-dlp's [PO Token guide](https://github.com/yt-dlp/yt-dlp/wiki/PO-Token-Guide) lists cookies and token providers as options, and warns that the account or IP can be blocked. It does not mention datacenter IPs. Using the channel's own cookies risks the channel, so it is not recommended.
- [twitch-dl](https://github.com/ihabunek/twitch-dl) (GPL-3.0) downloads Twitch VODs and clips. It states no limits on server use; **whether Twitch blocks cloud IPs is untested**.
- YouTube's [2012 Creative Commons post](https://blog.youtube/news-and-events/heres-your-invite-to-reuse-and-remix-4/) says CC BY videos can be edited and republished with credit. It does not cover third-party music, and game footage is still Rockstar's IP.

**Could not verify (official pages not reachable):** Kaggle quotas and scheduling limits (the repo's Issue #19 cites Kaggle docs for 12-hour sessions, 20 GB output and daily schedules; not re-checked), Gemini API free-tier limits, AssemblyAI free tier, and whether Twitch downloads behave differently from YouTube in the cloud.

**What this means for the build order:**
1. **B6 daily niche Shorts first.** It needs no third-party video download: original typography/motion Shorts (PR #23/#24 renderers) built from sourced facts. It is the part that can run fully unattended for ₹0.
2. **B5 YouTube connect and Publish button** next (direct API, PR #22 ledger).
3. **B1 link intake** after the owner picks a route for D9.

| # | Open decision | Options |
|---|---|---|
| D9 | **How do pasted links become video files without a paid proxy?** YouTube is **confirmed blocked** from GitHub's free runners (test above). | (a) A small helper on the owner's PC does only the download (light work; editing stays in the cloud), if the PC can run it (not verified for Windows 7). (b) Twitch links via twitch-dl, **needs a test from the cloud**. (c) Owner uploads source files (own gameplay or streams) instead of links. (d) Original-content Shorts only (B6), no third-party video. (e) Paid residential proxy, which breaks the ₹0 rule. |
| D10 | **Which free LLM writes the daily scripts?** | Free-tier limits unverified. Fallback: fixed templates filled from sourced facts, with no LLM. |

## 2. Hard constraints (never violate)

- **₹0 total cost.** No billing, no card, no paid tier, no paid fallback without explicit written approval.
  If a free limit is hit, pause rather than spend.
- **Potato PC (Windows 7, low power).** The owner's PC is a browser only. **No local Python / FFmpeg / Docker / editing.**
  All heavy work (download, transcribe, edit, render) runs in the cloud.
- **Runs without the owner.** The user's PC and home internet must not be dependencies.
- **No secrets in chat or Git.** Never ask the owner to paste passwords, tokens or client secrets.
- **Don't claim done until verified** (a real run, commit, deployment or upload), not just green CI.
- **GitHub is the owner's chosen home** for this project (moved here from the original plan because of the PC and budget).

## 3. How this vision relates to what is already in the repo

The repo was built around a **narrower, rights-first goal**: *5 Shorts/day for the GTA NEXT 6 channel from footage with
documented permission*, with the owner's PC as a control room only. That is the **Autopilot** part (item 7) of this
vision. The **live stream dashboard, chat hype meter, auto-clipper, 50-clip selection, live edit view and Clip Garage
(items 1–6) are new scope** and are **not built**.

The repo already contains reusable foundations. **Do not rebuild them:** FastAPI dashboard, SQLite job queue/worker,
rights-gated media intake, basic FFmpeg 9:16 renderer, gated YouTube API publisher, Kaggle notebook dispatch, Cloudflare
Worker/D1 metadata prototype, livestream URL registration and OBS/RTMP intake design.

## 4. Open decisions and conflicts (owner must decide; do not guess)

| # | Conflict | Why it matters | Options |
|---|---|---|---|
| D1 ✅ resolved | **Link submission vs. media capture.** A public YouTube/Twitch URL can be accepted for preview, metadata and source research, but it does not grant permission to download, record, edit, re-upload or monetise the media. | Keep link intake convenient without making arbitrary third-party capture the default. | Accept any link for preview/metadata. Enable clipping only for owner-created media, creator-authorised parallel feeds, or material with a licence/other lawful basis covering the actual operation and publication. Preserve separate game-publisher, music, overlay and third-party asset checks where applicable. Do not bypass platform access controls or download restrictions. |
| D2 | **"₹0 forever" vs. real limits.** Always-on live processing is not free anywhere reliable. GitHub Actions is not a 24/7 server; Kaggle/Colab free compute is not guaranteed; private-repo Actions minutes and R2 storage can bill past free allowances. | The repo docs say a guaranteed-zero-spend cloud pipeline is not provable yet. | Poll on a schedule and clip from VODs/short segments instead of true 24/7 live ingest. Verify account spend limits before enabling any schedule. |
| D3 | **"No login" vs. auto-upload.** Visitors need no login, but the YouTube channel must be authorised **once** (OAuth). | Auto-upload is impossible without that one-time grant. | Do the OAuth once via a secure cloud flow; store the token in Secrets. |
| D4 | **Fully automatic Public uploads.** Owner's latest preference is Public with no manual review. The repo keeps Public **disabled** until rights, quality, duplicate, quota and recovery safeguards are proven. | Prevents unreviewed or uncleared uploads. | Keep Private/review until the end-to-end tests pass, then enable Public. |
| D5 | **YouTube reused-content policy.** Minimal edits to others' footage can fail monetisation review. | Auto-clips with little added value may not earn. | Require real added value (commentary, captions, edits). |
| D6 ✅ decided | **Which game?** The repo's source policy says **GTA 5 / GTA Online first**. The new vision says **GTA 6** streams. | Decides what the dashboard searches for and which rights apply. | Owner to confirm: GTA 6 only, GTA 5 / Online only, or both. |
| D7 ✅ decided | **Which upload route?** Two exist in the docs. (a) **Direct YouTube Data API**: code exists, never run live; `videos.insert` quota allows about 100 uploads/day, so 5/day fits. (b) **Metricool**: already connected to the channel, but Free allows only **20 posts/month** and its API needs a paid plan (not allowed). | Metricool Free cannot reach 5/day. The direct API needs a one-time OAuth client and secure token storage. | Recommended in the docs' latest checkpoint: direct API for the daily autopilot, Metricool only for manual or analytics use. Owner to confirm. |
| D8 | **Where does the always-on part live?** No verified free, always-on host exists. Oracle Always Free is the best single VM but needs card verification (owner has not agreed) and can reclaim idle VMs. GitHub Actions is not a server, and this repo is **private**, so only 2,000 free Actions minutes/month. Kaggle's own daily notebook scheduler is the leading idea. | A schedule plus a worker is needed before Autopilot can exist. | Test Kaggle's native daily schedule first; keep Cloudflare Cron as a light fallback. |

### Decisions made

| Date | Decision | Notes |
|---|---|---|
| 2026-11-21 | **D1 resolved:** accept arbitrary links for preview and metadata, but never treat the link itself as capture/edit/re-upload permission. | The capture pipeline remains limited to owner-created, creator-authorised, licensed or otherwise lawfully usable media. Credit and meaningful editing do not replace rights. This supersedes the 2026-11-19 no-check proposal. |
| 2026-11-19 | **D7 decided:** publish through the direct YouTube API after the owner connects the channel once. | Metricool is not used for the daily flow. |
| 2026-11-19 | Stream dashboard and hype stars dropped from the beta. | Replaced by the viral-potential rating. |
| 2026-11-19 | Owner gave standing permission ("allow always") for routine repo work. | I will not ask before branches, pull requests or research. I will still stop for anything that costs money, anything only the owner can click (YouTube login and permission), and unverified claims. |
| 2026-11-19 | **D6 decided (niche scope):** the niche is **all of GTA, from the very first game to date**. It covers the whole GTA franchise and the GTA world, old versions included, plus GTA compared with the wider gaming world. | Replaces the "GTA 6 or GTA 5" question. Topics are not limited to one game. |
| 2026-11-19 | Wikipedia dropped as a source. | Owner: skip it. |
| open | D8 (where it runs for ₹0). | Not decided yet. |
| 2026-11-20 | **Owner asked for:** "ADAM voice" voiceover, cinematic shots, captions merged over video + voiceover, exciting script, and the upload completed. | Status of each is in section 8 below. |

## 5. Gap table: vision vs. repo (verified 2026-11-19)

Basis: all 13 `.md` files read in full, plus spot checks of the code. Confirmed directly in the code: **no scheduled
workflow** (`cron`/`schedule:` appears in none of the 4 workflows), **no Twitch/hype/chat code** in `app/` or
`cloudflare/src/`, 37 Python test functions, `app/` is ~1.7k lines. PR, CI, Kaggle and Google Cloud results below are
**as recorded in the repo's own docs** (dated 2026-11-18), not re-checked live. Google Cloud items are owner-reported.

| Vision item | Status | Evidence / what exists | What remains |
|---|---|---|---|
| 1a. Top live streams (Twitch + YouTube) | ⏸ Dropped from beta | Current dashboard (`app/templates/index.html`, 80 lines) lists jobs, not live streams. | Twitch Helix + YouTube Data API fetch, ranking, player embeds. |
| 1b. Add your own links | 🟡 Partial | YouTube Live URL registration with permission fields (`docs/LIVESTREAM_SUPPORT.md`). It only parses the URL; does not check if live or fetch anything. | Twitch links; connect links to clipping jobs. |
| 2a. Auto-pick best streams | ❌ Not started | | Ranking logic. |
| 2b. Chat watching + hype meter (stars) | ⏸ Dropped; replaced by viral-potential rating (B3) | No code. | Twitch IRC / YouTube live chat reader, message-rate + emote scoring, star UI. |
| 2c. Auto-clip on chat spike | ❌ Not started | Clip windows are **operator-selected** only. | Spike detector → clip windows. |
| 3. Manual clip by timestamps | 🟡 Partial | Renderer takes operator-selected clip windows (`app/rendering.py`, `app/pipeline.py`). | UI to pick timestamps in the player. |
| 4. Up to 50 clips per stream | ❌ Not started | | Multi-clip job model + selection UI. |
| 5a. Auto-edit | 🟡 Partial | `main`: basic FFmpeg 9:16 center-crop. Captions in draft PR #21, original motion-graphics and footage renderers in drafts #23 and #24 (see section 1B). | Merge and review those PRs; 16:9; hooks and audio. |
| 5b. Watch edit live | ❌ Not started | Queue/worker has status and checkpoints, no live progress view. | Progress streaming UI. |
| 6a. Clip Garage | ❌ Not started | Outputs go into a human review state. | Library page. |
| 6b. Export 16:9 **and** 9:16 | 🟡 Partial | 9:16 only. | 16:9 export. |
| 7a. Unattended daily run | ❌ Not started | No schedule exists. Leading candidate: Kaggle native daily notebook schedule. | Notebook worker + schedule, only after rights/OAuth/idempotency gates pass. |
| 7b. Auto-upload to YouTube | 🟡 Partial | Gated YouTube API publisher with channel/visibility readback and a local 5/day ledger (`app/youtube_publisher.py`). **Never run with live credentials.** One public Short exists on the channel (`cDme_9z3GC8`); the route that uploaded it is not identified. | Secure OAuth, real readback, cross-run duplicate/daily ledger. |
| 8. No login | ✅ Compatible | Dashboard has no user accounts. Note: the repo plan also says don't expose an unauthenticated dashboard to the public. | Decide how to protect owner controls (see D3). |
| Rights-gated intake | ✅ Built | 6 attestations, SHA-256, safe paths, probing (`app/media_intake.py`). The Kaggle intake workflow has **never been run** on a real dataset. | Real run with a cleared source. |
| Cloud worker | 🟡 Proven in part | Kaggle connection test (#4) and CPU smoke test (#1) passed (per docs). The smoke test does **not** render video; `kaggle-worker/` is a scaffold. | Real render run on Kaggle. |
| Google Cloud / YouTube API setup | 🟡 Partial (owner-reported) | Dedicated project `gta-next-6`, YouTube Data API v3 enabled, consent screen set up, `youtube.upload` scope saved. **No OAuth client created**, no token, no channel authorization. Owner says YouTube secrets were added to GitHub; unverified, and no workflow uses them. | OAuth client, secure token handoff (current helper prints the token, so never run it in Actions), channel readback. |
| Publishing route | 🟡 Undecided | Metricool is connected to the channel and shows the first Short. Free plan = 20 posts/month, API paid. | See D7. |
| Open PRs / branches | 🟡 Pending | Open: #21 (captions), #22 (upload ledger), #23 (renderers), #24 (motion graphics, stacked on #21), #18 (design draft), and the older drafts #15 and #16 (likely superseded by #21). Branch `work/free-cloud-worker-integration` has no PR. Issue #19 is the spec for the daily trigger. | Review and merge in the order in section 1B. |
| Persistent host/storage/scheduler | ❌ Not started | Cloudflare Worker/D1 is an undeployed metadata prototype. | Choose and verify a free host (see D2). |
| Approved GTA gameplay source | ❌ **Blocked** | `GTA_SOURCE_RIGHTS_AUDIT.md`: **0 qualifying third-party gameplay sources**. This does not block text-only B6 news/facts content. | Find eligible owner-created, creator-authorised or licensed media; keep source-specific checks. |

**Note (2026-11-19):** this table was first written from `main` only and missed PRs #21–#24. Section 1B is the corrected reuse map.

**Honest summary:** the repo is a tested foundation for a rights-gated Shorts pipeline. The stream dashboard, hype
meter, auto-clipper, Clip Garage and full unattended publishing are **not built**. The current B6 text-only engine is proposed in PR #28; the remaining blockers are integration, durable scheduling/storage, secure OAuth and verified publishing.

## 6. Proposed build order (cloud-only, ₹0)

_Updated 2026-11-21: B1 accepts links for preview/metadata; media capture remains eligibility-gated. See current authoritative rule and PR matrix above._

Respects the repo's "no skipping dependencies" rule. Each step is a small reviewable PR.

1. **Implement resolved D1 and verify open decisions D2–D12** against the latest feasibility notes and PR matrix. Do not reopen decisions already marked resolved.
2. **Stream Dashboard (read-only).** Top live GTA 6 streams from Twitch and YouTube, embedded players, add-your-link box.
   Pure browser + free public APIs; no clipping, no rights risk.
3. **Hype meter.** Read chat (anonymous Twitch IRC; YouTube live chat within quota), compute spike/star scores, show beside the player.
4. **Clip candidates.** Spike detector produces candidate timestamps; manual timestamp picker; up to 50 per stream. Candidates only, no downloads yet.
5. **Eligible-media clipping.** Process owner-created, creator-authorised, appropriately licensed or otherwise lawfully usable sources through intake → render; retain separate publisher and asset checks where applicable.
6. **Editor + live progress.** Reuse the renderer; integrate captions from PRs #15/#16 on top of current `main`; add progress view.
7. **Clip Garage + exports.** Library page; add 16:9 next to existing 9:16.
8. **Cloud worker on Kaggle.** Move rendering off any local assumptions; one real render run.
9. **YouTube auth + one Private upload.** Secure OAuth, channel readback.
10. **Autopilot.** Daily schedule, cross-run duplicate ledger, retries, alerts; then consider Public (D4).

## 7. Rules for any assistant working on this repo

1. Read this file, then the Quick Control Tower and `MERGE_AUDIT.md`, before proposing work.
2. Update section 5 whenever a PR merges, a test is run, something is deployed, or a status changes. Use exact words:
   planned / implemented / tested / deployed / verified operational.
3. Never add paid services, enable billing, or create paid resources.
4. Never ask the owner to install anything locally or run terminal commands; give one browser task at a time. The owner
   acts as CEO: keep explanations short, don't re-ask what is recorded here, and don't ask for screenshots when the
   connected tools can check it directly.
5. Never capture, clip or upload third-party footage unless the source-specific eligibility checks pass; URL submission, attribution or public availability is insufficient.
6. Never read, print or commit secrets. Never run the OAuth helper in Actions (it prints the refresh token).
7. Do not repeat passed tests without a relevant change.

## 8. Status log (updated 2026-11-20)

### Done and verified
- **B6 niche engine** (PR #28, draft, base = PR #23 branch): collects real GTA news items from 5 Google News RSS searches, plans 5 per day (no repeats, varied, Wikipedia blocked), builds text-only 9:16 Shorts, builds YouTube metadata (title, description with source link, tags). Verified in an Actions run: 5 of 5 videos produced, all 5 feeds returned items. 32 tests pass. Code: `app/niche/`, `config/niche_sources.json`, `.github/workflows/niche-daily.yml`, `docs/NICHE_SHORTS.md`.
- **Renderer fixes** (in PR #28): later scenes were being dropped, long text overflowed, apostrophes/quotes/% crashed FFmpeg. All fixed with regression tests.
- **Probe result:** YouTube blocks yt-dlp from GitHub Actions, so B1 (paste a YouTube link) is not viable in the free cloud (section 1C).

### Not done (needs work)
| Item | State | Blocker |
|---|---|---|
| **Upload to YouTube (B5)** | Not done. Publisher code exists (never run live); 5/day ledger in PR #22. | Owner must create the YouTube API credentials and click Allow once. I cannot do that. |
| **"ADAM" voiceover** | Not built. | ElevenLabs' billing page says the Free plan is "non-commercially with attribution" (https://elevenlabs.io/docs/overview/administration/billing). A monetised channel would need a paid plan, which breaks the ₹0 rule. I also cannot verify that "Adam" means an ElevenLabs voice. **Owner decision D11.** |
| **Cinematic shots** | Not built. | No game footage is cleared (GTA_SOURCE_RIGHTS_AUDIT.md). Only original or generated visuals are allowed. Needs a source decision (D12). |
| **Captions + voice merge** | Captions are in PR #21 (not merged). Renderer accepts an authorised audio file. | Needs the voice source (D11) and merging #21 first. |
| **Exciting script** | Today's script is the headline only. | Needs original commentary lines. A free LLM source is unverified. |
| **B1 link intake, B2 peaks, B3 viral rating, 16:9 export** | Not started. | B1 blocked for YouTube links (see above). |
| **Durable ledger** | Actions cache only. | PR #22. |
| **Daily schedule** | Gated by repo variable `NICHE_DAILY_ENABLED`. | Check Actions minutes/spend limit first (D2). |

### New open decisions
- **D11 Voice:** (a) pay for ElevenLabs (breaks ₹0), (b) a free open-source/local text-to-speech voice (quality and licence to be verified before use), (c) no voice, captions only.
- **D12 Visuals:** (a) generated motion graphics only, (b) footage the owner records or has written clearance for, (c) licensed stock/CC visuals checked one by one.

### Merge order for the owner
#22, #21, #24, #23, then #28 (remove the temporary push trigger in `niche-daily.yml` first). #27 and this status update are docs only.
