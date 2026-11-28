# Daily niche Shorts engine (B6)

Builds up to 5 vertical GTA Shorts per day from **real feed items**; nothing is invented.

Flow: `config/niche_sources.json` → `app/niche/collect.py` (RSS/Atom, Wikipedia blocked, DTD rejected) → `planner.py` (≤14 days old, near-duplicate + ledger dedupe, max 3 per kind, max 2 per publisher, deterministic) → `formats.py` (text-only script) → `app/creative_renderer.py` → `seo.py` (title ≤95, description ≤4000, tags ≤400 chars; source link in description) → `out/niche/manifest_DATE.json`.

Rules enforced in code/tests: https source + date required; rumors are labelled "UNCONFIRMED REPORT / NOT CONFIRMED BY ROCKSTAR"; no game footage, no music (see GTA_SOURCE_RIGHTS_AUDIT.md: no footage is cleared); failed sources are reported, never hidden.

## Voice and captions
Kokoro (Apache-2.0) via `app/niche/voice.py`; default voice `am_adam` (owner request), override with env `KOKORO_VOICE`. Kokoro's own VOICES.md grades am_adam F+ and am_fenrir, am_michael, am_puck C+. Captions: 3-word groups with the spoken word highlighted; word timing is estimated from character counts, not forced-aligned.

## Lanes
News lane = 2/day. Streamer lane = 3/day, **locked** (`app/niche/lanes.py`): needs `STREAMER_LANE_ENABLED=true`, `D13_DECISION` a or b, and (for a) a non-empty `config/streamer_sources.json`. Its layout is a 50/50 split screen (`splitscreen.py`: source top, facecam or voice waveform bottom). No downloader exists for it.

## Not done / honest limits
- **No upload.** Publishing is a separate gated step (B5, PR #22 ledger, daily cap 5). Nothing here touches YouTube.
- **Feed URLs unverified** until a live Actions run reports per-source status (check the run summary).
- **Plain text-on-colour visuals** (voice-over now added).** Headline-only videos may be judged mass-produced/low-value for monetisation (YouTube policy); original commentary would be needed. Not verified how reach is affected.
- Ledger persists via Actions cache only (can be evicted → possible repeats). Durable ledger planned via PR #22.
- Cron runs only when repo variable `NICHE_DAILY_ENABLED` is `true`.
