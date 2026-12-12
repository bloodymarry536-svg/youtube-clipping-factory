# Emotional narration — implementation plan and progress
Updated: 2026-12-12 (IST)
Status: experimental; production activation not approved.

## Objective
Create natural, context-aware storytelling with a consistent voice artist, expressive screenplay and native emotional synthesis. Minimum code changes, maximum verified improvement, zero additional spending. No recycled audio demonstrations or artificial pitch/whisper effects.

## Verified progress
- [x] Fresh A/B Kokoro Fenrir auditions: old paragraph vs furnished screenplay. Both generated successfully; user reported no meaningful improvement.
- [x] Ryan (Qwen3-TTS 1.7B CustomVoice) fresh furnished-story audition: successful CPU run, 27.76 seconds of speech, 186.39 seconds measured model load plus generation. User reported progress. This is a candidate, not production approval.
- [x] 29 emotional directions using identical words "HEY, I AM OK": workflow successful; combined audio received and user responded positively. Individual emotion fidelity remains subject to listening review.
- [ ] Continuous versus individually directed narration of the same new 179-word story: latest verified status: performance (directed): success; performance (continuous): success; artifacts: [ryan-story-directed](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/48950286564/artifacts/16607510241), [ryan-story-continuous](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/48950286564/artifacts/16606677963). Deliberate stress test, not a production duration target.
- [ ] Select the synthesis strategy based on naturalness, emotional accuracy, word fidelity, narrator identity, transitions and runtime.

