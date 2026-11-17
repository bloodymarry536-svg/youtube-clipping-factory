# Cloudflare Free Control Plane — Design Proposal

Status: proposed; documentation only. No Cloudflare resources created or deployed.

## Non-negotiable operating rules

- Target operating cost: ₹0. No card additions, paid upgrades, top-ups, paid API calls, paid browser automation, or automatic reload.
- Do not use the existing TinyFish wallet balance. TinyFish remains optional/secondary.
- No automatic public YouTube publishing. Every clip remains in a review queue until the owner approves it.
- Do not download or process third-party media unless written permission covers receiving/capturing, editing, re-uploading, and monetization. Game publisher, music, mods, overlays, and third-party assets require separate rights checks.
- Stop safely when any free quota is exhausted. Never upgrade automatically.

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

## Initial implementation scope

1. Define a tiny job schema and bounded CRUD API.
2. Add admin authentication and strict input validation.
3. Add a read-only status dashboard.
4. Add tests for authentication, rights-gate enforcement, duplicate job IDs, and state transitions.
5. Deploy only after the deployment gate is explicitly approved.
6. Connect the local media worker only after a secure, zero-cost and compatible handoff is proven.

## Explicit non-goals

- No FFmpeg, Whisper, AI highlight detection, video hosting, or video uploads inside Workers.
- No automatic source downloads.
- No public publishing.
- No paid or metered fallback.
- No assumption that GitHub Actions can be used as a permanent worker; private-repository compute has plan-dependent allowances and may be billable beyond included usage.
