# Development log — Cloudflare Free control plane

## 2026-11-17 — First implementation draft

Branch: `docs/cloudflare-zero-cost-control-plane`

Files added:
- `cloudflare/wrangler.toml` — Worker/D1 binding template with an intentionally unresolved database ID placeholder.
- `cloudflare/schema.sql` — metadata-only D1 jobs table and indexes.
- `cloudflare/src/index.ts` — dependency-free Worker API draft.
- `cloudflare/README.md` — routes, secrets, safe validation, deployment gates and limitations.
- `docs/CLOUDFLARE_FREE_CONTROL_PLANE.md` — overall zero-cost architecture proposal.

API draft:
- Public `GET /health`.
- Bearer-token authenticated `GET /api/jobs`, `POST /api/jobs`, and `GET /api/jobs/:uuid`.
- Job creation requires HTTPS URL, creator/evidence fields, and explicit download/edit/re-upload/monetization attestations.
- Request bodies capped at 8 KiB; credential-bearing URLs rejected.
- No media bytes are fetched or stored. No status mutation, browser UI, local-worker bridge, or public upload is implemented.

Validation status:
- Source has been reviewed structurally, but TypeScript compilation, Workers runtime tests, and local D1 tests have NOT been run.
- No GitHub Actions workflow was triggered from this branch, to avoid unverified private-repository compute usage.
- No D1 database, Worker, Pages project, domain, route, or remote resource was created.
- No TinyFish credits were used.
- No money spent.

Next:
1. Add local unit tests and validate TypeScript/Workers types on a supported development environment without cloud deployment.
2. Add a browser dashboard only after secure session/authentication design.
3. Design a secure local worker handoff; do not expose a local machine to the public internet.
4. Revisit the legacy Windows 7 32-bit compatibility constraint.
5. Open a draft PR only after local validation and checking CI billing allowance.
6. Ask for explicit approval before any remote Cloudflare resource creation or deployment.

## 2026-11-17 — Dashboard prototype

Added a same-origin static control desk at `GET /` in the Worker:
- Admin token is entered manually and kept in JavaScript memory only; logout clears it.
- Authenticated job list and metadata registration form.
- Four explicit rights attestations required before registering a source.
- No browser storage, external scripts, video upload, or public publishing.
- UI escapes server-provided text before inserting it into the page.

Additional hardening:
- Enforces an 8 KiB request-body cap even when Content-Length is absent.
- Rejects non-HTTPS and credential-bearing source URLs.
- Clamps invalid/non-finite list limits safely.

Current commit: `4c68442466d6b0435ce73fc231a6b64717643957`.

Still unverified:
- TypeScript compilation and Cloudflare Workers type-check.
- Local D1 migration and API tests.
- Browser security review and session hardening.
- Full deployment and integration with the local renderer.

Do not deploy or create remote resources yet. No GitHub Actions run was triggered.


## 2026-11-17 — Security correction before continuing

A code review found that the prototype dashboard accepted an admin bearer token in a browser input and used it from browser-side JavaScript. Although it was held only in memory and not persisted, this did not meet the intended production security standard and contradicted the rule against exposing the admin token to browser JavaScript.

Corrective action:
- Removed the dashboard HTML and the unauthenticated `GET /` route.
- Retained only the public liveness endpoint and bearer-authenticated metadata API.
- Dashboard work is paused until a safer session/authentication design is implemented and reviewed.
- This is a source-code change only; no deployment, Cloudflare resource, or paid service was used.

Current validation remains incomplete: no TypeScript compile, Workers runtime test, local D1 test, or security penetration test has been run.


## 2026-11-17 — Local test suite authored

Added:
- `cloudflare/package.json` with local-only Vitest scripts and the official Cloudflare Workers Vitest plugin.
- `cloudflare/vitest.config.ts` using a simulated local D1 binding and test-only admin token.
- `cloudflare/test/worker.test.ts` covering health, authentication, malformed/oversized payloads, URL validation, rights checks, metadata creation/lookup, duplicate sources, bounded list results, 404 handling, and exact-origin CORS.

Test suite is **authored but not executed**. No npm install, package download, GitHub Actions run, Cloudflare resource creation, deployment, or paid service was used. Run `npm install` and `npm test` only on a supported development machine with current Node.js/npm. The user's legacy Windows 7 32-bit machine is not the target test environment.


## 2026-11-17 — Type checking and CORS coverage expanded

- Added a strict TypeScript configuration and a `typecheck` npm script.
- Added the Cloudflare Workers runtime type package and corrected it to the currently published v5 version.
- Expanded tests for CORS preflight allow/deny behavior, malformed source URLs, and unsupported methods.
- Updated local instructions to run `npm run typecheck` before `npm test`.

Still not executed: package installation, TypeScript check, Vitest suite, or Workers runtime. Current Cloudflare guidance recommends the Workers Vitest plugin, which runs tests locally in the Workers runtime using Miniflare; see https://developers.cloudflare.com/workers/testing/vitest-integration/ and https://developers.cloudflare.com/workers/testing/vitest-integration/write-your-first-test/.


## 2026-11-18 — Local validation and API error handling

- Fixed the test environment typing to use the Worker binding type instead of `never`, and changed test D1 setup to execute one prepared statement at a time.
- Tightened JSON payload handling to use `unknown` with a record guard.
- Made duplicate detection specific to the unique source URL so unrelated database failures remain server errors instead of being mislabeled as duplicates.
- Local `npm run typecheck` passed; `npm test` passed all 19 tests, including malformed JSON values, database failures, and duplicate-source handling.
- `npm audit` reported six high-severity issues through transitive test-only dependencies (the `picomatch` ReDoS finding); the plugin requires Vitest 4+, and the current registry exposes no compatible patched `picomatch` release. Treat this as a deployment blocker and recheck when upstream packages update.
- No Cloudflare resources, deployment, GitHub Actions run, media transfer, billing, or paid service was used.
- This remains metadata-only: no scheduler, durable media storage, or worker bridge exists yet. The control-plane priority is not complete.