### Evidence
- [Fresh A/B/C audition](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/48947520762)
- [Ryan first story recording](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/48947520762/artifacts/16605582227)
- [29-emotion audition](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/48948796538)
- [29-emotion recordings](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/48948796538/artifacts/16606420679)
- [Continuous vs directed story audition](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/48950286564)
- [Originality PR #134](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/134): open, head 71f81234631d27c519958af9dfab131e40741ec4 at last check. Do not merge or bypass its review.

## Protected baseline
Preserve existing story originality history, footage selection and rotation, Drive integration, cinematic editing, caption timing, audio mixing and loudness gates, review-only and rights safeguards, publishing checks and legacy TTS. Do not change RIGHTS_CONFIRMED.txt. Preserve existing duration/word-count contracts; specifically the fiction preview's 55–70 words and four narrative beats, while allowing more than four sentences only in the optional mode. Verify applicable duration gates from the target branch before implementation. No publishing during auditions.

## Implementation steps
1. [ ] Complete and listen to both story-switching auditions. Choose continuous or directed delivery based on actual results; reject distortion, missing words, unnatural cuts and inconsistent identity. Only use emotions appropriate to a particular story.
2. [ ] Pin the working baseline SHA and create a rollback tag with the user's approval; branch from PR #134's reviewed head or merged equivalent. Keep the audition branch separate. Do not merge automatically.
3. [ ] Add optional emotional screenplay mode to the existing writer in fiction.py. One existing provider request returns title and four narrative beats, each with ordered spoken segments and validated emotion/direction metadata. Derive the canonical spoken script from those segments to avoid mismatches. Keep ordinary output and validator untouched when disabled. New validator checks opening fiction disclosure, word budget, four beats, bounded segment count, allowed emotion labels and clean spoken text. Reuse existing originality and footage checks; no added writer API request. Treat footage metadata as untrusted data.
4. [ ] Add an optional Ryan synthesizer in voice.py, with lazy imports and pinned tested dependencies/model revision. Pass native directions separately from spoken words; no spoken tags or post-synthesis emotional manipulation. Load the model once per process. Keep same voice identity throughout. On failure, regenerate the whole script with the legacy narrator, never mix identities. Enforce bounded runtime and validate waveform, duration and speech integrity. If GPU or CPU usage would add costs, do not activate without approval.
5. [ ] Wire optional mode through run.py and a review-only workflow switch. Defaults: EMOTIONAL_SCREENPLAY=false, VOICE_ENGINE=legacy. Experimental previews: EMOTIONAL_SCREENPLAY=true, VOICE_ENGINE=ryan. Ensure directions survive from writer to voice synthesis, while captions/transcription use spoken words only. Preserve downstream editing, timing and gates. Avoid changing legacy paths unnecessarily.
6. [ ] Add regression tests for default behavior, invalid screenplay, originality reservation, filename relevance, speech text/direction isolation, whole-story fallback, caption alignment and blocked publication. Verify full pytest and CI, real CPU preview, duration and measured runtime.
7. [ ] Generate five consecutive unique private previews, review audio and visuals, verify no repeated premises or render timelines, and record costs/runtime. Do not treat successful CI as subjective quality approval.
8. [ ] Request explicit approval before production activation. Document rollback: disable both switches; keep legacy dependencies and renderer intact. No automatic merge or publishing.

## Acceptance criteria
- Natural spoken screenplay; emotions follow story context, not a compulsory checklist.
- Consistent Ryan identity, clear words, natural transitions and appropriate whispering, humour, surprise, suspense and other emotions as needed.
- No artificial distortion or excessive pauses; audio, duration, captions and visual checks remain green.
- New scripts and footage sequences are demonstrably distinct across consecutive previews.
- No extra paid service, no new publishing risk, and legacy behavior remains available.

## Phase 2 — context-aware sound design and Drive SFX library
Approved planning direction: divide responsibilities and reuse ready-to-use sound effects rather than making the voice engine generate them. Implementation is pending. Keep this work optional, review-only initially, and separate from production.

### Responsibilities
| Component | Responsibility |
| --- | --- |
| Existing AI writer | One response containing the original screenplay, emotional direction and optional sound cues. |
| Ryan / legacy narrator | Speak only the canonical narration. Never read SFX instructions or generate separate effects. |
| Google Drive | Store reusable rights-cleared SFX separately from video B-roll. |
| Existing SFX scheduler/editor | Resolve cue to approved audio, synchronize to final narration timing, mix and validate. |
| User | Supply a small curated collection of quality sounds with commercial-use evidence. |

### Current verified baseline
Main's app/niche/compose.py already implements contextual_sfx_schedule and generate_contextual_sfx; app/niche/run.py calls them with spoken-word timings. Current scheduler selects up to three cues (bass_boom, slap_hit, cash_ching), with at least 4.5 seconds between starts. Existing local assets/sfx CC0 overrides, plinkfx/FluidSynth fallback and rendering interfaces should be preserved. This is not an existing Drive SFX integration; do not claim audio downloads or intelligent cue selection are already implemented.

### SFX storage (user task)
- [x] Create a new My Drive folder named SFX, alongside the existing spooky B-roll folder, not inside it. Root ID: 1yB-bQjtZzrHRjUKq2d8bXoow4QcOG0Bi.
- [x] Create eight subfolders: impacts, whooshes, suspense, horror, comedy, emotional, surprise, ambient. Four WAVs per category verified in Drive (32 total).
- [ ] Start with 5–10 distinct, high-quality sounds per category (40–80 total as a suggested starter collection, not a required minimum). Prefer short WAV or MP3 files; ambient beds may be longer. Prioritize usable accents over sheer quantity.
- [ ] Use descriptive filenames such as impacts/deep_cinematic_hit_01.wav, comedy/record_scratch_01.wav, suspense/soft_riser_01.wav. Avoid misleading filenames and duplicate copies.
- [ ] Keep source URL, author, license/version, attribution requirements and explicit commercial-use/redistribution or synchronization permission where applicable, plus file name/ID, in a manifest. Do not use ripped copyrighted game/movie sounds or assets with unknown rights. Prefer CC0 or self-created audio; honor any other verified license conditions.
- [x] Share the SFX root with the existing Drive service account as Viewer and supply the root folder ID. Drive permission metadata verified reader access; actual service-account listing/download and hash checks still pending. Do not share credentials publicly.

### System implementation sequence
1. [ ] Finish Ryan's voice-only auditions and select a synthesis strategy. Preserve the existing originality PR and rollback baseline. Do not allow SFX to conceal poor voice performance.
2. [ ] Create an isolated, read-only audio inventory using the existing Drive authentication/download utilities where compatible. Use a separate SFX_DRIVE_ROOT_ID; keep video and audio inventories separate. Allow only supported audio formats, enforce bounded listing/download size/count, deduplicate by ID and content hash, validate streams/duration via ffprobe, verify manifest rights before selection. Never write to Drive or read arbitrary folders. Treat filenames and metadata as untrusted.
3. [ ] Extend the optional screenplay schema in the same writer request (no additional AI calls). Supply only allowed SFX categories and a bounded catalogue of eligible cue descriptors. Each cue identifies a segment, exact spoken anchor, category, short description and placement (before/on/after). Cues are optional, not mandatory per emotion. Validate anchor belongs to its segment; reject ambiguous matches or skip invalid cues. Never accept arbitrary URL, shell command, path or unverified asset ID from model output.
4. [ ] Reuse the current SFX scheduler and mixing interfaces in app/niche/compose.py and app/niche/run.py. Add a feature-gated resolver: prefer relevant approved Drive assets, then appropriate rights-cleared local/procedural cues, otherwise omit the effect. Do not substitute cash ching or other unrelated sounds for a dramatic moment. Use deterministic rotation among equally suitable sounds to reduce repetition. Download only selected assets into a temporary/cache area; do not mix them into B-roll folders.
5. [ ] Schedule effects only after final narration is generated and timed. Resolve exact phrase against actual spoken-word timestamps, including repeated phrases by segment/order. Allow a small bounded lead/lag for risers and hits; clamp to narration/video timeline. If timing is uncertain, skip the cue rather than guess. Initially retain the existing cap of three accents per Short and 4.5-second minimum spacing; adjust only after listening review. Do not force an effect into every beat.
6. [ ] Preserve voice as foreground and existing music, source ambience, CTA and audio gates. Use bounded cue gain, fades and overlap handling; reject clipping, excessive loudness, masked speech or effects outside the timeline. Use no artificial emotional pitch shifting. Keep final transcription/captions based on narration, not SFX. Record selected asset, license reference, anchor, timestamp, gain, fallback and skip reason in review manifest.
7. [ ] Implement independently disabled switches: EMOTIONAL_SCREENPLAY=false, VOICE_ENGINE=legacy, CONTEXTUAL_SFX_MODE=legacy by default. Experimental preview may select CONTEXTUAL_SFX_MODE=directed and a valid SFX_DRIVE_ROOT_ID. When disabled, preserve exact legacy behavior; if the new Drive library is unavailable, use appropriate existing approved/procedural cues or omit optional sounds, without blocking narration. No new paid service.
8. [ ] Test with mocked Drive and one real review-only download: separation of video/audio roots, missing credentials/root, pagination, corrupt or oversized audio, rights rejection, duplicate files, invalid/ambiguous anchors, timestamp bounds, cue cap/spacing, no speech leakage, missing-cue fallback, no publishing, and unchanged legacy output. Run full regression suite and CI.
9. [ ] Compare the same private Short with voice-only versus directed SFX while keeping script, voice, footage and music unchanged. Review naturalness, timing, intelligibility and effect suitability; reject clutter. Then validate five consecutive unique review-only previews with the approved combined strategy. Record actual runtime, costs and originality evidence.
10. [ ] Request explicit approval before activation or merge. Rollback by restoring CONTEXTUAL_SFX_MODE=legacy, EMOTIONAL_SCREENPLAY=false and VOICE_ENGINE=legacy as needed. Do not modify RIGHTS_CONFIRMED.txt or publishing safeguards.


### Mandatory addition — segment-level SFX selection and cropping
Status: planned; not implemented. User approved recording this requirement on 2026-12-12. Longer recordings (including approximately 60-second SFX compilations or ambience) may be kept in Drive. Never play an entire long asset merely because a short cue was requested.

- [ ] Catalogue useful excerpts per asset, with stable segment ID, source SHA-256, category, descriptive tags, source_start_seconds, source_end_seconds, optional internal accent/peak timestamp, and rights reference. Prefer manually reviewed/labeled excerpts for composite recordings; automatic silence/transient detection may propose candidates but cannot prove semantic suitability. Do not label a guessed sound as verified.
- [ ] Keep writer responsibilities semantic: choose emotion, cue category/description, spoken anchor and before/on/after placement. Optionally specify desired length. The resolver chooses a relevant approved excerpt from the catalogue; the model must not invent source offsets or choose arbitrary file paths.
- [ ] Validate finite source bounds against probed duration, positive length, approved hash, cue relevance, and the remaining narration/video timeline. For unindexed long multi-effect recordings, skip or require review rather than blindly take the first seconds. Limit download/decoding to approved assets and configured resource budgets.
- [ ] Initial recommended excerpt lengths (tune after listening): impacts/jumpscares 0.2–1 s; comedy 0.3–1.5 s; whooshes 0.2–0.8 s; suspense risers 1–3 s; heartbeat 2–4 s; ambience 3–10 s. These are guidance, not proven optimums or compulsory effects.
- [ ] Crop source audio before applying timeline delay, e.g. FFmpeg atrim=start=SOURCE_START:end=SOURCE_END, asetpts=PTS-STARTPTS, then short appropriate fades and bounded gain, then adelay. Preserve a sharp attack for impact cues; align the relevant internal peak to the spoken anchor for hits, and the end/peak of a riser to the intended reveal. Clamp timeline placement; do not stretch or distort audio to fit.
- [ ] Preserve the existing cap/spacing, voice foreground, clipping/loudness gates, legacy mode and narration-only captions. Omit cues whose content, rights or timing cannot be established. Record asset identity, selected excerpt, source bounds, timeline start/end, anchor, gain, and skip reason in the review manifest.
- [ ] Test with a synthetic 60-second file containing distinct events at known times: extract a nonzero-offset short excerpt, verify actual content and length, align it to the correct spoken phrase, ensure the other events do not leak, check invalid bounds and missing metadata, and confirm unchanged legacy behavior. Compare full private previews by listening before activation.

Verified current limitation: main's app/niche/compose.py _mix_timed_effects takes (source path, timeline start) pairs, resamples/delays each whole source and trims only to total video duration. It does not support selecting an internal source excerpt. A separate feature-gated crop/resolver stage is required; no claim that current production already does this.

### Example optional screenplay segment
```json
{
  "text": "That was his own voice!",
  "emotion": "shocked",
  "direction": "Restrained disbelief, emphasis on own voice.",
  "sfx": {
    "category": "impacts",
    "cue": "deep cinematic hit",
    "anchor": "own voice",
    "placement": "on"
  }
}
```
The canonical script contains only text; emotion/direction/SFX are metadata. A null or absent sfx is valid. The resolver, not the writer, chooses an actual verified asset and its bounded gain.

## Next decision
Review continuous versus directed narration first. In parallel, the user may curate the independent Drive SFX folder. Keep the existing writer/originality, voice, audio, video and publishing safeguards intact. Implementation steps remain pending until audio auditions and permissions are verified. Update this document with actual evidence rather than speculative completion claims.

## Implementation update — directed performance and starter SFX
- User selected the individually directed story performance as the target reference on 2026-12-12. Uploaded audio measured 103.92 seconds at 24 kHz, mono; peak 0.6666 full scale, no digital clipping. This does not establish every emotion's fidelity or production readiness.
- Created a separate starter pack of 32 original procedural WAVs (four per category, 48 kHz mono PCM16), with descriptions, SHA-256 hashes and provenance manifest. ZIP integrity verified. User reported the sounds are good; Drive upload and Viewer permission verified. Asset checksum and service-account download verification, and explicit rights review for any new third-party sounds, remain pending. The environmental effects are synthetic textures, not real recordings.
- [Draft PR #135](https://github.com/bloodymarry536-svg/youtube-clipping-factory/pull/135), stacked on PR #134: optional screenplay schema and writer integration with canonical spoken text, four beats, 55–70 words, validated emotion/direction metadata, and up to three optional sound cues with unique anchors. Metadata persisted in fiction history. Existing default prompt retained. Regression tests added. Latest head 9020a4b881a6b44c15f17adbabfe574b3efdf29d. CI not yet confirmed green. No merge.
- Pending: integrate directed Ryan synthesis into run.py/voice.py, handle four beats independently from sentence count downstream, read and validate Drive SFX catalogue, resolve and synchronize cues, run full regression/preview tests. Do not activate until those steps and user approval are complete.

## Integration checkpoint — 2026-12-12
- Consolidated SFX root is now 1yB-bQjtZzrHRjUKq2d8bXoow4QcOG0Bi; Viewer permission verified. Both original catalogues remain separate at root; audio is under sounds/. Eight starter files moved into the matching impacts/whooshes folders, verified counts 16 and 13. Empty duplicate folders may remain; discovery handles them by ID and file name. 352 expected catalogue entries, not yet fully verified downloads. Do not use the retired folder ID.
- PR #134 and the earlier PR #135 screenplay-only head passed CI; neither merged. New experimental PR #135 head 45ca27e29b2c85f8ab53b7314f990a59c73b8add adds a read-only combined SFX probe, reserved screenplay lookup, optional DirectedRyan voice adapter, and run.py integration. The approved audition method (separate segments, Ryan identity, 180 ms gaps) is reused; dependencies lazy, PCM16 output for existing renderer, full-story legacy fallback. No live synthesis test of this integration yet.
- The opt-in implementation uses --directed-preview with --fiction-preview --drive-preview, explicitly rejects publication, and defaults off. This single review flag is a narrower implementation than the proposed independent production switches, which remain future work. Directed mode intentionally omits legacy fixed SFX while testing voice; intelligent SFX resolution, cropping and mixing are not implemented. Existing production workflow and main unchanged.
- [New CI](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/48957234279) and [read-only SFX service account proof](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/48957229749) were running at checkpoint. Probe matches both catalogues, rejects ambiguous/missing entries, and verifies one downloaded audio sample per source by SHA-256 and ffprobe. Review-only, rights not auto-approved. Do not claim successful verification until results are inspected.
- Next: confirm CI and service-account proof, address any failure, add metadata-aware cue resolution and exact cropping, then run real directed private preview and validate speech, timing, visuals and actual runtime. No merge or publication before review.
