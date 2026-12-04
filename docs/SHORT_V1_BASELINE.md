# Short V1 — frozen experimental baseline

Approved preservation point: bc81cd9329b22eec7c3b9fbdac8ca72448ad8342, branch baseline/short-v1-locked.
CI 46856371175 and private experimental render 46856360748 succeeded. This is not production approval. Preserve the exact source tree, including workflow, assets and settings. Runtime providers and unpinned dependencies may vary between runs; identical media or TTS bytes are not guaranteed.

## Verified configuration
- PROJECT_PROFILE=gta_story_short; Python 3.12; free-tier APIs/autorun on; publishing and uploads off. One render attempt. Experimental scratch pool only.
- Edge-TTS primary, Kokoro fallback am_fenrir. 3–5 sentences, 55–70 words. Segment rate/pitch: questions +2%/+10Hz; first non-question +9%/+8Hz; third non-question +4%/+4Hz; other +6%/+5Hz. Inserted pauses: question 350ms, second non-question 250ms, other 100ms, final 0. Ordinary comma suppression; numeric commas preserved. 24k mono PCM stitch. Actual native engine pauses vary.
- Adaptive duration-based edit; 0.35s overlap, 1.4–6s normal shots, reviewed action windows up to 8s, exactly two fresh sources with at least 2.5s per fresh shot (normal fresh allocation capped at 4.5s). Existing local pool reused. No looping. Filename relevance and metadata checks are not semantic recognition or independent rights approval.
- Existing cinematic FFmpeg rendering at 1080x1920 60fps, timed highlighted captions, narration foreground, existing ambient and SFX mix, music bed 0.12 linear gain, post-narration music swell. Full CTA measured from assets/cta_greenscreen.mp4, bounded 0.3–8s; total 12–58s and narration coverage constraints. See exact source at frozen commit for all remaining values.
- Optional Pexels adapter, Commons fallback, exact CC0/CC BY screening for Commons, source metadata/credits, verified Drive round-trip. No additional paid services or dependencies. Pexels live access depends on configured key.

## Single permitted change
Enable NICHE_NO_REPEAT_CLIPS in the experimental workflow. Reject any repeated B-roll path or identical SHA-256 bytes in a single Short; verify actual render report. Similar-looking re-encodes are not detectable by this check. Existing footage may be reused across different Shorts; new acquisition rules remain unchanged. Insufficient distinct footage must fail closed, not repeat or silently shorten narration.

## Change control
Baseline branch is a reference copy, not a GitHub-enforced protected branch. Immutable commit SHA is the authoritative snapshot. CI checks exact Git blob hashes for unchanged voice, CTA, renderer, acquisition and orchestration files. Changes outside the permitted exception require explicit user approval and a new named baseline. Do not merge or publish without approval. Do not change RIGHTS_CONFIRMED.txt.

## Authorized visual-only revision
User approved correction of irrelevant opening and repeated visual footage. Add opt-in three-frame free-model screening before storing fresh media, review an existing game-style opening against first narration beat, use matching later beats for fresh placement, block sampled near-duplicate pairs, and produce a final frame review sheet. Only the free OpenRouter router is called, using existing key; fail closed if unavailable. No paid fallback, no new packages. Frame and model checks are approximate, not independent rights or complete semantic verification. The original baseline remains available. Existing voice, CTA, audio, caption and orchestration locks retained. Fresh acquisition module has one authorized visual hook; updated blob lock follows.
