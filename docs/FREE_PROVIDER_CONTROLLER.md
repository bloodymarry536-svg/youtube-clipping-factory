# Free-provider controller: policy and current integration status

## Non-negotiable rules

- Never dispatch work based only on the presence of an API token.
- A provider is eligible only when an adapter reports a fresh, explicit free-capacity signal for that task.
- Unknown, stale, exhausted, disabled, or paid capacity means `waiting_for_capacity`.
- Fail over only after a persisted safe checkpoint. Never pretend an interrupted render completed.
- No automatic upgrade, billing enablement, paid fallback, or card-backed overflow.
- A provider's free quota is not a service-level guarantee; availability can change without notice.

## Provider roles

| Provider | Intended role | Video rendering? | Automation status |
|---|---|---:|---|
| Kaggle Notebooks | Primary batch GPU/CPU worker candidate | Potentially | Kaggle CLI can push and run notebook versions, but this project does not yet have a tested end-to-end dispatch, input staging, output retrieval, or trustworthy quota probe. |
| Google Colab Free | Manual emergency/interactive worker | Potentially | Not treated as an unattended automatic worker. User launch may be required. |
| Cloudflare Workers AI | Small metadata/text inference | No | API credentials are configured, but no adapter is implemented. Free daily allowance is limited and requests fail when limits are exceeded. |
| Hugging Face ZeroGPU | Small specialist inference experiments | No general video render | Not treated as a video-render fallback. No adapter is implemented. |
| GitHub Actions | CI and short orchestration checks | No | Keep workflows short. Never use as a persistent video worker or assume private-repository compute is unlimited. |

## Why the controller is conservative

Kaggle documents free GPU quota and notebook sessions, and its CLI can submit notebook runs. That does not provide this application with a reliable, universal real-time quota/capacity API. Until an adapter can prove capacity and retrieve outputs safely, the controller must not dispatch automatically.

Cloudflare Workers AI is an inference API with a daily free Neuron allocation, not a general-purpose FFmpeg worker. It must never be selected for video rendering. Hugging Face ZeroGPU is also not a general-purpose video-rendering machine. Colab Free is not promised as an unattended background service.

## Checkpoint contract

A worker must persist outputs and a manifest before advancing a checkpoint. Checkpoints currently allow:
- source validated
- media staged
- transcription saved
- clip plan saved
- render segment saved
- render complete
- metadata saved
- private upload complete

An in-progress stage is not a safe checkpoint. A restarted job resumes from the last completed checkpoint, not from an assumed point.

## Current implementation boundary

`app/provider_controller.py` contains a deterministic provider-selection policy and safe-checkpoint allowlist. It is deliberately not presented as a live provider integration. The dashboard queue and worker still need persistent provider state, lease/heartbeat handling, storage transfer, real Kaggle dispatch/result collection, Cloudflare metadata calls, and review-gated YouTube Private upload.

## Required secrets already configured

- `KAGGLE_API_TOKEN`
- `CLOUDFLARE_API_TOKEN`
- `CLOUDFLARE_ACCOUNT_ID`

The code does not yet read these values. Do not add them to source files, logs, notebook outputs, or commits. No additional repository or account is required for this controller stage.
