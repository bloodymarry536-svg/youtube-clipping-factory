# Daily GTA NEXT news Shorts engine

The news lane selects source-backed GTA stories, creates PG-13 original commentary, synthesizes Kokoro narration, renders a cinematic Vice City visual plate, burns highlighted word captions, mixes original synthwave, and writes a publisher-ready manifest.

## Production path

`config/niche_sources.json` → RSS/Atom collection → stable canonical story IDs and cross-run topic deduplication → 30–38 second target hook/script (LLM via free-tier routing, RSS-source fallback) → Edge Neural Andrew/Christopher first, Kokoro `am_fenrir` fallback → moving neon skyline or rights-cleared non-game B-roll → `app.rendering.render_clips(layout="cinematic_news")` → highlighted word captions + steady music bed with an outro swell (no sidechain ducking) → voice/caption/visual quality gate → `app/niche/publisher_adapter.py` → `app/youtube_publisher.py`.

## Quality and rights

- Every news Short must identify `app.rendering.cinematic_news`, include cinematic visuals, highlighted word captions, background music, and a measured 25–40 second output (30–38 second target). The publisher adapter rejects old plain text-card artifacts.
- The default visual fallback is a generated Vice City-inspired neon skyline/sunset/grid; optional `assets/broll/` footage requires `RIGHTS_CONFIRMED.txt` and must be cleared non-game footage. No GTA gameplay or Rockstar trailer clips are used in this original-news lane.
- The default soundtrack is a sample-free procedural synthwave loop. Optional `assets/bgm/` tracks require a rights marker and must be original/commissioned for the channel; third-party music is not used.
- Rumors retain the exact disclaimer `UNCONFIRMED REPORT. NOT CONFIRMED BY ROCKSTAR.`
- Every story keeps its HTTPS source citation in the YouTube description.

## Automation

- `niche-daily` runs at 01:00, 04:00 and 17:00 UTC (`0 1,4,17 * * *`), builds two Shorts per run and publishes through `app/youtube_publisher.py` with **public** visibility (set in the workflow itself; `AUTO_PUBLISH_VISIBILITY` does not affect it). Daily ledger limit 5, so three runs of two can exceed it (see Control Tower, 2026-11-30 risks).
- `AUTO_PUBLISH_VISIBILITY` only controls the manual `niche-publish` workflow (default `unlisted`).
- `niche-publish` remains a manual, explicit-review recovery path. It downloads the same `vice-city-cinematic-shorts` artifact and rejects legacy/non-cinematic items.
- Story history and the YouTube upload/quota database are restored and saved through GitHub Actions cache; workflows share a concurrency group to serialize writes. Cache eviction remains a possible recovery concern, so preserve the run artifacts and summaries during rollout.

## Lanes

News lane = 2 per scheduled run. The streamer lane remains separately locked by its existing explicit D13 permission decision and source registry.
