# Vice City cinematic Shorts assets

- Put only cinematic B-roll you own or have explicit commercial reuse rights for in `assets/broll/`. **Do not place GTA gameplay, Rockstar game captures, or other game footage in this news lane**; its existing rights policy still excludes gameplay footage.
- Add `assets/broll/RIGHTS_CONFIRMED.txt` after verifying the footage rights. Without the marker, the renderer uses its animated neon fallback and never silently consumes unverified footage.
- Put an original synthwave track that you created and own/control as an `.mp3` or `.wav` in `assets/bgm/`, then add `assets/bgm/RIGHTS_CONFIRMED.txt`. The first alphabetically sorted track is looped and sidechain-ducked under narration; the mix targets roughly 15% of its source level while speech is active and recovers during pauses. Third-party music is not used by this original-news lane.
- No assets are downloaded by the pipeline. Repository Actions artifacts contain rendered outputs, not a persistent media host.
- The default YouTube visibility is `unlisted`. Set repository variable `AUTO_PUBLISH_VISIBILITY=public` only after reviewing test Shorts; `private` is also supported.
- Default Kokoro voice is `am_michael`; override with repository variable `KOKORO_VOICE=af_heart` for a more dramatic read.
