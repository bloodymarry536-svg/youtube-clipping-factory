# Free 1080p60 Shorts Studio — integration notes

## What is integrated

- `app/niche/provider_router.py`: attached Free-LLM Router → direct Gemini → Groq → OpenRouter free-model routing, per-provider call counters, persistent SQLite quota state, and 402/429 circuit breakers. The only final fallback is the existing RSS card/source record; it never invents a script or calls a paid model.
- `app/niche/voice.py`: Edge Neural Andrew/Christopher first, with local Kokoro `am_fenrir` fallback.
- `app/niche/captions.py` and `app/rendering.py`: individually timed word events with a pop-scale animation, optional local Whisper word timestamps, and an explicit narration cutoff before the green-screen CTA.
- `app/niche/video_backend.py`: optional 1.8–2.2 second cuts from generated Wan clips and B-roll only when `assets/broll/RIGHTS_CONFIRMED.txt` is present. If no optional motion sources are available, the existing procedural cinematic render is retained.
- `kaggle/wan21_t2v_worker.py`: manually started Kaggle CUDA worker for `Wan-AI/Wan2.1-T2V-1.3B-Diffusers`; outputs a 1080x1920 60fps scene. It is not invoked by GitHub Actions and does not download weights unless `WAN21_ENABLE=1` is explicitly set in a Kaggle GPU session.
- `.github/workflows/niche-daily.yml`: free-tier credentials and scheduled execution are opt-in; publishing is disabled and outputs are review-only. A routing/quota/cost scorecard is written to the Actions summary.

## Free-tier circuit breaker

Provider call caps default to 20 attempts per UTC day and can be lowered with
`FREE_GEMINI_DAILY_CAP`, `FREE_GROQ_DAILY_CAP`, and
`FREE_OPENROUTER_DAILY_CAP`. HTTP 402 and 429 immediately exhaust the affected
provider until the next 00:00 UTC reset. Other providers are attempted in order.
The Python ledger is `data/provider_quota.sqlite3`; the GitHub Actions workflow caches it
between runs. The attached Free-LLM Router's health, daily provider counters and
cooldowns are persisted separately in `data/free-llm-home/state.json`. Only that
state file is cached: the router's encrypted key config and master key are not
cached. Do not delete these caches if you need the circuit-breaker history.

Kaggle usage is reserved in 90-minute blocks against a 1,500-minute weekly budget.
For the cap to survive Kaggle session restarts, mount the same persistent dataset
or storage path and set `PROVIDER_QUOTA_LEDGER` to that path. A fresh ephemeral
Kaggle working directory is not a persistent ledger. The Kaggle worker must be
started manually, and only on a Kaggle GPU runtime.

## Cost and execution guarantees

- No paid LLM model, paid image-generation endpoint, automatic provider upgrade,
  or paid fallback is configured by this Studio path.
- API credentials are only passed to the router when the repository variable
  `FREE_TIER_APIS_ENABLED=true`; scheduled runs require
  `FREE_AUTORUN_ENABLED=true`. Manual dispatch remains available.
- Provider free tiers and billing configuration are controlled by the providers,
  not this repository. A key on an account with billing enabled may still incur
  charges if the provider's free-tier rules change. To maintain a hard $0 ceiling,
  leave provider billing disabled and keep the opt-in repository variable off.
- GitHub Actions minutes and Kaggle availability are also subject to their account
  quotas and terms. This repository cannot guarantee unlimited 1080p60 generation
  or zero charges outside its own code paths.
- YouTube publishing is disabled in this workflow. Review and approve outputs
  separately; this change does not upload anything.

## Upstream source identification

The Free-LLM Router is attached as the pinned MIT submodule
`vendor/free-llm` at upstream commit
`f2d6ffc4c0cc60cab91ef1c3831845ba9abd137f`. When free-tier API use is enabled,
the niche-daily workflow builds and starts that local router; the Python SQLite
circuit-breaker remains the outer quota guard and direct Gemini/Groq/OpenRouter
routes remain the fallback. The Wan worker uses the public Diffusers model
identifier `Wan-AI/Wan2.1-T2V-1.3B-Diffusers`. Other repository links in the
request arrived as generic `https://github.com` placeholders, without
owner/repository names, so those captioning, voice/pipeline and stream-clipping
projects were not guessed or vendored. Supply their exact URLs for license and
maintenance review before adding further submodules.

## Rights and preserved pipeline behavior

- `OFFICIAL_NEWS` and `CREATOR_STORY` source lanes and the source-grounded script
  validation remain in place.
- Existing GTA 6 pronunciation normalization and canonical-URL/topic deduplication
  remain in the original code path.
- B-roll is ignored unless the explicit rights marker exists. A public stream URL,
  AI narration, captions, or attribution does not itself grant clipping/reupload
  rights. The streamer clipper remains a standby module and does not download,
  clip, or publish third-party streams.
- `assets/cta_greenscreen.mp4` remains an optional final outro; caption events are
  clipped to narration end before the CTA begins.
