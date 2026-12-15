# Channel growth hurdles
Updated: 2026-12-15. Owner-directed issue register. Supplements [MASTER_TARGET_REGISTER](docs/MASTER_TARGET_REGISTER.md); does not replace its milestones, locks, approval boundaries or release safeguards.

## Accountability and evidence
The team has prioritized production automation before demonstrating audience demand and repeatable viewer satisfaction. Green CI, successful renders and upload counts are not evidence of audience growth. Owner previously reported repeated billboard topics, footage and cut positions. Current low-view concern is owner-reported; private Studio metrics have not been obtained in this review. All other proposed causes below are hypotheses until measured. Do not claim that YouTube is suppressing the channel, that a format is profitable, or that a fix works without evidence.

## Open hurdles (ranked proposed investigation priority)
| ID | Priority | Hurdle | Evidence / acceptance criterion |
|---|---|---|---|
| H01 | P0 | Missing audience analytics and distribution diagnosis | Capture authorized Studio baseline: last 28 days and per Short, shown in feed, stayed to watch vs swiped away, engaged views, average view duration and percentage viewed, retention curve, geography, traffic source, subscribers and upload age. Record unavailable fields explicitly. Distinguish low exposure from poor viewer choice and retention. |
| H02 | P0 | Audience demand not validated | Research USA, UK, Canada, Australia demand using fresh public trend and comparable channel evidence. Log sources, dates, comparable view velocity/age, competition, novelty and viewer payoff. Do not rank genres as proven without evidence. |
| H03 | P0 | Repeated topics and angles | Owner reported repeated billboard stories. Check actual publication history for event, premise, semantic script similarity and angle; reject near-duplicates before rendering; verify across runs. |
| H04 | P0 | Reused footage and cut positions | Owner reported identical clips/cuts. Persist asset hashes, near-duplicate signatures, time ranges and exposure history; demonstrate distinct timelines and reject re-encoded duplicates. |
| H05 | P0 | Footage irrelevant to narration / GTA aesthetic | Require rights-cleared scene-level action and subject fit, honest fictional or illustrative labeling and actual playback review; reject misleading opener and unrelated clips. |
| H06 | P1 | Weak hooks and opening visuals | Deliver specific curiosity or payoff immediately; align first shot, text and voice; measure stayed-to-watch and early retention against matched baseline. No misleading clickbait. |
| H07 | P1 | Predictable scripts and weak payoff | Use original story-specific beats, meaningful escalation, credible ending; explicitly distinguish fiction from actual game facts. Test different premises, hooks and endings rather than superficial word swaps. |
| H08 | P1 | Robotic narration and insufficient emotion | Compare existing narration with CosyVoice 3 English (including British reference if rights-cleared). Test consistent identity, intelligibility, natural pauses and emotion transitions; one main emotion plus 2–4 supporting emotions. Benchmark CPU/GPU time, quotas and license/voice rights before optional provider integration; retain approved fallback. |
| H09 | P1 | Weak gaming payoff and differentiation | Test genuine discoveries, mysteries, experiments, challenges and clearly labeled original GTA fiction; compare with standalone horror/psychological stories only within approved scope. Require specific viewer payoff and appropriate visuals. |
| H10 | P1 | Competition and channel positioning | Analyze successful comparable English-language Shorts and underserved angles; record sample, age, format and demand evidence; adapt principles, never copy scripts or unauthorized footage. |
| H11 | P2 | Editing/audio not aligned to story | Align music, SFX, captions, transitions and shot pacing to emotional timeline; preserve narration clarity, audio safeguards and rights; log missing assets; do not block solely for optional SFX. Verify rendered playback. |
| H12 | P2 | Publishing time and packaging | Test titles, opening frames, timing and cadence with comparable cohorts and actual geography data. Treat timing as secondary until distribution/retention evidence supports changes. |
| H13 | P0 | Missing closed-loop experimentation | Maintain per-video experiment ledger: hypothesis, single principal change, baseline, assets, publication ID, elapsed age, metrics, sample size, cost and outcome. Include failures. Avoid causal claims from uncontrolled comparisons. |
| H14 | P0 | Business outcome not established | Track monetization eligibility, returning viewers, subscriber conversion, actual revenue and attributable cost when available. No fictional revenue or guaranteed views; scale only demonstrated sustainable formats. |

## Proposed internal diagnostic targets (not YouTube rules or guarantees)
Stayed to watch >=75%, average percentage viewed >=90%, first-three-second retention >=85% where available, combined target-country share >=60%. These are provisional stretch targets from the discussion, not release gates. Calibrate against actual channel baseline, duration, sample size, and available metrics. Missing metrics are unknown, not zero.

## Execution order
1. Obtain authorized analytics and publication history; diagnose H01 and establish H13 baseline.
2. Validate demand/competition and audit originality/visual fit (H02–H05, H10). Reuse verified existing gates rather than rewrite.
3. Select a small set of distinct, evidence-backed story candidates; run controlled hook/payoff and voice experiments with private previews and existing approvals.
4. Publish only through approved safeguards; compare matched-age outcomes and record uncertainty. Use actual evidence to prioritize H06–H12.
5. Review business outcomes (H14); stop scaling failed formats, retain proven ones.

## Status and safeguards
All hurdles remain OPEN for audience-outcome verification; existing engineering fixes may partially address them and should be reconciled with the master register, not duplicated. No change to runtime, schedules, protected files, rights files, or production voice is authorized by this document. No paid spend, merge or publication without existing required approvals. Do not force uploads to satisfy quotas. Update each hurdle with date, exact evidence/commit, owner, status (OPEN / TESTING / VERIFIED / BLOCKED), next action and actual measured outcome. CI alone cannot close a growth hurdle.
