# Fiction creative blueprint — proposed v1
2026-12-15. Genre-aware creative contract for review. Supplements hurdles.md and MASTER_TARGET_REGISTER.md; does not override production locks, rights, CTA, timing or publication approvals. No virality guarantee. No runtime implementation implied.

## Universal director
1. Research viewer demand and comparable public content; record dates, sources, audience hypothesis and unique payoff. Reject repetitive premise/angle, not merely identical words.
2. Select genre by promised viewer experience, then choose a distinct hook, protagonist, stakes, escalation, reveal and ending. Label fiction and speculative What If clearly; never imply invented scenes are actual gameplay or official news.
3. Use four story beats: hook/setup (0–4s), escalation (4–14s), complication (14–25s), payoff (25–36s illustrative). Preserve approved script word count/duration and full existing CTA contract; actual synthesized timing controls shot boundaries, and CTA must not truncate story or asset. No silent change to duration limits. Six or more scene events can fit within four beats.
4. Establish one main emotion and 2–4 supporting emotions. Direct line-level delivery, pause, speed, emphasis, intensity and speaker identity. Emotion intensity is a creative target, not a guaranteed model parameter. Evaluate CosyVoice 3 English/British reference in isolation; retain current approved voice and fallback until verified and approved.
5. Build a continuity bible: character appearance/outfit, car model/colour, props, location, time, weather, lighting, geography and scene state. Each shot must advance story or emotion. Prefer rights-cleared moving visuals; no random stock substitution for plot-critical actions. Reacquire, rewrite premise before production, or hold if unsuitable. Do not fabricate provenance.
6. Direct edit, captions and sound from same timed events: shot length varies by genre and action; cut on meaningful change, not arbitrary timer. 1080x1920/60fps per existing contract; preserve subject and safe caption area. Measured 1–2-word captions (3 when needed), emphasis only on key words. GIFs contextual, optional, within existing size/duration limits. Maintain consistent grade, legible action and no misleading overlays.
7. Mix foreground narration, story-specific music and ambience, SFX on motivated events, deliberate silence. Target existing ~-14 LUFS and no clipping/masked narration. Missing optional music/SFX/GIF: use eligible alternative or skip, report exact missing asset; missing plot-critical visual or intelligible voice: hold.
8. Verify actual MP4 playback, continuity, story clarity, hook/payoff, timing, audio and rights. Compare against publication history for premise, script, shot and cut similarity. Preserve existing full CTA and upload approval. No quota-driven publishing.
9. Record analytics at matched ages (e.g. 24h, 72h, 7d when available), feed exposure, stayed-to-watch, engaged views, retention, geography, subscriber conversion and costs. Record sample size and unknown metrics. Test one principal variation, retain failures and scale evidence-backed formats.

## GTA audience identity — all genres
- A story must be recognizably GTA-related in substance, not just keyword decoration. Establish an appropriate in-world anchor (location, character, NPC behavior, or game-related premise); avoid unsupported game mechanics or official claims.
- Lead title with the specific hook and meaningful GTA anchor, not a boilerplate FICTIONAL STORY prefix. Retain clear fan-fiction/POV/What If labeling in title or visible opening and description; use relevant genre-specific metadata and hashtags.
- First 1–2 seconds: communicate the specific premise and GTA context with a relevant opening shot plus readable text and/or voice. Do not mislabel AI imagery as actual gameplay or use uncleared footage. Fiction disclosure remains mandatory; changes to required narration prefix need coordinated validator tests and approval.
- Review actual final title, description, tags and opening playback before release. Compare viewer choice and matched-age audience outcomes; packaging is a hypothesis, not a viral guarantee. See ../hurdles.md H15.

## Genre cards
| Genre | Hook mechanism | Four beats (H/E/C/P) | Main + supporting emotions | Voice and edit | Sound and payoff |
|---|---|---|---|---|---|
| Horror | Impossible sight or rule broken | Anomaly / investigate / threat closes / disturbing reveal | Fear + curiosity, anxiety, shock | Controlled low voice, suspenseful pauses, slow establishing then precise fast cuts, consistent dark grade | Drones, room tone, footsteps, silence before reveal; recontextualize opener |
| What If | Clear counterfactual with visible consequence | Hypothesis / immediate effect / second-order consequence / surprising logical result | Curiosity + wonder, tension, surprise | Clear energetic explainer, illustrative simulations, readable cause-effect graphics | Motif builds with consequences; concrete answer, not invented fact |
| Comedy | Relatable problem or visual incongruity | Setup / expectation / escalating mishap / punchline or callback | Amusement + surprise, embarrassment, relief | Deadpan or lively, pause before punchline, reaction cuts, no forced meme spam | Sparse comic accents, silence before joke; end on laugh, not explanation |
| Action / escape | Immediate stakes and visible obstacle | Danger / attempt / reversal / escape or cost | Excitement + urgency, fear, relief | Brisk clear speech, action-matched cuts, coherent geography, slow moment before decision | Engine/impact/ambience when matched, rhythmic music; earned outcome |
| Mystery / thriller | Specific unexplained clue | Question / clues / false assumption / fair reveal | Curiosity + suspicion, anxiety, surprise | Investigative controlled voice, clue closeups, visual callbacks | Subtle pulse, clue accent, silence at reveal; clues make ending fair |
| Revenge / justice | Clear fictional injustice | Wrong / stakes / decisive choice / earned reversal | Anger + sadness, determination, satisfaction | Restrained anger, escalating delivery, reaction and decision shots | Low tension to resolved motif; consequences not gratuitous violence |
| Emotional / tragedy | Human bond or meaningful loss | Bond / conflict / difficult choice / emotional consequence | Sadness + hope, fear, regret or relief | Warm intimate voice, longer meaningful shots, quiet pauses | Sparse piano/ambient, natural room tone; earned emotional resolution |
| Adventure / discovery | Extraordinary place or object | Discovery / exploration / obstacle / reward | Wonder + curiosity, excitement, surprise | Bright expressive voice, spatially clear reveals, varied shot scale | Expansive music and local ambience; memorable visual discovery |
| Crime fiction | Unexpected betrayal or suspicious event | Incident / conflicting motive / reversal / consequence | Tension + suspicion, anger, shock | Gritty controlled narration, readable character reactions | Restrained pulse, silence before twist; fictional consequence without actionable criminal instructions |

