# Lean automation engineering policy

Scope: GTA NEXT Shorts first. Apply the same principles when other systems are developed.
Protect existing voiceover, captions, transitions, music, uploader and rights controls.

## Five permanent development principles

- **Reuse before reinventing.**
- **Evidence before confidence.**
- **Efficiency before complexity.**
- **Working product before perfection.**
- **Revenue before unnecessary expansion.**

Before adding a module, evaluate maintained open-source alternatives for licence, security, dependencies, actual functionality and measured overhead. Adopt only what improves the working product; do not treat a clean security scan as proof of safety or correctness. Keep nonessential enhancements in `possiblemprovments.md`. Revenue objectives never override rights, factual accuracy, security or publication safeguards.

## Required for every new stage
- Define actual inputs, expected outputs, dependencies, evidence and failure modes.
- Prefer deterministic checks; AI only when necessary, within a bounded call/time budget.
- Distinguish observed facts, inference, unknown, rejection and failure. Completion is not verification.
- No invented sources, permissions, analytics or success. AI agreement is not independent evidence.
- Fail closed on rights, factual claims, destructive writes and publication.
- Reuse unchanged validated outputs, invalidate downstream dependencies on changes.
- Retry only the failed stage, where its inputs remain valid; no unbounded retries.
- Use existing timers and progress events rather than a continuously running AI watchdog.
- Measure wall time, API calls, storage and failure rate against the same baseline inputs.
- Do not merge on unverified green claims: inspect actual CI results and conduct isolated smoke tests.

## Roadmap in implementation order
1. Stage diagnostics and truthful reporting (initial implementation in this PR).
2. Durable, atomic checkpoints keyed by input and implementation digests; dependency invalidation and bounded recovery. Start with media, narration and render, not every trivial operation.
3. Evidence gates: actual claim support, media licences/provenance, measured outputs. No claim of zero hallucinations.
4. Drive media adapter and guarded 2-out/2-in rotation. Verify two replacements before evicting eligible media; maintain active pins, reserve, lock and recovery journal. No personal file deletion.
5. Script-aware media routing: local cache first; rights-verified providers on demand; metadata shortlist before inspecting sampled frames. Score only measured or explicitly estimated attributes. Prefer honest illustration or abstention to unrelated footage.
6. Shadow render and benchmark: compare with current production on identical inputs. Initial target: zero paid calls, no added continuous agents, aim for under 10% incremental verification overhead; measure before enforcing. Do not count acquisition/render changes as verification overhead.
7. Integrate after review and green tests, then premium typography, thumbnails/SEO and periodic audience learning.

## Current boundaries
This PR records candidate stages and timing; it does not implement resumable execution,
active cancellation, semantic truth verification or Drive rotation. Existing workflow
timeouts remain in place. Do not interpret a completed stage as verified truth.
