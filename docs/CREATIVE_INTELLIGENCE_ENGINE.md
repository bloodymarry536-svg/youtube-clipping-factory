# GTA NEXT Creative Intelligence Engine

Status: design foundation only. No scraper, browser agent, paid API, video downloader, publishing workflow, or scheduled automation is enabled by this document.

## Product objective

Build a repeatable, rights-first creative improvement loop for GTA NEXT. The system should help plan three distinct Short objectives:

1. Reach: attract new viewers with a clear first-second hook and strong discovery value.
2. Engagement: invite meaningful comments, discussion, likes, and shares.
3. Subscribers: give viewers a reason to return for a recognisable recurring series.

The starting editorial mix is one Short per objective (balanced). This is an experiment, not a permanent ratio. Reallocate only after enough channel data supports a change.

## Creative standard

Brand direction: hybrid cinematic + Vice City-inspired neon accents, with a consistent original GTA NEXT identity. Do not imitate Rockstar logos, protected game typography, characters, or footage.

Production rules:
- Hook is understandable in the first second; avoid long logo intros.
- Typography is part of the scene, not a static subtitle layer: kinetic headline words, deliberate reveal, scale and position changes, restrained glitch/flash accents.
- Text timing follows narration and musical beats.
- Use motion-matched cuts, colour continuity, and audio bridges to make shots feel connected.
- Change the visual meaningfully every 1–3 seconds when the story benefits; do not cut merely to hit a quota.
- Keep dialogue intelligible; duck music under speech.
- Use a clear narrative payoff and an appropriate CTA.
- Maintain a consistent colour palette, type hierarchy, safe margins, and ending identity.
- Quality beats volume. No daily quota should force a weak or uncleared video.

## Intelligence loop

### 1. Discover
Collect public, accessible signals about GTA topics, upcoming events, audience questions, creator formats, and platform trends. Prefer official announcements for factual game claims. Record source URL, publisher/creator, publication date, access date, and the exact observation.

### 2. Rights and provenance gate
Research is not a licence. Never download, edit, re-upload, or monetize third-party footage, music, images, or scripts without evidence of permission covering each intended use. A public video, a "no copyright" title, or creator permission alone may not clear publisher-owned game assets, music, mods, or third-party overlays. Exclude unclear sources from production. Keep a rights ledger for source, owner, permission evidence, allowed uses, attribution, territory, expiry, and reviewer decision.

### 3. Analyse
For each reference, record only observable creative characteristics:
- Opening hook type and time-to-hook
- Story structure and information density
- Shot length and transition type
- Typography style, timing, and legibility
- Sound design and music dynamics
- Curiosity gap, payoff, and CTA
- Public performance signals, when reliably visible
- Limitations and confidence in the observation

Do not infer private analytics or claim causation from views alone. Treat a high-performing example as a hypothesis, not a recipe.

### 4. Plan
Produce three briefs per content batch: reach, engagement, subscriber conversion. Each brief includes audience, objective, factual premise, hook, beat sheet, narration, visual plan, on-screen text, sound plan, CTA, rights status, and success metric.

### 5. Produce and quality-check
Use original scripts, original/cleared assets, and the channel's visual system. Before approval, check:
- First-second hook clarity
- Narrative coherence and payoff
- Motion and colour continuity
- Text/narration/music synchronisation
- Audio intelligibility and clipping
- Mobile-safe text and pacing
- Factual accuracy and source citations
- Rights ledger complete
- Platform aspect ratio, duration, title, description, and disclosure requirements

A failed check returns the asset to edit; it does not auto-publish.

### 6. Measure and learn
After publication, collect available YouTube Studio metrics at consistent intervals. Separate results by objective:
- Reach: shown in feed, viewed vs swiped away / stayed to watch, engaged views, unique viewers.
- Engagement: likes, comments, shares, and relevant interaction rate.
- Subscriber conversion: subscribers gained and subscribers per 1,000 engaged views.
- Supporting diagnostics: average view duration, average percentage viewed, retention curve where available.

Compare against the channel's own baseline and similar-format videos, not arbitrary viral benchmarks. Account for sample size and topic differences. Store a hypothesis, change made, result, and confidence. Never claim that one edit caused a performance change without sufficient evidence.

## Proposed data records

- `research_item`: id, topic, source_url, source_type, creator, published_at, observed_at, summary, creative_observations, confidence, factual_sources.
- `rights_record`: research_item_id, rights_holder, permission_evidence_url, download_allowed, edit_allowed, reupload_allowed, monetization_allowed, attribution, third_party_assets, reviewer_status, notes.
- `creative_pattern`: pattern_id, description, objective, examples, evidence_count, confidence, last_reviewed.
- `video_brief`: id, objective, audience, premise, hook, beat_sheet, script, visual_plan, text_plan, audio_plan, CTA, rights_status, target_metrics.
- `video_result`: video_id, brief_id, published_at, objective, metrics_snapshot, measurement_window, lessons, next_test.
- `brand_rule`: typography, palette, motion, transitions, audio, safe_margins, logo_usage, version.

## Automation boundaries and cost policy

- ₹0 user-spend policy: no paid APIs, subscriptions, browser credits, cloud compute, top-ups, or auto-reloads.
- Free-tier quotas must be checked and respected; pause on exhaustion. No paid fallback.
- Use public APIs, official exports, and permitted public pages where possible. Respect robots.txt, terms, rate limits, copyright, and privacy.
- Do not scrape private accounts, bypass access controls, harvest personal data, or automate engagement.
- Do not download third-party videos as a research shortcut.
- Keep research and production separate: research observations do not become media assets.
- No automatic public publishing. All uploads default to Private; owner approval is required before public release.
- Store only necessary metadata and source references. No raw video/audio/transcripts in the control-plane database.
- Keep secrets out of code, browser-visible JavaScript, logs, and prompts.

## Phased implementation

### Phase 0 — manual/low-cost validation
Create research reports, briefs, rights checks, and a learning log. Use the existing daily GTA source-discovery automation as a separate rights-screening input. It is not yet the Creative Intelligence Engine.

### Phase 1 — data model and dashboard
Add schema and a small dashboard for research items, rights decisions, briefs, brand rules, and performance snapshots. Reuse the existing Cloudflare Free control-plane proposal only after a separate deployment approval. No media storage in D1.

### Phase 2 — research adapters
Add compliant adapters for official news feeds, permitted public metadata, and creator-provided sources. Each adapter must document terms, rate limits, provenance, and failure handling. Do not implement generic unrestricted scraping.

### Phase 3 — analytics learning
Import YouTube Studio exports or use an authorised API integration. Build objective-specific baselines and recommendations. Keep recommendations explainable and reviewable.

### Phase 4 — production integration
Connect approved briefs to the local authorised-media pipeline. Require a complete rights ledger and human quality approval before upload.

## Acceptance criteria

- Every research claim has a traceable source and observation date.
- Rights status is explicit; unknown means excluded from production.
- Each batch contains distinct reach, engagement, and subscriber briefs.
- Brand rules are versioned and applied consistently.
- Performance recommendations cite the metrics and comparison window used.
- Quota exhaustion stops the affected task without spending money.
- No public upload occurs without explicit owner approval.
- No third-party media is downloaded or reused merely because it is publicly viewable.

## Current implementation status

This file is a design specification committed on a feature branch. It does not mean the engine, scraper, analytics connector, dashboard, or automated learning loop has been implemented or deployed.
