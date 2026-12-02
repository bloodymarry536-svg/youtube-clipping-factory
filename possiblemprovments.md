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

## Verified milestone and reuse-first evaluation (2026-12-02)
- [x] Controlled external-media-to-Drive-to-render workflow succeeded in run 46839586015; artifact 15584083164 (25,164,915 bytes). Actual visual/audio quality review pending. One pinned CC0 beach clip is illustrative, not proof of dynamic discovery or relevance.
- [ ] Review the experimental Short manually before production integration.
- [ ] Agent-Reach (MIT, source commit 8d9ecc1f5521fe7d223cde782aaa4005695e2671, package 1.6.1): evaluate read-only research channels. Do not run broad setup, import cookies, use account sessions or allow it access to production credentials. Do not install the unrelated PyPI package.
- [ ] NVIDIA SkillSpector (Apache-2.0, source commit 6fbea4d5f2500435ae0cd66ee9ca794d89afe927, package 2.13.7): isolated static-only review of Agent-Reach's skill, with no repository secrets or write permissions. Workflow committed, actual report pending. Scanner has substantial dependencies; keep outside per-Short runtime. Static results do not establish full package security or factual accuracy.
- [ ] Evaluate candidates only after reading findings, reviewing executable dependencies and measuring overhead; do not automatically approve installation.

## Second experimental Short — user review (2026-12-02)
- [x] Run 46843942074 completed; user confirms narration gaps, smooth transitions and multiple local B-roll clips are good. Preserve these.
- [ ] Increase excitement selectively at hooks/reveals; avoid forcing generic questions or raising energy everywhere.
- [ ] User did not observe fresh external footage. Acquisition/Drive round trip alone is not usage proof. Record actual selected asset, provenance, source offset and duration per rendered shot; report new versus existing media accurately. Do not force irrelevant fresh media.
- [ ] Action-aware editing: fixed ~2-second shots and occurrence-based seek offsets can interrupt a satisfying action before its payoff. Preserve setup, action and resolution when relevant; use variable shot durations within the measured narration timeline. Use existing FFmpeg plus evaluate PySceneDetect and Auto-Editor motion analysis before custom development. Scene boundaries and motion are not semantic action completion; verify action windows by reviewed metadata or bounded visual analysis, mark unknowns and use safe fallback. Cache analysis per asset digest; no continuous AI or whole-library per-render analysis.
- [ ] Compare a small set of reviewed action windows with the fixed-cut baseline using the same narration and footage; inspect actual output before enabling by default. Retain existing audio/captions and transitions.

## Third experimental Short — adaptive cut prototype (2026-12-02)
- [x] Committed opt-in variable-duration source-fit editing, using existing FFmpeg/FFprobe; no loops in this mode, 1.4–6s normal shots, up to 8s for a reviewed action window.
- [x] Added optional SHA-256-bound reviewed action windows; no actual clip is asserted to contain a completed stunt without review. Unreviewed timing is explicitly heuristic.
- [x] Added executed FFmpeg shot report (asset, source interval, duration, external provenance); prefer relevant external media, never force unrelated media. Slightly faster experimental hook while preserving sentence gaps.
- [ ] Third isolated render and CI verification pending. No production deployment. Dynamic source discovery, actual reviewed action metadata and semantic completion detection remain open. Adaptive checkpoint reuse is disabled until report validation is included.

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

## Mandatory fresh-media policy (2026-12-02)
Exactly two distinct newly acquired clips must appear in each accepted Short; existing local, Drive and authorised YouTube clips flexible. Prototype searches Commons CC0 metadata for narration concepts, checks source/derivative hashes, uploads exactly two new derivatives with existing Drive adapter, then requires both to receive at least 2.5s planned screen time and appear in executed FFmpeg report. Fail closed when insufficient; no unrelated filler, no deletions, no publishing. Metadata screening is not independent rights review; semantic relevance uses title hints. Drive library retrieval and authorised YouTube reuse remain pending; no production change. No guarantee of near-duplicate detection across unrelated encodes. Prior adaptive run 46847905139 completed with four 6s shots, zero external and zero reviewed action windows.

## Discovery reliability follow-up
Run 46850367099 failed closed: no two CC0-screened clips found. Expand concept queries (including billboard/freeway), remove structured-data CC0 dependency, screen returned file metadata for CC0 or exact CC BY 3.0/4.0 licence URLs, preserve creator/source/licence/change credits in artifact and proposed description. Reject NC/ND/SA and restriction metadata. Seven search queries, up to eight candidate downloads, 180s acquisition budget; no new dependencies. Still isolated and not approved for publication; source rights, actual relevance and near-duplicate checks require review. CI and live run pending.

## Pexels provider experiment — reuse first
MoneyPrinterTurbo (MIT; pinned 7248b48f4ce89b1601f5aedc07b629792e0d5087) material.py reviewed. Adapt its smallest suitable portrait rendition and provenance patterns, retain upstream licence; no full framework or new package. Optional PEXELS_API_KEY enables bounded API search and Commons fallback. Provider IDs and downloaded byte hashes are checked; Pexels original checksum is locally calculated, not provider verified. Full credits and source-page links retained, no signed stock download URLs persisted. User must supply a free API key via GitHub Actions secret, accept provider terms, and review final visuals and third-party rights; no production publishing. Existing Drive and authorised YouTube reuse still pending. No automated collection for model training, no public stock redistribution.

## Fourth video creative review
Uploaded 24.3s sample has Wikimedia promotional graphics during the first ~9s despite passing two-fresh-clip checks. Reject obvious promotional/graphic titles in both providers; title filter is not visual recognition, frame review remains mandatory. User requests flowing commas, 200ms less added sentence silence, warmer excited conversational delivery, complete existing like/subscribe/share CTA. Experimental pacing now uses +2–9% rate and +4–10Hz pitch, removes ordinary commas from TTS input (preserves numeric separators), reduces inserted gaps by 200ms, and measures full existing CTA duration with FFprobe; reject outside 0.3–8s or established runtime/coverage gates. Music duration follows the outro; no new engine. Native TTS pauses and emotional effect require listening test. No competitor comparison until reference clips are supplied or inspected. No production changes.

## Vision reliability — targeted fix
Live run 46862384697 rejected all eight candidates; previous logs conflated malformed responses, provider failures and content rejection. Use live OpenRouter catalogue filtered to explicit :free image-input/text-output zero-priced models, bounded positive existing car clip and synthetic text-slide negative controls before heavy install, pin a passing model, log classified failures without credentials, stop acquisition on unavailable provider. No new dependencies, no paid fallback, no changes to locked audio/voice/CTA. Persistent local B-roll catalogue and Drive reuse deferred until vision controls pass. Pexels new keys paused, Pixabay docs rate limited; neither required.

## Offline footage catalogue
Run 46868099519 found four free vision models, but both preflight attempts returned HTTP 429. No repeated vision requests. Separate local catalogue workflow measures existing MP4s, samples frames, flags possible duplicates, emits review sheets and SHA-bound pending review template. Cache keyed to sources/code, artifact 30 days. No AI calls, no heavy TTS dependencies, no production or locked settings changes. Persist actual descriptions only after visual review; integration and fresh-source review remain pending.
