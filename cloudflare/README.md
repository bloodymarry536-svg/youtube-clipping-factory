# Cloudflare Worker API (metadata-only prototype)

This is an API-only implementation draft, not a deployed service. It does not include a browser dashboard and does not download, store, transcribe, edit, render, or publish media. It also has no scheduler, durable media storage, or bridge to a Kaggle/local worker, so it is not yet a complete persistent orchestration layer.

## Files

- `wrangler.toml`: Worker and D1 binding template. The database ID is deliberately a placeholder.
- `schema.sql`: metadata-only job table.
- `src/index.ts`: dependency-free Worker API.

## Routes

- `GET /health`: public liveness response; reveals no account data.
- `GET /api/jobs`: authenticated list, default 25 and maximum 100.
- `POST /api/jobs`: authenticated metadata-only job creation. Requires HTTPS source URL, creator name, evidence reference, and all four explicit rights flags.
- `GET /api/jobs/:uuid`: authenticated job lookup.

All API routes except health require `Authorization: Bearer <ADMIN_TOKEN>`.

## Required environment configuration

- D1 binding named `DB`.
- Worker secret `ADMIN_TOKEN`: long random secret, set with Wrangler secret management only after deployment is approved.
- Optional `ALLOWED_ORIGIN`: exact HTTPS dashboard origin. Do not use wildcard CORS.

Never put the admin token in browser JavaScript, HTML, a URL, Git, a screenshot, or a chat message. The earlier token-entry dashboard was removed because it handled a bearer token in browser-side JavaScript. A dashboard is deferred until a safer session design is implemented and reviewed. For local API tests, use a private terminal environment and never paste the secret into chat or commit it.

## Local test suite

A local Workers-runtime test suite is provided under `test/`, using the official `@cloudflare/vitest-plugin` and a simulated D1 database. It does not need a Cloudflare account, remote database, deployment, GitHub Actions, or paid service.

On a supported development machine with a current Node.js LTS and npm:

```sh
cd cloudflare
npm install
npm run typecheck
npm test
```

The tests cover public health, missing/incorrect authentication, malformed and oversized bodies, HTTPS/URL credential validation, all four rights attestations, required evidence, metadata-only job creation and lookup, duplicate source URLs, database failures, bounded list limits, unknown routes, and exact-origin CORS behavior.

Local validation on 2026-11-18 passed: `npm run typecheck` and `npm test` (19 tests). No Cloudflare account, remote database, deployment, GitHub Actions, or paid service was used. `npm audit` reported six high-severity findings in transitive development/test dependencies; the required Vitest 4+ peer range currently has no compatible npm audit fix. Resolve these upstream before deployment.

## Safe local validation before any Cloudflare resource exists

1. Install a current Node.js LTS and Wrangler on a supported development machine (not the user's legacy Windows 7 32-bit laptop).
2. Run static type checking and unit tests locally using the Cloudflare Workers types/runtime.
3. Run Wrangler local mode against a disposable local D1 database.
4. Test missing auth, invalid JSON, oversized body, non-HTTPS URL, URL credentials, missing rights flags, duplicate source URL, list limit clamping, unknown route, and health endpoint.
5. Confirm no media bytes are accepted or written to D1.

Do not run remote D1 migrations, create a D1 database, deploy a Worker, create a Pages project, configure a route/domain, or set any paid product until the user approves that exact step after seeing the account/billing implications.

## Known prototype limitations

- Job status is initialized as `awaiting_source`; this API intentionally does not let clients change status yet.
- There is currently no dashboard or browser login. Rate limiting, audit logging, account recovery, scheduling, durable media storage, and a secure worker bridge are not implemented.
- Rights flags are operator attestations, not proof that copyright or game-publisher rights have been cleared.
- This prototype must not be made public until security review and authentication hardening are complete.
- The API stores source URLs as metadata only. It never fetches them.
- Public publishing is the owner's latest preference, but this API has no publisher and must not enable autopublishing before rights, OAuth, quality, duplicate, quota, and recovery safeguards pass.
