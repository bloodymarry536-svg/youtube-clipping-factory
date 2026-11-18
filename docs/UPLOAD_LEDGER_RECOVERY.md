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

Every live publisher instance must use exactly one central transactional ledger. The current implementation selects Cloudflare D1 and fails closed if its credentials are absent:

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

## Cloudflare D1 adapter prototype (not connected)

An opt-in adapter now exists at `app/d1_upload_ledger.py`, with schema in `migrations/d1_upload_ledger.sql`. It uses Python's standard library only and calls the documented D1 REST query endpoint. Reservation is one parameterized `INSERT .. SELECT .. RETURNING` statement, so duplicate-key and daily-limit checks happen inside one database statement rather than separate read/write calls. The channel ID is part of the unique key. The publisher now requires this adapter for every live upload and deliberately has no SQLite fallback; missing D1 credentials block before OAuth/network activity. Dry-run validation remains available without D1. The adapter does not create or configure Cloudflare resources.

The adapter requires a narrowly scoped Cloudflare API token with D1 Read and D1 Write permissions, plus account and database IDs. It does not print credentials; API failures are redacted. Store the token only in the eventual worker's secret manager (for example Kaggle Secrets), never in Git, notebook output, or logs.

### Verified current Cloudflare Free-plan constraints

Cloudflare's official D1 documentation currently lists, for Workers Free:

- 10 D1 databases per account.
- 500 MB maximum per database and 5 GB maximum storage per account.
- 5 million rows read per day and 100,000 rows written per day.
- Free-plan daily row limits are enforced: when exceeded, D1 queries fail until midnight UTC; stored data is not affected.

Sources: [D1 limits](https://developers.cloudflare.com/d1/platform/limits/), [D1 pricing](https://developers.cloudflare.com/d1/platform/pricing/), [D1 REST query API](https://developers.cloudflare.com/api/resources/d1/subresources/database/methods/query/), [D1 transaction/batch behavior](https://developers.cloudflare.com/d1/worker-api/d1-database/).

This is a plausible ₹0 ledger for five daily uploads if the account is confirmed on Workers Free and usage stays within the limits. It is **not** a guarantee about the user's account or billing settings. Do not create the database/token or connect the adapter until the account plan and billing state are checked and the user explicitly approves provisioning. Do not upgrade; if limits are reached, stop safely and wait for reset rather than invoking any paid fallback.