## Variation library
Choose a different combination when history indicates repetition: hook (visual contradiction, question, urgent stakes, unusual rule, character conflict, comic setup); perspective (first person, third person, dialogue, witness); setting; protagonist; narrative mechanism; emotional intensity curve; reveal type (callback, consequence, irony, discovery, reversal); shot grammar; music motif; caption emphasis. No random change solely to satisfy uniqueness; preserve genre coherence. Avoid recurring haunted car/motel/phone plots unless materially new.

## Per-Short director manifest (proposed fields; map to existing schema before implementation)
- blueprint_version, genre, subgenre, experiment_id, demand_evidence, target_audience, viewer_payoff, fiction_label, premise, hook_type, novelty_evidence
- continuity_bible, four_beats, main_emotion, supporting_emotions
- narration_lines: text, emotion, intensity_target, delivery, pause, speaker_id, measured_start/end
- scenes: beat_id, action, required_subjects, continuity_state, asset_id, rights_evidence, source_type, cut_range, measured_start/end, camera/edit, caption_tokens, sfx_events, music_cue, optional_gif
- audio_mix, CTA_contract, missing_asset_report, quality_verdicts, rejection_reasons, publication_id, matched_age_analytics, cost, learning
Validate IDs, timing coverage, continuity, rights, script-to-scene correspondence, originality and required fields. Do not invent metrics or asset availability.

## Pilot examples (premises, not ready-to-render scripts)
Horror: a car follows its own driver; reveal must show a coherent time loop using matching vehicles/character.
What If: Vice City loses electricity for 24 hours; visually show first consequence, cascading change, surprising resolution; label speculative.
Comedy: a getaway driver accidentally becomes the getaway vehicle for the wrong crew; coherent setup and visual punchline.
Action: a courier must deliver a package before the bridge closes; visible obstacle, reversal, earned result.
Mystery: a radio broadcasts tomorrow's traffic report; plant clue before payoff.
Revenge: a dishonest rival takes credit; a public reversal exposes the truth.
Emotional: a final voicemail changes a character's decision.
Adventure: a strange signal leads to a hidden underwater room.
Crime: a fictional crew discovers its alibi contradicts a harmless public clue.

## Acceptance / rollout
One private gold-standard pilot first (horror proposed, subject to eligible assets and demand evidence), then one What If and one comedy to validate genre variation. Compare actual playback, owner review, rights, continuity, voice performance, runtime cost and existing regression tests. No claims of improvement from green CI alone. No publishing or merge without existing approval; no new paid service. Reconcile current fiction implementation and master register before code changes. Internal creative review: hook, payoff, coherence, originality, visual match, voice acting, sound, editing each rated 0–5 with written evidence; proposed minimum 4 each, no safety/rights failures, calibrate after pilots. Scores are human/automated review judgments, not virality probabilities. Audience outcome remains unknown until measured.

## Evidence-informed short-format experiment — 2026-12-15
See ../hurdles.md audience evidence snapshot. Studio AI reports 19.06% channel stayed-to-watch; top five by views are 15–22s and GTA-titled. Two recent fiction Shorts are 27s with 0 and 2 views in their first 13h. These observations do not establish that length or genre caused low views.
Proposed pilot variant (requires owner approval of any change to existing duration/CTA constraints): 15–22s total, one principal visual payoff, four micro-beats: 0–2s immediately show the game-world hook; 2–6s show concrete first evidence/action or setup; 6–12s advance with one meaningful complication/comparison; 12–18s or remaining approved time deliver earned reveal/punchline. Preserve clear fan-fiction/What If disclosure, rights, and complete existing CTA until separately revised by owner. Do not silently crop CTA or compress narration to unintelligibility. Test no-narration/short narration visual-first variants only if approved voice requirements allow. Real gameplay and synthetic illustration are distinct categories; never fabricate game mechanics/news or call AI footage proof. Prioritize verified visual comparisons, discoveries, NPC humor, short fictional POV experiments, then expand cinematic genres as evidence warrants. Compare with longer baseline at matched age, shown-in-feed, stayed-to-watch, AVD/APV, geography and engaged views. Do not infer a winning format from a single low-count Short. Initial stayed-to-watch target 30%, then exceed 37.73% reference on meaningful samples; not a release guarantee.
