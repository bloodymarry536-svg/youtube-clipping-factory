# Emotional narration — implementation plan and progress
Updated: 2026-12-12 (IST)
Status: experimental; production activation not approved.

## Objective
Create natural, context-aware storytelling with a consistent voice artist, expressive screenplay and native emotional synthesis. Minimum code changes, maximum verified improvement, zero additional spending. No recycled audio demonstrations or artificial pitch/whisper effects.

## Verified progress
- [x] Fresh A/B Kokoro Fenrir auditions: old paragraph vs furnished screenplay. Both generated successfully; user reported no meaningful improvement.
- [x] Ryan (Qwen3-TTS 1.7B CustomVoice) fresh furnished-story audition: successful CPU run, 27.76 seconds of speech, 186.39 seconds measured model load plus generation. User reported progress. This is a candidate, not production approval.
- [x] 29 emotional directions using identical words "HEY, I AM OK": workflow successful; combined audio received and user responded positively. Individual emotion fidelity remains subject to listening review.
- [ ] Continuous versus individually directed narration of the same new 179-word story: both jobs in progress at last check; no artifacts yet. Deliberate stress test, not a production duration target.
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

## Next decision
Review continuous versus directed narration first. Implementation steps remain pending until the audition establishes the appropriate synthesis strategy. Update this document with actual evidence rather than speculative completion claims.
