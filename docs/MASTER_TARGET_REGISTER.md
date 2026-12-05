# GTA NEXT 6 — Current master targets

Updated 2026-12-05. Sole authoritative project goals and execution order. Supersedes older plans and task assignments, not technical safeguards or file locks.

## Mission
**Ultimate objective: generate sustainable net profit.** We are building a business, not a software project. One reliable, autonomous, original gaming Shorts system is the means to achieve that objective. Preserve successful components; no unnecessary rewrites or additional paid services.

## Business priorities and decision rule
1. Qualify for and maintain YouTube monetization eligibility through original, policy-compliant content and verified rights.
2. Grow engaged viewership, retention, returning viewers and subscribers through genuinely valuable gaming content.
3. Produce consistently and reliably at low operating cost; quality and originality take precedence over upload volume.
4. Measure actual revenue, attributable expenses and net profit (revenue minus expenses), alongside audience and reliability metrics. Before monetization, track progress toward eligibility and audience growth; do not report hypothetical revenue as earned.
5. Learn from successful and unsuccessful content, then scale formats with demonstrated sustainable results. Do not assume views guarantee revenue.

Prioritize upgrades that improve monetization prospects, expected revenue, operating efficiency or essential risk control. Require evidence before claiming improvement. No paid expenditure without explicit owner approval; no shortcuts that compromise originality, rights, factual accuracy, platform compliance or channel safety.

## Business operating loop
Discover promising content opportunities → All eligible media sources → Best clips → Best editing → Verify → Publish → Measure revenue, audience response and costs → Learn → Implement → Improve → Scale.

## Niche-wide profitable opportunity discovery
Do not restrict discovery to official GTA news or one RSS/provider. Monitor the GTA 6, GTA Online and closely related gaming ecosystem for fresh credible gossip and rumours, milestones, verified new records and speedruns, breaking announcements, viral streamer moments, funny incidents, hidden mechanics and discoveries, community debates and challenges, comparisons and extraordinary gameplay feats. Expand to adjacent gaming topics only when relevant to the channel audience; do not dilute niche identity.

Use authorized public sources including official announcements, gaming news, community discussions, video metadata and reputable record sources. Rank opportunities by freshness, demonstrated audience interest or trend momentum, novelty against publication history, narrative payoff, available eligible visuals, factual confidence, monetization suitability and production cost. Treat predicted profitability as a hypothesis until real revenue and audience data exist. Verify records and milestones against credible evidence, label rumours and fan theories, avoid unsubstantiated allegations or misleading clickbait, and never treat discoverable footage as automatically licensed. Learn which opportunity categories deliver actual retention, subscribers and net profit; remember failures and explore promising alternatives. This extends the discovery design and growth backlog without changing the immediate P0 release-safety priority.

## Opportunity, viewer psychology and profit intelligence
- Opportunity intelligence: identify promising niche stories early, before saturation where possible. Rank freshness, trend acceleration, demonstrated demand, competition, novelty, factual confidence, storytelling potential and eligible media availability. Treat predicted performance as a hypothesis, not guaranteed profit.
- Viewer psychology: select a clear audience payoff for each story — curiosity, surprise, excitement, humour or learning something useful. Align the hook, script, footage, reaction GIFs, music and pacing with that payoff; deliver it honestly without deceptive clickbait or invented facts.
- Profit intelligence: after monetization, measure actual attributable revenue per video, revenue per thousand views (with the relevant platform metric and denominator recorded), production cost, subscriber conversion and net contribution. Before monetization, track eligibility progress and audience metrics rather than hypothetical earnings. Compare content categories over meaningful samples, account for uncertainty, remember failures as well as successes, and scale proven profitable formats.

Decision loop: Discover opportunities → Understand viewer psychology → Create the best eligible content → Verify and publish → Measure audience response, revenue and costs → Learn → Implement → Improve → Scale.

These are progressive enhancements to existing discovery, creative and learning capabilities, not new production release blockers. Immediate P0 originality and production integration remain first.

## Future intelligence capabilities (deferred, not new release blockers)
- Creative intelligence: learn which hooks, stories, emotions, media and edits work.
- Competitive intelligence: study successful public gaming content and adapt patterns without copying or unauthorized reuse.
- Self-healing intelligence: diagnose failures, resume verified checkpoints, retry safely and fail closed when required.
- Resource intelligence: manage quotas, storage, compute, time and costs; avoid unnecessary downloads and duplicate work.
- Experiment intelligence: test controlled creative variations, remember both successes and failures, maintain exploration, and retain improvements supported by actual data. Avoid causal claims from simple correlations.

These capabilities support the existing P0–P3 roadmap; production safety and readiness remain first.

## Approved engineering strategy — hybrid architecture
Owner decision: use the hybrid approach. Treat the existing repository as a library of proven capabilities, not an immutable architecture. Do not start a second repository or rebuild everything merely for novelty.

