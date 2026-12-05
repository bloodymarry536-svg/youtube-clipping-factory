# Gaming media upgrade backlog

Recorded 2026-12-05 after owner review of PR #95 autonomous GTA previews.

Owner feedback: the Shorts are good overall, but footage sometimes feels off from a GTA gaming perspective. Improve progressively rather than restart the working renderer.

## Verified code observations
- autonomous_creator.py acquires Wikimedia Commons illustrations rather than selecting from assets/broll or Drive.
- fresh_media.py uses generic gaming setup/computer gaming and traffic terms; coverr_media.py excludes premium and AI-generated assets and requires explicit per-asset review before experimental rendering.
- Authentic GTA gameplay availability through either provider is not established. Catalogue listings are not proof of API availability, rights, or visual fit.

## Deferred creative upgrade
Combine approved local B-roll, Drive, Coverr, Pexels, Commons and permission-cleared gaming footage in one ranked media pool. Match action, gaming atmosphere, emotion, scene meaning, freshness and visual quality. Reject irrelevant clips and embedded subtitles; preserve source provenance and existing rights gates. Do not abandon the local library.

Candidate API queries: GTA gameplay; open-world gameplay; racing simulator gameplay; sports car drifting; police car chase; neon city driving; Miami night drive; helicopter pursuit; speedboat racing; motorcycle stunt.

Live authenticated downloads and visual comparison remain pending; respect provider quotas and existing acquisition safeguards. No provider integration approved by this note.

## Current priority
Production readiness: connect persistent script and footage originality checks to the actual scheduled publishing path, preserve safety checkpoints, verify rights and durable state, and run a controlled release test. PR #95 remains unmerged. No production changes or publishing authorized by this note.
