# Cloudflare Free Control Plane — Design Proposal

Status: proposed; documentation and prototype only. No Cloudflare resources created or deployed.

## GTA NEXT product defaults

These are the owner's selected defaults for the completed product:

- **Operating mode: Autopilot.** Once a job is configured and rights-cleared, the system should run the approved workflow end-to-end without requiring the owner to direct each processing step.
- **Publishing preference: Public.** This is the owner's latest preference (2026-11-18), superseding the earlier Private-first default. Public autopublishing remains disabled until rights, channel identity, quality, duplicate, quota, and recovery safeguards are proven.
- **Priority: Quality.** Prefer fewer strong, review-ready videos over a high volume of weak clips. Quality gates may reject or hold a clip rather than lower standards to meet a quota.

Autopilot does not override the publishing gate, rights checks, cost limits, or safety checks. If any required check fails or cannot be verified, the system pauses the job and explains why.

## Non-negotiable operating rules

- Target operating cost: ₹0. No card additions, paid upgrades, top-ups, paid API calls, paid browser automation, or automatic reload.
- Do not use the existing TinyFish wallet balance. TinyFish remains optional/secondary.
- No Public autopublishing until rights, channel identity, quality, duplicate, quota, and recovery safeguards pass and the owner explicitly approves activation.
- Do not download or process third-party media unless written permission covers receiving/capturing, editing, re-uploading, and monetization. Game publisher, music, mods, overlays, and third-party assets require separate rights checks.
- Stop safely when any free quota is exhausted. Never upgrade automatically.
- Never invent rights status, processing success, upload status, or performance metrics.

## Product roadmap — quality-first autopilot

### Phase 0 — Foundations and proof (current)

- Keep the Cloudflare design and prototype in a reviewable branch; no remote resources or deployments yet.
- Local Workers-runtime validation with simulated D1 now passes TypeScript checking and all 19 tests. The tests cover authentication, payload limits, URL validation, rights gates, metadata CRUD, duplicates, database failures, list limits, and CORS. Six high-severity findings remain in transitive development/test dependencies; the required Vitest 4+ peer range currently has no compatible npm audit fix. Resolve those upstream before deployment. State-transition tests remain pending because the API does not yet support transitions. The earlier browser dashboard was removed because it handled a bearer token in browser-side JavaScript; do not restore it until safer session authentication is ready.
- Confirm a compatible no-cost local processing environment. The current Windows 7 32-bit / 4 GB laptop is a major compatibility risk; do not assume it can run the production pipeline.
- Test only with an authorised fixture that meets the pipeline's minimum duration, caption, marker, and rights requirements.
- Exit gate: repeatable end-to-end test with documented evidence, no paid services, and no unresolved critical security issue.

### Phase 1 — Reliable job control

- API-only job control first; defer the browser dashboard until a safer session/authentication design is implemented and reviewed. Then provide job creation, status, errors, review queue, and cost/quota visibility.
- Store metadata only; show clear states such as awaiting source, queued, processing, quality review, ready to publish, published, and blocked.
- Make retry safe and idempotent; preserve logs sufficient to explain failures without storing media or transcripts in D1.
- Autopilot starts only after the user creates a job and the source passes rights checks.

### Phase 2 — Rights-cleared source intake

- Accept only operator-supplied or otherwise explicitly authorised media.
- Require evidence and all four permissions: receive/download, edit, re-upload, and monetise.
- Record source attribution, rights evidence reference, expiry/review date where applicable, and separate music/asset clearance.
- Reject unknown or incomplete permissions; never scrape or download arbitrary creator videos.

### Phase 3 — Quality-first moment selection

- Add candidate moment detection only when a genuinely free and technically compatible method is proven.
- Rank moments using context, clear beginning/end, payoff, audio clarity, visual clarity, and originality; avoid misleading cuts.
- Keep timestamps and reasons for each candidate so the user can understand why a clip was selected.
- If confidence is low, hold for manual review rather than generating a weak clip.

### Phase 4 — Editing and captions

- Produce platform-appropriate vertical framing, readable captions, clean audio, consistent channel branding, and sensible pacing.
- Reuse authorised captions when available; otherwise use a verified no-cost local transcription route only if the device can support it.
- Run checks for caption timing, spelling, clipping, black frames, audio peaks, aspect ratio, duration, and export integrity.
- Preserve source-to-output traceability and rights metadata.

### Phase 5 — Automated quality gate

A clip is eligible for the review queue only when it passes:
1. Rights and source provenance checks.
2. Technical playback/export checks.
3. Caption timing and readability checks.
4. Audio and visual quality checks.
5. Duplicate/repetition and context checks.
6. Platform format and metadata checks.

Failed checks create a clear hold reason and a safe retry path. Quality thresholds are not relaxed automatically to meet daily output targets.

