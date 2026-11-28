# Vice City cinematic Shorts assets

- Put only footage you own or have explicit commercial reuse rights for in `assets/broll/`.
- Add `assets/broll/RIGHTS_CONFIRMED.txt` after verifying those rights. Without the marker, the renderer uses its animated neon fallback and never silently consumes unverified footage.
- Put a licensed/owned `.mp3` or `.wav` synthwave track in `assets/bgm/` and add `assets/bgm/RIGHTS_CONFIRMED.txt`. The first alphabetically sorted track is looped and sidechain-ducked under narration; the mix targets roughly 15% music bed while speech is active and recovers during pauses.
- No asset is downloaded by the pipeline. Repository Actions artifacts contain rendered outputs, not a persistent media host.
- The default YouTube visibility is `unlisted`. Set repository variable `AUTO_PUBLISH_VISIBILITY=public` only after reviewing test Shorts; `private` is also supported.
- Default Kokoro voice is `am_michael`; override with repository variable `KOKORO_VOICE=af_heart` for a more dramatic read.
