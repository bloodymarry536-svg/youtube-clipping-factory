# GTA NEXT — USA Public Auto-Publishing Policy

Status: approved operating target; implementation and end-to-end validation still required.
Owner: channel owner.
Default target market: United States.
Daily target: 5 YouTube Shorts.
Publication visibility: PUBLIC after all automated gates pass.

## Publishing schedule

Use the IANA timezone `America/New_York` (Eastern Time), never a hard-coded UTC offset. Recompute UTC/IST execution times from the timezone database so US daylight-saving transitions are handled automatically.

Initial daily ET slots (experiments, not guaranteed peak times):
- 11:00
- 14:00
- 17:00
- 19:00
- 21:00

Store scheduled timestamps in UTC plus the source timezone and intended local wall-clock time. The system must prevent duplicate posts and enforce a configurable minimum spacing between uploads. If a render misses a slot, do not publish multiple videos at once to catch up; move it to the next available slot.

## Daily content mix

- 3 reach-oriented Shorts
- 1 engagement-oriented Short
- 1 subscriber/series-oriented Short

The mix is a starting experiment. Rebalance weekly using channel analytics, retaining experiment records and avoiding conclusions from tiny samples.

## Automatic public publishing gates

A video may be published publicly without per-video owner approval only when every gate passes:

1. Source provenance is recorded.
2. Commercial and derivative-use rights are documented for the actual footage, audio, images, script and other assets. A Creative Commons label on an uploader's video is not sufficient if the uploader does not own or control the underlying rights.
3. No unresolved copyright, privacy, safety, impersonation or platform-policy flags.
4. The output is original and meaningfully transformative; do not mass-produce near-identical templates or repost clips with only superficial edits.
5. Automated media QA passes: valid MP4, portrait 9:16, audio present and intelligible, no black/frozen frames, no accidental watermark, captions/text within safe areas, duration within configured Shorts limits.
6. Metadata is complete and accurate. Apply YouTube's altered/synthetic-content disclosure when required.
7. The selected channel is the approved GTA NEXT channel and visibility is explicitly `public`.
8. The scheduled time is valid in `America/New_York`, and the idempotency key has not already been published.

If any gate fails, quarantine the job and alert the owner; never bypass a failed rights or quality gate to meet the five-per-day target. Do not fill a missed slot with unverified material.

## Safety and operations

- No daily owner approval is required after the system is deployed and the owner has enabled this policy.
- Keep a kill switch that immediately pauses new public publications.
- Never expose OAuth tokens, API keys or browser session cookies in logs, commits or chat.
- Respect API quotas, provider free-tier limits and retry-after responses. Do not incur paid usage without explicit owner approval.
- Use bounded retries with exponential backoff. Persist job state so interrupted jobs resume safely.
- Record source URL, creator, licence/permission evidence, asset hashes, script version, render settings, title, description, tags, scheduled time, YouTube video ID and publication result.
- Verify successful publication from the YouTube API or Studio after each upload; a scheduled Metricool post is not proof that YouTube published it.
- If the publishing provider is unavailable, retain the job and retry later without duplicate publication.

## Measurement and optimisation

Collect, where available, views, engaged views, viewed-vs-swiped-away, average view duration, average percentage viewed, likes, comments, shares, subscribers gained, geography and traffic source. Compare by US audience share, ET slot, weekday and content objective. Review at 24 hours, 48 hours and 7 days; use YouTube Studio's audience activity and geography reports when available.

## Current implementation status

This document records the approved target policy only. It does not itself deploy a scheduler, grant YouTube OAuth permissions, connect a publishing provider, or enable public posting. The live pipeline must be implemented, configured and end-to-end tested before claiming daily autonomous public publishing is operational.
