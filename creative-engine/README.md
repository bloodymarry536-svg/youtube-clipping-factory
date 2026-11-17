# Creative Engine Phase 1 — data foundation

This directory contains the first implementation artifact for the GTA NEXT Creative Intelligence Engine.

## Included
- `schema.sql`: metadata-only D1 schema for research provenance, rights reviews, creative patterns, video briefs, performance snapshots, and versioned brand rules.
- No video/audio files, raw transcripts, creator personal data, passwords, API tokens, or scraped media are stored here.

## Intended workflow
1. Add a research item with its source URL, date, and observed creative facts.
2. Add a rights record. Unknown rights stay unknown and do not authorise production.
3. Convert useful observations into a creative pattern with confidence marked as a hypothesis until evidence accumulates.
4. Create one brief for each objective: reach, engagement, subscribers.
5. Produce original or specifically cleared assets; run the quality gate.
6. After owner-approved publication, record available YouTube Studio metrics at consistent windows.
7. Record lessons and one next experiment. Do not label a video viral or infer causality from one result.

## Proposed application endpoints (not implemented in this phase)
- `GET /api/creative/research`
- `POST /api/creative/research`
- `POST /api/creative/research/:id/rights`
- `GET /api/creative/patterns`
- `POST /api/creative/patterns`
- `GET /api/creative/briefs`
- `POST /api/creative/briefs`
- `PATCH /api/creative/briefs/:id`
- `POST /api/creative/results`
- `GET /api/creative/dashboard`

All write routes must be authenticated, validate bounded JSON input, use prepared SQL statements, and return metadata only. Do not create a generic URL fetcher or server-side scraper endpoint. Research adapters must be allow-listed, source-specific, and compliant with source terms and rate limits.

## Safety invariants
- Rights status `unknown` or `pending` blocks media use.
- Researching a public video does not grant permission to download, edit, re-upload, or monetize it.
- No automatic engagement, commenting, subscribing, or public posting.
- Upload privacy defaults to Private; public publishing requires explicit owner approval.
- No paid service or quota overage. If a free quota is exhausted, pause.
- Do not store media binaries, audio, raw transcripts, secrets, or unnecessary personal data in D1.

## Validation status
Schema authored but not yet applied to a real D1 database. No database, Worker, dashboard, or deployment has been created. Apply in a disposable local SQLite/D1 test environment first, run migration and constraint tests, then request a separate owner approval before creating any remote Cloudflare resource.