- Reuse proven components and successful checkpoints wherever they meet the master goals.
- Refactor inefficient or disconnected implementations; replace fundamentally flawed components when evidence justifies a better design. Architectural freedom applies on the isolated experimental branch, within existing rights, file-lock, cost and publication safeguards.
- Inspect actual dependency and execution paths before removing redundant code, modules or workflows. Prefer a single cohesive production pipeline with fewer dependencies and lower operating cost.
- Require a concrete benefit for major rewrites: improved reliability, creative quality, originality, maintainability, monetization prospects or cost. Compare against the working baseline through tests and real outputs; retain rollback capability.
- Follow the current P0–P3 priority order rather than implementing the entire backlog simultaneously. Preserve working production until a verified replacement is explicitly approved. Do not weaken gates, modify protected files without authorization, incur paid charges, merge or publish without explicit owner approval.

Mandatory agent workflow: read AGENTS.md and the latest version of this master register before every new repository task or resumed implementation session. Use current goals and verified evidence rather than stale prompts or historical assignments. After meaningful work, update the existing milestone status, exact commit/evidence, blockers and next action here; do not accumulate conflicting plans. If documentation conflicts with verified code or safety requirements, resolve the discrepancy explicitly before risky changes. Sustainable net profit remains the ultimate objective.

