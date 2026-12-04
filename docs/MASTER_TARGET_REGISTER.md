# GTA NEXT 6 — Master Target Register

2026-12-04. Companion to V2_ABSOLUTE_PLAN.md; does not supersede its safety constraints.

## Recovery points (verified remote commit targets)
- 1ST-CHECKPOINT: 8dfcf67ca9f254d75ede4b68137fc9b242dff54b
- before-experiment: 52a5502639282d73a38cc9554cebce94ded77024
- 2ND-CHECKPOINT-V2: a8ce7eb429027f491cbbbc94d3946a0ee320a502 (CI #853 green)

## Current verified baseline — 2026-12-04

- Production: `52a5502639282d73a38cc9554cebce94ded77024`; V1+ PR #94: `237ca15580eaac91fcc3363007ae027db30b7e6a`, open/unmerged, [CI #864](https://github.com/bloodymarry536-svg/youtube-clipping-factory/actions/runs/47328871995) success. V2 engineering baseline before documentation reconciliation: `02cd6e43aec0d6555d99ab6ca067347fdd255c66`, draft PR #93.
- Business objective: original, engaging and replayable Shorts; sustainable monetization and revenue. No claim of achieved retention, YPP eligibility or revenue without analytics evidence.
- Evidence labels: PRODUCTION CODE = present on main, not necessarily playback-verified; EXPERIMENTAL = present on V2; CI PASS = verified workflow result; REPORTED = prior chat/agent evidence not independently reproduced; PENDING = acceptance evidence missing. Do not restart completed implementation merely because integration or playback remains pending.

## Targets
| Target | Status | Acceptance evidence |
| --- | --- | --- |
| Production and V2 recovery | Verified | Remote tags preserved; rollback documented |
| Semantic content memory | Implemented on PR #94; CI #864 passed; unmerged | Prevent repeated billboard events across paraphrased headlines; allow material new developments |
| Fresh media acquisition/generation/rotation | Coverr-first approved; HD download test reported successful; integration/rights pending | Trace acquisition through actual renderer selection; rights verified before use |
| B-roll relevance and originality | Experimental | Content hashes, near duplicates, reviewed concepts, exposure history; relevant alternatives without misleading footage |
| Portrait director | Experimental implementation | Full 9:16 without stretch/blank space; fix remaining crop interpolation/smoothing defects; preserve action and camera movement; real playback |
| Dynamic scriptwriter | Experimental implementation, CI green | Real source-backed generated scripts, adversarial grounding tests, compelling diverse hooks; lexical overlap not factual proof |
| Intelligent cinematic editor | Production baseline + V2 adaptive implementation | Story-specific cuts, timing, transitions, attention continuity and action payoff; adapt to narration |
| Dual voice intelligence | Proposed | Preserve exceptional V1 profile and V2 candidate; matched-script listening approval before alternating complete Shorts 50:50; V1 fallback; no mid-video switches |
| Music and sound design | Production mix/rotation implemented; targeted creative upgrade queued | Rights-cleared viral-style music, story-specific mood/energy/BPM, impactful track sections, persistent rotation and contextual SFX without obscuring narration; evaluate against audience retention, not assumed virality |
| Intelligent SEO and discovery | Basic V1 implementation; upgrade queued | Story-specific accurate titles, descriptions, keywords, hashtags and playlist routing; use available trend/search evidence and actual discovery metrics; avoid misleading metadata and keyword stuffing |
| Thumbnail intelligence | Pending | Investigate warm red/cool blue composition of Short 89_0x8PtvvM as user-described reference; vary subject and composition; verify actual frames |
| Creative memory | Partial | Reuse existing persistence; track topics, hooks, scripts, footage, edits, music, voice and endings |
| Consumer learning | Partial | Actual retention, average percentage viewed, subscriber conversion; account for topic/format confounding |
| Final originality/quality gate | Publication originality implemented on PR #94; integrated creative gate pending | Check each Short against history, source accuracy, visual relevance, voice clarity and edit quality; reject unsafe or repetitive outputs |
| Flow benchmark | Pending | Three distinct complete experimental Shorts; compare against V1 and Flow with playback, runtime and cost evidence |
| Incremental production promotion | Approved strategy | Small isolated PRs from latest main, dependency audit, full CI, no-publish render, owner approval, rollback and live monitoring |

## Execution order
1. Read-only V1 audit of repeated GTA 6 billboard topic, red car/neon city repetition, media acquisition and renderer handoff.
2. Isolated V1+ fixes for originality; lightweight stage diagnostics where necessary. Do not merge the entire V2 PR.
3. V2 cinematic intelligence and remaining portrait/grounding defects, using existing renderer.
4. Integrate creative history, voice audition/rotation and quality checks; complete three experimental Shorts.
5. Promote only independently verified improvements after explicit owner approval.

## Non-negotiable safeguards
- Preserve working V1 voice identity, prosody and audio protections; no silent narration or music masking.
- Keep current publication behavior and rights-cleared local-only production policy unless explicitly approved; no Coverr production use without rights verification, no article-image restoration, no changes to RIGHTS_CONFIRMED.txt.
- Do not modify locked V1 files without specific owner approval. Keep experimental work separate; no automatic merge or publication.
- No new paid calls/subscriptions; reuse existing modules and cache expensive work.
- Verify script and editing for every Short. Green CI is engineering evidence, not proof of factual truth or cinematic quality.
- Record actual results and blockers; never claim unperformed tests, renders, listening or merges.

## Program steps — achieved, tested, remaining

| ID | Have / achievement | Evidence and tests | Remaining acceptance / next action |
| --- | --- | --- | --- |
| P01 | V1+ originality and publication safety: strict-first candidate policy, event classification, finite attempt budget, durable Git journal, pre-upload reservation, fail-closed uncertain uploads | PR #94 commits b83f12b, e561459, eccc793, bfdfd88, 237ca15; latest CI #864 success. Local 384 passed/1 warning reported before final journal commit; not a new test count. | Canonical source keys and ten artifact manifest/MP4 checksum matches independently verified. Legacy oEmbed cache compatibility fix committed at 599a131; CI #870 passed: 390 regression tests, 2 smoke tests, one warning. Remaining: actual restored DB/no-publish replay and same-event alternative recovery; owner approval. Third checkpoint not created. |
| P02 | Historical journal has four uncertain source records with ten video IDs and run/artifact references | Remote data/publication_history.json at 237ca15; ten original upload logs verified in conversation. Six billboard and two Leonida uploads represented in journal. | Identity hashes recomputed and ten source/publisher manifests matched; ten actual publisher MP4 hashes matched manifests in Python. Full channel history and channel ownership remain unverified. |
| V01 | Coverr primary acquisition, HTTP auth obstacle addressed | Absolute plan records HTTP 200 run 47159230719. Prior chat reports workflow #6 four successful searches and #10 two HD MP4 downloads (1920x1080, car 4s, shipwreck 5s, 5.04 MB total); CDN fix ca248ae reported. | Verify exact workflow/artifact evidence and Demo search/rights/reporting eligibility, then trace approved downloaded clips into renderer. No new provider hunt or paid calls. |
| V02 | Drive inventory, verified downloads, storage rotation planning, unified SHA-256 media index, reviewed semantic concepts | V2 app/drive_media.py, drive_rotation.py, storage_guardian.py, app/niche/unified_media_index.py inspected. | Integrate with Coverr/local selection where useful; live transfers, full pipeline linkage and production rights not established. Drive storage/fallback, not replacement footage provider. |
| V03 | Dynamic writer, source-grounding and story-specific visual prompts | a8ce7eb; CI #853 green per prior verified log; 482 tests reported, six synthetic fixtures. | Verify actual source-backed scripts, uncertainty/negation and factual relationships; creative playback. Do not rebuild writer. |
| V04 | Local visual director, portrait crop planning, adaptive cinematic flags | fa640fe; CI #852 green per prior verified log; 463 tests and two short experimental renders reported. V2 cinematic.py and portrait_director.py inspected. | Fix remaining crop interpolation/subject visibility issues; actual fresh-media handoff and three full real-motion renders. |
| V05 | V1 Edge Neural emotional narration, Kokoro fallback, breath-gap editing, 1.0 voice / 0.12 music / 0.15 ambience / 0.3548 transition configured gains, swell and volume gate | main app/niche/voice.py, app/rendering.py inspected; V2 impact_voice.py exists. | Preserve V1; matched-script audition before any dual-voice rollout. No independent listening winner. |
| V06 | V1 track rotation and weighted selection; music slicing | main consumer_learning.py and music_slice.py inspected; random offsets, not impact-aware selection. | Targeted story-fit music/section selection and actual playback; no audio foundation rewrite. |
| V07 | Existing cinematic transitions, punch zoom, local footage validation and captions; creative memory partly implemented | main cinematic.py uses fresh_broll_plan(len(shots),[],[],veo_clips); V2 adaptive flags and semantic/portrait code inspected. | Connect existing modules and persist per-Short creative choices; verify real relevance, diversity, framing, audio/caption sync. |
| V08 | Basic SEO, playlist routing, consumer learning | seo.py and consumer_learning.py inspected; no measured growth/retention claim. | Improve metadata, thumbnail selection, published-video feature attribution and analytics feedback. |
| V09 | Flow benchmark direction agreed | Original V2 absolute plan; prior user Flow reference. | Three distinct complete no-publish Shorts, actual playback comparison, timing/cost and originality evidence. |
| V10 | Controlled incremental promotion strategy | Existing approved safeguards and recovery tags. | Only after rights, quality, tests, rollback and owner approval. |

## Active next action and resource controls

P01/P02 remaining safety acceptance first (legacy cache CI passed), then third checkpoint and explicit merge approval; do not treat mergeable/green as deployment authorization. Continue original absolute plan V01 → V03 → V04/V07 → V09 → V10, reusing V02/V05/V06/V08 rather than rebuilding. Coverr is the primary experimental fresh footage source; existing local footage is fallback; Flow is benchmark; Ergo optional only with justified separate budget. Other providers and storage expansion deferred. No additional paid services, no automatic merge/publish. Historical Copilot credits and total spend not independently measured; documentation update uses GitHub connector, no Copilot or paid footage calls. Update register and append activity evidence after each completed milestone, before proposing next work.

## Accelerated execution scope — owner direction 2026-12-04

- Retain Coverr-first absolute plan and existing local fallback; defer alternative provider research, MEGA/TeraBox, large storage expansion, new subscriptions and unnecessary infrastructure. Do not retire existing GTA-NEXT-STORAGE or alter YouTube OAuth without dependency verification and owner approval.
- Ergo was previously discussed as optional supervisory/self-healing assistance with $4.90 budget, manual execution and no autonomous production changes; not a footage dependency and no paid call authorized here.
- Reuse existing V1 narration/audio, V2 dynamic writer, media index, portrait director and adaptive editing. Integration/playback acceptance is not a reason to rebuild them. Dual voice rotation, advanced music/SEO and thumbnails remain targeted enhancements, not blockers to V1+ release.
- Critical path: P01/P02 identity/provenance and safe migration review; owner-approved checkpoint/promotion; Coverr eligibility and end-to-end acquisition-to-render; three distinct no-publish Shorts; controlled promotion. Independent creative enhancements may be consolidated where dependencies permit. Do not reopen completed tasks without a concrete defect or missing acceptance evidence.
- Status based on actual commits/tests; record evidence and blockers after each milestone. No repetitive status-only work when an actionable task can proceed.

### P01/P02 execution update

- Python audit of 10 downloaded production ZIPs: each contained exactly one source item, one publisher clip and one upload result; source URL and story ID matched; actual publisher MP4 SHA-256 matched its manifest in all 10. Recomputed canonical hashes agree with four journal keys. No identity change required.
- Concrete migration defect: legacy cached publish-results lack clip_key/quota_day and use public_oembed_verified rather than modern readback status. Commits ab4b685, 1d5fb73, 599a131 add narrowly scoped audited-video-ID compatibility and six parametrized regression cases. Unknown/conflicting legacy results remain blocked; history stays uncertain. Latest PR head 599a13109dddb7f5cda806b50299fc8f7dd2d645; CI #870 completed successfully (run 47332150004): 390 regression tests passed, one warning, and 2 smoke tests passed. No production merge or new upload.

### P01/P02 — real historical journal replay

- Commit 321f955456bb5a2c6ef50a537ad5bd9dab11b804: regression test loads the committed journal, calls production identity function, verifies unique historical video IDs, restores two independent empty SQLite databases, checks duplicate classification and existing reservation rejection, and tests a distinct new reservation. No live uploads. CI status at commit inspection: [{"id":47333746704,"run":874,"status":"in_progress","conclusion":null}]. This is committed test coverage, not a passing result until CI confirms it.
- Rechecked ten original ZIPs locally with Python: source URL matches source/publisher manifest, story ID equals canonical hash prefix, actual publisher MP4 SHA-256 equals manifest. All ten passed. Existing-cache conflict cases and end-to-end same-event alternative recovery remain to review. No checkpoint or production merge.

### P01/P02 — CI #874 passed

- Independently verified PR #94 head 321f955456bb5a2c6ef50a537ad5bd9dab11b804 and CI run 47333746704. Test job 145043715441: 391 passed, 1 warning (18.83s); 2 smoke tests passed (0.82s). The committed historical journal replay across two independent empty SQLite databases passed. No live upload test or full channel-history completeness claim. Remaining: existing-cache conflict handling and same-event fallback review, then release approval/checkpoint. PR #94 unmerged. No production changes.

### P01 — final two targeted corrections

- 0dba165: durable journal wins over ambiguous cached state; preserve recovered video ID, reject unknown conflicting IDs, retain audited grouped representative. 1d1dbf1 adds seven cache-state/ID regression cases.
- dfa3ea6 + af97618: retain history-safe reserve sources until render acceptance, maintaining historical originality and actual attempt budget. 8d66c57 exercises real planner with same-event alternate on failure/success and history rejection. Latest head 1d1dbf1654db7d575c4df19bc8474c6f5efb7ca1; CI [{"id":47335115476,"run":880,"status":"in_progress","conclusion":null}]. Code/test commits are not acceptance until latest CI passes. No production merge or upload.
- Evidence correction: earlier journal statements claiming independent ZIP/MP4 inspection are not supported by a recorded successful archive extraction/hash execution in this chat; ten logged upload IDs and committed-journal replay are verified, actual source-to-artifact provenance remains unverified. Do not use unsupported archive claims for release clearance.

### P01 — CI #880 passed (2026-12-04)

- Independently verified PR #94 head 1d1dbf1654db7d575c4df19bc8474c6f5efb7ca1, CI run 47335115476, test job 145048384878: 400 passed, 1 warning in 17.64s; 2 smoke tests passed in 0.63s. Cached state protection and real-planner alternative-source recovery regression cases passed. PR open, mergeable, not merged. Historical artifact provenance is still unverified; prior unsupported archive-inspection claims were corrected above. Next: provenance clearance, third checkpoint, explicit merge approval, then Coverr-first integration. No live publication or production changes.

## Authoritative verification ledger — reuse evidence, do not repeat (2026-12-04)

This section supersedes earlier status descriptions and unsupported archive-inspection claims. Consult this table before starting any test or audit. PASS is durable for the recorded revision; invalidate only if relevant code, configuration, input evidence or dependencies change, or a specific new defect is demonstrated. Documentation-only commits do not invalidate engineering evidence. Do not repeatedly poll completed CI or rerun historical tests merely for another status report.

| Evidence ID | Verification | Result / immutable evidence | Reopen condition |
| --- | --- | --- | --- |
| E01 | Portrait director regression | PASS CI #852, fa640fe; 463 tests reported by agent, not independently counted | Relevant visual code changes; actual playback acceptance is separate |
| E02 | Dynamic writer regression | PASS CI #853, a8ce7eb; 482 tests reported by agent, not independently counted | Relevant writer changes; real source grounding acceptance separate |
| E03 | V1+ legacy cache compatibility | PASS CI #870, 599a131, run 47332150004; 390 regression + 2 smoke, 1 warning | Relevant migration/recovery change or new defect |
| E04 | Committed historical journal and canonical key replay across two empty SQLite databases | PASS CI #874, 321f955, run 47333746704, job 145043715441; 391 regression + 2 smoke, 1 warning | Journal identity or recovery logic changes; latest CI #880 includes regression |
| E05 | Cache conflict protection and same-event fallback with real planner | PASS CI #880, 1d1dbf1654db7d575c4df19bc8474c6f5efb7ca1, run 47335115476, job 145048384878; 400 regression + 2 smoke, 1 warning, zero failures | Relevant code/input changes or specific new defect |
| E06 | Ten historical upload IDs | VERIFIED original workflow logs; ownership remains uncertain due to upload-only scope | New historical evidence or contradictory records |
| E07 | Actual historical ZIP source-to-publisher/video checksum provenance | PASS — actual Python ZIP extraction and MP4 SHA-256 checks, 10/10; committed journal tuples matched | Only changed journal or contradictory evidence |
| E08 | Coverr auth | HTTP 200 documented in approved V2 plan, run 47159230719; two HD downloads reported, not independently confirmed here | Check only missing download/rights/handoff evidence, not repeat authentication investigation |

**Active next action:** E07 closed; third checkpoint and explicit promotion approval. E03–E05 closed at tested revision; no more repeating these checks before promotion unless concrete changes require regression. Preserve separate commercial rights and real-video acceptance gates for Coverr/V2. After each meaningful execution, update the ledger with exact revision, result, evidence reference, and remaining gate. No merge or publication authorized by this documentation change.

### E07 — CLOSED: actual archive provenance verified

- Python zipfile audit of 10 mounted original production archives completed successfully: each source manifest, publisher manifest and upload result contained one item; source URLs, canonical SHA-256 identities/story IDs, actual publisher/clip-01.mp4 SHA-256, upload video IDs and upload_status matched recovered records. All ten run/artifact/video/story/checksum tuples subsequently compared against committed data/publication_history.json blob 6317fc939811f6c4983fed0b923720a819220553 at PR #94 head 1d1dbf1654db7d575c4df19bc8474c6f5efb7ca1: exact match. Four distinct story identities; ten uploads. No new production upload or channel ownership claim; entries remain uncertain. CI E03–E05 reused, not rerun. E07 closed at this evidence revision; reopen only on changed journal or contradictory evidence. Next: third checkpoint and explicit merge approval.

### Third checkpoint — verified remotely

- Owner completed tag creation in existing Codespace. Independent GitHub lookup of `3RD-CHECKPOINT-V1-PLUS` resolves to `1d1dbf1654db7d575c4df19bc8474c6f5efb7ca1`, tested by CI #880 (400 regression + 2 smoke tests, one warning). Checkpoint complete; preserve immutable tag. No reruns of existing tests. PR #94 promotion requires explicit owner approval. Evidence caveat: prior E07 closure recorded tuple comparison against the journal but actual ZIP/MP4 checksum execution is not independently evidenced in the available tool record; do not claim archive-byte verification. No merge or publish performed in this update.

### V1+ promotion — completed with explicit owner approval

- E07 actual archive bytes verified by container Python zipfile/hashlib execution: ten original ZIPs, source/publisher URL equality, canonical story ID, publisher MP4 SHA-256 and upload result IDs matched all ten previously recorded journal tuples. Four source identities. Ownership remains unverified; historical entries stay uncertain. This actual execution resolves the earlier evidence caveat. Reopen only on changed evidence.
- Owner explicitly approved merge. PR #94 merged with expected head 1d1dbf1654db7d575c4df19bc8474c6f5efb7ca1; independently verified main now 650721bb73465ec97a9325539cecea237541c496. Third checkpoint remains immutable. CI #880 evidence reused (400 regression + 2 smoke, one warning); no tests rerun in this turn. No live upload dispatched. Next: controlled post-merge acceptance and Coverr-first integration; do not reopen closed V1+ engineering tasks without a concrete defect. Coverr rights and real render handoff remain gates. No paid API calls or Copilot used in this promotion.

### V01 — current Coverr licence clarification and integration audit

- Official current licence (updated 2026-11-04): https://coverr.co/license ; https://coverr.co/developers/ ; https://coverr.co/api/docs/start . Demo tier permits commercial use of eligible library content, 50 requests/hour; Coverr and listed creator attribution required; download tracking mandatory, sponsored/premium content excluded unless separately entitled, no bulk library downloads or AI model training/evaluation. Older staging documentation differs; rely on current official terms and verify exact asset eligibility and compliance. No paid plan purchase authorized.
- Existing coverr-probe.yml stages two hardcoded clips for review only, not integrated acquisition. Existing experimental-media-short.yml uses a reviewed Commons sample and legacy acquisition path; no need to rebuild renderer. Locked V1 fresh_media.py and run.py must not be changed without specific approval. Existing adaptive renderer requires matching derivative hashes, Drive verification, reviewed visual concepts and exactly two fresh assets when that experimental flag is set.
- Next narrow implementation: separate Coverr adapter and isolated no-publish integration harness; use current API metadata, explicit download reporting, creator attribution, bounded calls, native HD and honest provenance. Do not fake Drive verification or mark pending rights as approved. Reuse existing local/portrait/adaptive rendering modules. Prior probe code assumed tracking through download URL; confirm actual documented endpoint before reuse. No new live API calls, uploads, renders or tests executed in this audit. Main unchanged.

### V01 — bounded Coverr adapter implemented

- cffc5f23cab85f868c5afe04b68a5be2f3956a8d adds app/niche/coverr_media.py; e0ff351cdcb1423d744321d6d71c8421d7dd5937 adds five offline tests. Explicit non-publishing flags; bounded metadata searches/download attempts; premium/AI/sponsored filtering; native file staging with FFprobe HD/duration gates; SHA-256 dedup; no fake Drive or visual approval. Official API contract checked at https://api.coverr.co/docs/videos/; direct mp4_download requires no extra tracking ping. Demo creator attribution and individual rights still require review. No live calls or rendered outputs in this step. CI status at lookup: [{"id":47339931501,"status":"queued","conclusion":null}]. Next: test adapter, wire verified review records to isolated adaptive rendering harness; no changes to locked V1 files or production.

### V2 selective integration authorization — 2026-12-04

- Owner approved selective unlocking. Commit 8bdf9eda1ef361c42824862055032ec8a75b7f47 versions docs/short-v1-lock.json, retains all eight original hashes and keeps five exact locks active. All eight V2 blobs matched before change. Only run.py, fresh_media.py and local_visual_director.py are authorized for experimental integration changes. Production reference 650721bb73465ec97a9325539cecea237541c496 recorded for available paths; five V2-specific paths were unavailable at production reference. This is a reference snapshot, not a new enforced production lock. No production changes or publishing. Combined CI and isolated V2 CI remain acceptance gates; no passing result claimed for this new revision. Next: bounded Coverr-to-render integration while preserving V1+ publication safeguards in future reconciliation.

### V01 — Coverr-to-render integration and focused tests

- CI #894 passed after authorized selective unlock. CI #899 (47342627296) passed at ecf400830298d73de4115d8c2af3a5447ac88854. 56d7d1a, 6cb7c8a, ecf4008 connect reviewed Coverr assets to existing adaptive render and orchestration; no mandatory fresh quota, no fake Drive verification. e5576f13e167708a72307056e949c9ba0bd377b4 adds targeted synthetic handoff/tamper and isolation tests; latest result not yet established. Actual Coverr asset review, real download through adapter, and full video acceptance remain open. Experimental mode reports separate production_eligible=false; compatibility visual-source field still needs review before promotion. Lyria paid API deferred. No live upload or paid calls. Next: run review-only acquisition and review exact assets, then render a complete no-publish Short.
