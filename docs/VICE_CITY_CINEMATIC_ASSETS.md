# GTA NEXT cinematic news Shorts

The daily news lane now uses the shared `app.rendering.render_clips(..., layout="cinematic_news")` compositor to combine:
- the moving Vice City-inspired visual plate,
- Kokoro narration (default `am_michael`),
- timed highlighted word captions,
- original synthwave mixed through FFmpeg sidechain compression.

## Visuals

- The default visual plate is generated locally by `app/niche/cinematic.py`: a moving neon skyline, striped sunset, illuminated windows, and animated perspective-grid/light accents.
- Optional clips in `assets/broll/` are used only when `assets/broll/RIGHTS_CONFIRMED.txt` exists.
- B-roll must be original/AI-generated or otherwise specifically cleared for commercial use, and must not be GTA gameplay, Rockstar trailer footage, or unlicensed third-party video. This news lane's existing rights policy excludes game footage.
- If no approved B-roll exists, the generated skyline is used. It is a full-frame moving visual plate, not a text card or blank screen.

## Music

- A sample-free synthwave loop is synthesized for each Short by `app/niche/synthwave.py`; no downloaded music or third-party samples are used.
- To supply a replacement track, put an original track you own/control in `assets/bgm/` and add `assets/bgm/RIGHTS_CONFIRMED.txt`. The track must be original/commissioned for this channel; a marker does not turn third-party music into cleared music.
- FFmpeg sidechain-compresses the music against narration. The post-compressor gain targets approximately 15% of source level as the bed, ducking further while speech is active.

## Story deduplication and publishing

- Canonical HTTPS story IDs ignore query strings, fragments and tracking parameters.
- Topic signatures compare normalized headline and article-summary terms within a batch and against the persistent `data/niche_ledger.json` ledger.
- The daily workflow restores and saves the story ledger and YouTube upload database via Actions cache. The workflow serializes runs to avoid overlapping cache writes.
- `niche-publish` is a manual recovery route. It downloads the same `vice-city-cinematic-shorts` artifact and refuses non-cinematic, non-captioned, music-free, or out-of-duration items.
- Both workflows read `AUTO_PUBLISH_VISIBILITY`; when unset, the default is `unlisted`. Set the repository variable to `public` only after reviewing the first cinematic Shorts.
- The daily schedule remains at 01:00 and 04:00 UTC (two daily runs), with two Shorts per run, subject to the existing five-per-Pacific-day upload cap.
