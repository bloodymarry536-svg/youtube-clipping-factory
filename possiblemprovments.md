# Possible improvements — living backlog

Keep the first release small. Items below are proposals, not deployed features or measured improvements. Update status only with test/run evidence.

## First release
- [x] Candidate stage timings and failure/rejection trace committed (PR #91).
- [x] Distinguish estimated caption timing from transcription.
- [x] Google Drive OAuth and upload/download integrity smoke test passed (run 46821039297, attempt 2).
- [x] Lightweight atomic checkpoint foundation and tests committed; new revision CI must be checked.
- [x] Opt-in local cinematic background checkpoint reuse integrated (`NICHE_RESUME_VISUALS=1`); tests added. Revalidates input hashes, renderer code, marker, output hash and stream durations. Extra file hashing occurs only in opt-in mode.
- [x] Port narration-aware local filename matching from PR #89 to current foundation; estimated timing, no claim of visual recognition.
- [ ] Verify actual interrupted/resumed runs with FFmpeg and measure overhead; durable cross-run recovery and remaining stage integration still pending.
- [ ] Review/reconcile experimental PRs #89, #90 and #91 with current main, run CI and isolated smoke tests before merging.

## Deferred enhancements
- [ ] Progress-aware soft deadlines, bounded adaptive extension and hard overall time ceiling. Slow progress is not a stall. Use byte/frame counters, monotonic clocks and existing subprocess/network timeouts; no continuous AI watchdog. Honor remaining workflow time and preserve recoverable work.
- [ ] Retry transient network failures with bounded backoff; honor Retry-After within budget; resume partial downloads only with validated range/identity support. Do not endlessly retry invalid credentials or denied permissions.
- [ ] Durable checkpoint persistence across runner loss, dependency invalidation, input/config/code fingerprints, output hashes and revalidation. Protect live checkpoint media from rotation. No claim of cross-run recovery until tested.
- [ ] Truth-first claim/evidence gate, provenance and commercial rights checks, adversarial false-claim tests. AI agreement is not evidence. Uncertain results abstain or use an honest fallback.
- [ ] Script-aware media router: cached/local assets first when suitable, dynamic provider ordering, metadata shortlist before sampled frames, real evidence for scores and explicit unknowns. Bound downloads, time and API calls.
- [ ] Creator permission registry with commercial-use scope, attribution, source, expiry and underlying third-party rights. Only authorised download methods.
- [ ] Google Drive media adapter and safe two-oldest-out/two-verified-in rotation under 5 GB allocation; preserve 2 GB account reserve; locking, pinning, recovery journal and deletion safeguards. Never delete personal files or active assets.
- [ ] Honest health dashboard, automatic fallback and deduplicated publication reconciliation. No fabricated success.
- [ ] Premium typography, actual narration timestamp alignment, original animation, thumbnail/SEO improvements; preserve working voice, captions, transitions and audio.
- [ ] Benchmark resource cost and quality on identical inputs. Aim for zero added paid services and under 10% verification overhead; these are targets, not measurements.
- [ ] Periodic audience learning and revenue optimisation after Shorts reliability. Other business systems deferred.

## Release discipline
No speculative complexity in the initial release. Keep main and existing YouTube credentials intact until reviewed tests pass. Do not report deployment, live rotation, hallucination-free operation or recovery as complete without corresponding evidence.
