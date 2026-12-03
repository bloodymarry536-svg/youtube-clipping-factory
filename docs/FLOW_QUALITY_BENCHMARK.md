# Flow competitiveness benchmark — experimental Short V2

Status: proposed acceptance policy, not a measured capability. No claim of parity until actual side-by-side review. Applies to every candidate before any future production enablement; existing production is unchanged.

## Reference and method
Use operator-supplied, rights-cleared Flow clips alongside licensed real footage; record reference digest and provenance. Compare full-motion clips at normal playback speed, same portrait presentation, and without judging quality from resolution alone. Inspect the opening, action timing, and every narration beat. Record reviewer, asset and rendered-video hashes, evidence timestamps, scores and failure reasons. Do not label illustrative or generated footage as actual GTA gameplay or source evidence. No paid generation or model calls are required.

## Human scoring (0–5 per criterion)
| Criterion | Weight |
|---|---:|
| Visual detail and realism (or intentional coherent game style) | 25 |
| Action, motion and camera quality | 20 |
| Narration-to-footage relevance | 20 |
| Composition, crop and lighting | 15 |
| Temporal consistency and artifacts | 10 |
| Visual diversity | 10 |

Weighted score = sum(weight * rating / 5). Proposed threshold 85/100, with no criterion below 3/5. Compare separately against scored Flow reference clips; passing threshold alone does not prove parity. Use the same rubric for reference and candidate. Missing evidence is unreviewed, not a pass. A single reviewer is subjective; calibrate against multiple reviewed examples.

## Hard rejection gates
Reject missing rights/provenance, misleading labels, unrelated filler, severe temporal artifacts, unintended duplicate footage, invalid streams, or missing narration/caption coverage. Preserve locked V1 audio, CTA, and orchestration. Verify 1080x1920 60fps final output; distinguish native motion from repeated/upconverted frames. Require two relevant fresh sources for an accepted experimental Short under existing gates. No automatic publication until the unified experimental output is reviewed and approved.

## Efficient implementation order
1. Finish per-source review isolation and action-window validation in unified index.
2. Use reviewed metadata and bounded shortlist (12 candidates, 3 Drive attempts). No library-wide frame decoding on every render.
3. Run one preview-only Short V2; save shot decisions and review evidence.
4. Compare with actual Flow references, record score and defects; improve only demonstrated bottlenecks.
5. Enable no new production gate or publishing path without explicit reviewed integration.