## Current baseline
- Active branch: experiment/creator-quality-v2, draft PR #95. V1+ PR #94 previously promoted; main remains separate.
- PR #95 commit 4685abe0: CI #936 passed (run 47472307896). Codex reported three autonomous GTA Online private renders with fresh Commons footage, source-grounded scripts, measured captions, timed GIFs, full CTA, checkpoints and cross-run script/shot fingerprints. Owner approved overall creative quality but noted footage feels off from a GTA perspective. Independent playback by this assistant not performed. Do not repeat the completed three-video milestone without a specific defect.
- V1 live defect: the owner reported substantially repeated scripts and footage. P0 originality is implemented on the isolated, production-derived branch `experiment/production-originality` at `a5cd219`. The build checks historical event identity and narration before accepting a candidate, checks the final story timeline, and skips publishing when no candidate passes originality. Reservation persists the evidence, and the publisher rechecks it before contacting YouTube. Existing rights, checkpoint, readback and uncertainty safeguards still apply. The production public workflow on main currently uses manual dispatch.
- Verification at `a5cd219`: GitHub CI run 47480194776 passed 404 tests and both separate CLI smoke tests. The timeline check detected resized, re-encoded and 0.25-second-trimmed versions of all three saved GTA previews. All three pairwise comparisons between distinct originals passed. The journal has exact SHA-256 records for ten archived V1 uploads, plus entries from subsequent runs. GitHub blocked archive downloads, so historical narration and perceptual evidence remain unavailable for those uploads. [Production change](https://github.com/bloodymarry536-svg/youtube-clipping-factory/commit/a5cd219dbfde5ebb2272d65bf6fd2ebb0bb2b1e0) · [CI run](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/47480194776)
- P0 creator handoff rehearsal at `eb5ea9d` on `experiment/production-originality` uses PR #95's manifests and checkpoints, the production event/script/timeline comparator, and the actual publisher's private dry-run request builder. From that worktree, run `python -m app.niche.creator_rehearsal --manifest <manifest_reviewed.json> --creator-ledger <history.json> --history <production-history-snapshot.json> --out <scratch-directory>`. The creator ledger supplies the original evidence for older manifests. New manifests carry the original headline and summary. Rehearsal uses a separate atomic journal that the live loader refuses, and live reserve/publish reject the rehearsal bundle.
- Offline rehearsal against production journal revision `6e6e0f3` rechecked all three saved scripts against their source excerpts, the final MP4 checksums, 15 credited Commons extract checksums and attributions, 1080×1920/60 fps streams, CTA timing, and audible audio. The off-road Short passed and rebuilt byte-for-byte from its cached visual, CTA, narration, caption, and music inputs. A separate process blocked its repeat by source URL and its re-encoded, trimmed copy by timeline. The event gate held the snowfall and museum stories on shared evidence; those outcomes need review before release. The rehearsal verifies declared provenance and credits; independent commercial rights, semantic shot fit, and baked-in subtitle rejection remain release checks. No new service or historical artifact fetch was needed. [Production rehearsal](https://github.com/bloodymarry536-svg/youtube-clipping-factory/commit/eb5ea9d) · [CI](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/47481152020)
- No V2 live upload or actual audience-learning result established. Preview rights/release restrictions remain active.
- Preserve all existing recovery tags, including 1ST-CHECKPOINT, before-experiment, 2ND-CHECKPOINT-V2, 3RD-CHECKPOINT-V1-PLUS and both pre-unification safety tags from PR #95. Preserve successful experimental revision before risky changes.

## Active execution order
1. P0 — Production originality: integrate existing story, script/sentence and perceptual footage/timeline comparison into the actual scheduled publishing path. Compare with durable historical publication records, including V1 where evidence exists; reject near-duplicates, minor rewrites and re-encodes. Never invent missing history. Skip publishing when no original candidate passes. Preserve pre-upload reservation, atomic state, readback and uncertain-upload protection.
2. P0 — Production integration: reuse PR #95's working stages, provision free/local writer runtime and required models for unattended operation; verify rights/credits, grounding, relevance, embedded subtitle rejection, persistent state, audio and quality gates. Keep preview restrictions intact until authorized release. Reconcile main explicitly, not wholesale replacement without review.
3. P1 — Controlled release: checkpoint, production-equivalent test, green relevant CI and owner approval, then controlled live upload with YouTube readback. Promote verified system into main and retire redundant workflows after checking dependencies and rollback. One production pipeline. No merge or publication authorized by this document.
4. P1 — Learning: persist owner feedback, published-video features and authorized real analytics. Use observed retention and engagement to improve progressively; distinguish feedback from measured audience learning.
5. P2 — Deferred gaming media director: combine approved local B-roll, Drive, Coverr, Pexels, Commons and permission-cleared gaming footage. Rank action, gaming aesthetic, emotion, story relevance, rights, freshness and visual quality together. No provider exclusivity or mandatory low-quality fresh clips. Test eligible downloads before integration; authentic GTA gameplay availability from Commons/Coverr unverified. See GAMING_MEDIA_UPGRADE_NOTES.md.
6. P3 — Growth: improve hooks, emotional reaction variety, cinematic editing, music, SEO, thumbnail composition and retention based on evidence. Flow is a visual benchmark, not a paid dependency.

## Creative contract
- Simple spoken language, one surprising insight per beat, make viewers feel smart. Fact-grounded, original scripts; preserve attribution and uncertainty, avoid promotional filler and repeated wording.
- Video > GIF > image. Continuous relevant moving background; preserve authentic permitted event footage, emotion and audio where appropriate. Clearly label illustrative footage; never imply real-world clips are GTA gameplay.
- Small contextual floating emotional GIFs, ideally 4–6 when natural, about 15% and maximum 20% total screen area, typically 0.8–2 seconds. Protect captions, subjects and authentic action; no forced count or decorative gimmicks.
- 1080x1920 60fps; aspect-preserving composition, intentional archival framing allowed, no unintended borders/stretch. Reject irrelevant, excessively dark, subtitle-contaminated or poor-quality clips. Diverse action-matched shots, not recycled cuts.
- Measured 1–2-word captions (3 when necessary); dynamic emphasis. Preserve proven V1 neural voice and fallback, balanced story-fit music and ambience, target approximately -14 LUFS without clipping or masking speech. Complete Like/Share/Follow/bell chroma-key CTA; never truncate.
- Accurate titles, descriptions, rights/credits and source evidence. Verify scripts and editing for every Short.

## Non-negotiable safeguards
Do not modify RIGHTS_CONFIRMED.txt. Respect active file locks; seek explicit authorization for necessary protected-code changes. No secret exposure, new paid services, fabricated approvals, quota circumvention or unbounded retries. Reuse successful stages/checkpoints and tests unless relevant changes or specific defects require regression. Green CI is not proof of creative or production readiness. Record exact revision, evidence, blocker and next action; replace outdated statuses rather than accumulate conflicting instructions. Historical evidence is recoverable in Git history.

## Permanent architecture reference — learn, implement, verify, improve

**All eligible media sources → Best clips → Best editing → Publish → Learn → Improve.**
All eligible media sources (local B-roll, Drive, Coverr, Commons, Pexels, permission-cleared gameplay) → unified indexed pool → rights and originality screening → intelligent per-scene ranking → best eligible clips → contextual editing (GIFs, narration, captions, music, full CTA) → final originality/quality gates → authorized publishing → actual audience analytics and owner feedback → persistent learning → improved future selection and editing.

Learning must result in tested implementation, not just reports or stored observations. For every improvement: identify a concrete defect or opportunity, reuse proven components, implement the smallest useful change, verify actual outputs, record evidence and retain a recovery point. Learn provider usefulness, action/scene relevance, gaming aesthetic, emotional fit, clip quality, exposure history, editing and retention from valid evidence. Do not assume correlation proves causation. No provider monopoly, forced media quotas, unnecessary downloads, fabricated analytics or approval bypasses. If no suitable eligible clip exists, reacquire or skip. Apply this architecture as the P2 design reference; P0 production safety remains first. This is a target architecture, not a claim that all providers or learning loops are already integrated.

## Next action
Continue P0 by validating the event holds against source evidence, checking shot fit and embedded subtitles, and verifying unattended startup of the existing free/local writer and alignment stack. Preserve the originality and preview release gates. Backfill historical narration or perceptual evidence only from artifacts that can be matched to the journal. Keep main untouched until release authorization.