### Phase 6 — YouTube delivery (Public preference, gated)

- Connect YouTube through the official supported authorisation flow, with the minimum permissions required.
- Upload only after all quality and rights gates pass.
- The owner's current target is **Public** publishing, but do not enable unattended public delivery until all safeguards are proven and the owner explicitly approves activation.
- Verify the resulting video visibility and processing status; never infer success from an accepted upload request.

### Phase 7 — Learning and controlled improvement

- Import available performance metrics only through an authorised, no-cost route.
- Compare retention, viewed-versus-swiped, click-through, and engagement where available; avoid treating small samples as proof.
- Use results to suggest better hooks, pacing, topics, and packaging. Do not silently change publishing permissions or rights rules.
- Maintain a changelog and allow rollback of quality settings.

## Operating targets (not guarantees)

- First milestone: one fully checked, review-ready Short from a rights-cleared test source.
- Next milestone: repeatable small batches with consistent quality and a publishing handoff that respects the current Public preference and its safety gates.
- Scale only after measured processing time, failure rate, quality review, free quota usage, and device stability support it.
- Daily volume targets are intentionally deferred until the pipeline proves it can meet the quality bar reliably at ₹0.

Views, subscribers, virality, monetisation approval, and revenue cannot be assumed or guaranteed.

## Recommended split

### Cloudflare Free: control plane only

- One lightweight Worker serves a small dashboard and JSON API.
- D1 stores job metadata, rights-clearance attestations, timestamps, markers, and state transitions only.
- No source video, rendered video, audio, transcript, or large binary files in D1, Worker assets, or request bodies.
- No R2 dependency in the initial design; avoid introducing storage usage that could exceed free allowances.
- No Workers AI, paid APIs, paid observability, or paid add-ons.
- Use a secret-backed admin authentication mechanism. Never place an admin token in public frontend JavaScript or commit secrets.
- Keep all endpoints small and bounded to stay within the Free CPU limit. Do not run media processing, transcription, FFmpeg, or long-running jobs in Workers.

### Media plane: separate, opt-in execution

- Existing Python/FFmpeg pipeline remains separate from Cloudflare.
- The repository's current pipeline is operator-staged local media; it does not download arbitrary YouTube URLs.
- The Windows 7 32-bit laptop is a compatibility risk: current production requirements target Python 3.11+, and the older compatibility experiment is a separate draft. Do not assume it can run the current pipeline.
- Before any full test, use an authorised media fixture at least 30 seconds long, reusable SRT/VTT or selectable embedded text captions, timestamped markers, and all required rights flags.
- If no reliable no-cost compute option is available, keep processing manual/local and do not promise unattended daily automation.

## Current official Cloudflare Free constraints reviewed 2026-11-17

- Workers Free: 100,000 requests/day, 10 ms CPU per invocation, 128 MB memory; CPU-heavy tasks are unsuitable.
- D1 Free: 5 million rows read/day, 100,000 rows written/day, 5 GB total storage (verify against the account's current plan page before creating the database).
- Pages Free: 500 builds/month, one concurrent build, 20,000 files/site, 25 MiB maximum per asset.
- D1 Free daily row limits are enforced; requests fail until reset after a limit is exceeded.
- Cloudflare Free limits are quotas, not permission to exceed them. Over-limit paid resources or plan changes may incur charges. Do not create or enable anything that can incur a charge.
- Account screenshots (2026-11-17) showed Workers Free active, no payment method on file, and Workers + Durable Objects on Free tier with no activity in spend-limits history. This does not prove every product is charge-proof; continue to avoid paid product activation.

Official references:
- https://developers.cloudflare.com/workers/platform/limits/
- https://developers.cloudflare.com/workers/platform/pricing/
- https://developers.cloudflare.com/pages/platform/limits/
- https://developers.cloudflare.com/changelog/post/2026-09-01-d1-free-tier-limit-enforcement/

## Deployment gate

Do not create the Worker, D1 database, Pages project, route, domain, or other resource until the user explicitly approves that exact creation step after reviewing:
1. Whether it is included in the already-active Free plan.
2. Whether a payment method is required.
3. Whether usage can create charges or trigger an automatic paid upgrade.
4. How to stop/delete the resource without data loss.

If any answer is unclear, stop and keep the design at documentation stage.

## Explicit non-goals

- No FFmpeg, Whisper, AI highlight detection, video hosting, or video uploads inside Workers.
- No automatic source downloads.
- No Public autopublishing before the rights, channel identity, quality, duplicate, quota, and recovery gates pass.
- No paid or metered fallback.
- No assumption that GitHub Actions can be used as a permanent worker; private-repository compute has plan-dependent allowances and may be billable beyond included usage.
