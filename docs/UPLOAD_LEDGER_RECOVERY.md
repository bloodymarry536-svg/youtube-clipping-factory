# YouTube upload ledger: persistence and recovery

## Current implementation

The publisher reserves a row in the existing SQLite `youtube_uploads` table before calling YouTube. The row is keyed by the source and rendered-clip SHA-256 pair. SQLite's `BEGIN IMMEDIATE` reservation transaction prevents two workers sharing the same database file from reserving the same clip or exceeding the configured daily limit.

A reservation stays `pending` until YouTube returns a video ID and the publisher successfully reads back the uploaded video's channel, visibility and processing state. This is deliberately conservative: a worker crash after YouTube accepted the bytes but before the response was saved is ambiguous, so the clip must not be automatically uploaded again.

New read-only/reconciliation helpers:

- `get_youtube_upload(clip_key)` inspects one row.
- `list_pending_youtube_uploads(limit=100)` lists ambiguous reservations without exposing secrets.
- `reconcile_youtube_upload(clip_key, verified_video_id)` marks a pending row successful only after an operator has independently verified that video ID and its channel/visibility in YouTube Studio or API read-back.

## Critical persistence boundary

**SQLite is durable only when its database file is on storage that survives worker restarts and is shared by every publisher instance.** A local `data/factory.sqlite3` inside an ephemeral Kaggle or GitHub Actions runtime is not a cross-run ledger. Copying a SQLite file into separate worker images or restoring stale copies can reintroduce duplicate reservations. SQLite WAL mode is intended for a local filesystem, not a network filesystem or multi-host shared mount.

Therefore this change improves the existing ledger's inspection and safe recovery; it does **not** claim that the current Kaggle worker has durable shared storage or that cross-run idempotency is production-ready.

## Required production architecture

Before unattended publishing, choose exactly one central transactional ledger and make every worker use it:

1. Stable unique key: `channel_id + source_sha256 + clip_sha256`.
2. Atomic reservation: insert only if the unique key is absent and the daily quota count is below the configured limit, in one transaction/atomic operation.
3. States: `pending` and `succeeded`; never automatically expire/release an ambiguous pending upload.
4. Persist `attempted_at`, quota-day timezone, video ID, verified channel ID, visibility, processing status and reconciliation timestamp.
5. On timeout/crash, query YouTube and reconcile before any retry. Never assume a missing HTTP response means the upload failed.
6. All worker instances must use the same central store; no per-run SQLite copies.

Cloudflare D1 is a candidate to investigate because the project already has a Cloudflare connection and it offers transactional SQLite-compatible storage. It has **not** been selected or provisioned here. Before using it, verify the current free-plan limits and account settings, design a single atomic reservation statement/transaction, test concurrent reservations, and confirm no billing can be triggered. Do not create a database, token, Worker, binding or deployment without explicit approval.

## Kaggle worker boundary

Kaggle is currently proven only for notebook dispatch and artifact collection. Its smoke notebook writes a result JSON; it does not render or publish media. A notebook's local SQLite file must be treated as session-local unless a persistent, single-writer storage path is independently proven. Kaggle output artifacts are useful for immutable job results and audit manifests, not as an assumed multi-worker transactional lock.

The future worker should receive a job ID and central-ledger reference, render into a per-job temporary directory, validate the output and rights manifest, then ask the central ledger to reserve the upload key. It may upload only after all existing publisher gates pass. It must save the returned video ID and verified read-back before marking success. This document does not enable OAuth, scheduling, public uploads or remote execution.
