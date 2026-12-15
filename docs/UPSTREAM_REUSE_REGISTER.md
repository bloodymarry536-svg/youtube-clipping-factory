# Upstream reuse register — 2026-12-15
Owner request: reuse existing filmmaking capabilities instead of rebuilding. Supplements FICTION_CREATIVE_BLUEPRINT.md and hurdles.md. Audit only, not production integration.

| Upstream | Verified root software license | Candidate paths (directory listings verified; implementation not yet audited) | Decision |
|---|---|---|---|
| [Wind Comic](https://github.com/ChrisChen667788/wind-comic) | [MIT](https://github.com/ChrisChen667788/wind-comic/blob/main/LICENSE) | lib/hook-audit.ts, pacing-audit.ts, pacing-gate.ts, genre-shot-packs.ts, emotion-curve.ts, emotion-camera.ts, continuity-sheet.ts, audio-ducking.ts, vision-audit.ts, shot-quality-gate.ts | First audit: hook, pacing, genre, emotion and continuity functions; port only small compatible tested components, preserve copyright/permission notice. README says pacing gate defaults to warning, not blocking. |
| [Toonflow](https://github.com/HBAI-Ltd/Toonflow-app) | MIT (LICENSE checked) | packages/teams/storyboardTeam/{members,skills,knowledge}, packages/ffmpeg, packages/providers | Second audit: storyboard team role contracts; avoid importing full UI/service stack. Preserve notices. |
| [ChangJi](https://github.com/changji-ai/ChangJi) | Apache-2.0 (LICENSE checked) | src/gates/checks.cpp, src/gates/checks.hpp, src/pipeline, src/stages | Third audit: voice-first measured shot durations, numeric quality verdicts and bounded shot recovery. Keep degraded takes private; do not adopt fail-open publishing. Preserve license, applicable NOTICE, attribution and modification notices. |
| [StoryMind](https://github.com/LinHao-city/StoryMind) | AGPLv3 (LICENSE checked) | tools/planning/{storyboard_planner.py,character_sheet.py,scene_consistency.py,prompt_enhancer.py} | Reference architecture only for now; no source copy or dependency until AGPL obligations and compatibility are reviewed. Commercial use is not categorically forbidden. |
| [CosyVoice](https://github.com/FunAudioLLM/CosyVoice) | Not reverified in this audit: GitHub connector redirect/read failed | English emotional voice provider | Resolve upstream move, verify code and exact model-weight licenses, voice consent and local benchmark before integration. |

## Implementation order
1. Inspect existing fiction pipeline and exact upstream files/tests at pinned revisions. Map each candidate to a real gap, especially H06/H07/H05/H08/H11. Do not duplicate existing code.
2. Prioritize Wind Comic's hook/pacing checks and emotion/genre shot direction. For permissively licensed code record file-level attribution and notices; audit dependencies, embedded prompts/assets and provider/model terms separately. Prefer minimal isolated ports compatible with Python.
3. Evaluate Toonflow storyboard roles and ChangJi measurable shot gates. Keep existing local/Drive renderer, rights checks, audio safeguards, publishing approval, and no paid services. No external secrets sent to upstream.
4. Run regression tests and private horror/What If/comedy pilots; compare actual playback against current baseline. Record costs and missing media; hold plot-critical failures. No green-CI-only success claim.
5. Validate audience outcome independently. None of these repos proves virality or solves H01/H02/H13.
No upstream code copied, installed or executed in this audit. No production changes, merges or uploads authorized by this register. Root license is not blanket clearance for weights, media or dependencies.
