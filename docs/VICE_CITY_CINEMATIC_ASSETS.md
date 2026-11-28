# Vice City cinematic Shorts assets

The daily news lane first creates scene visuals, then sends the background, existing Kokoro voiceover, timed word captions, and music through the shared `app/rendering.py` `cinematic_news` compositor. That compositor adds full-frame Ken Burns motion, magenta/cyan grading, moving neon accents, and highlighted captions; it does not use opaque text-card backgrounds.

- Put only cinematic B-roll you own or have explicit commercial reuse rights for in `assets/broll/`. **Do not place GTA gameplay, Rockstar game captures, or other game footage in this news lane**; its existing rights policy still excludes gameplay footage.
- Add `assets/broll/RIGHTS_CONFIRMED.txt` after verifying the footage rights. Without the marker, the scene generator uses its animated neon-gradient fallback; the shared renderer then adds camera motion and Vice City grading.
- Put an original synthwave track that you created and own/control as an `.mp3` or `.wav` in `assets/bgm/`, then add `assets/bgm/RIGHTS_CONFIRMED.txt`. The first alphabetically sorted track is looped and sidechain-ducked under narration. If no marked track exists, the pipeline synthesizes an original instrumental WAV; no third-party recording is downloaded or used.
- Music is mixed from a 15% source-level bed before voice-sidechain compression, so it ducks further under speech and returns to the bed level during pauses.
- Successfully uploaded story IDs, canonical source URLs, titles, and summaries are written to `data/niche_uploaded_story_ids.json` and carried between scheduled runs with the Actions cache. The planner merges that upload ledger before selecting stories.
- No assets are downloaded by the pipeline. Repository Actions artifacts contain rendered outputs, not a persistent media host.
- The default YouTube visibility is `unlisted` when `AUTO_PUBLISH_VISIBILITY` is unset. Set repository variable `AUTO_PUBLISH_VISIBILITY=public` only after reviewing test Shorts; `private` is also supported.
- Default Kokoro voice is `am_michael`; override with repository variable `KOKORO_VOICE=af_heart` for a more dramatic read.
