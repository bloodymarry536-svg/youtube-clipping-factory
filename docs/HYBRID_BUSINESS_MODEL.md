# Hybrid business model and resource accounting

## Chosen model

The platform uses a **hybrid** offer:

- Packages bundle a defined set of services and customer-facing value.
- Resource credits meter additional or resource-heavy work.
- Package value and resource credits are separate concepts. Credits are internal usage units, not rupees and not provider tokens.
- Actual provider capacity and cost are tracked separately from the customer-facing package description.

## Non-negotiable cost controls

1. No paid API, paid compute, paid storage, card billing, auto top-up, or paid fallback is enabled by this foundation.
2. A provider may be used only when its terms permit the intended use and its capacity is explicitly available.
3. If approved capacity or a customer's resource-credit balance is insufficient, the job pauses. It must not silently spend money or consume another customer's allocation.
4. A credit grant must be backed by an operator-verified entitlement. This initial implementation does not accept payments or verify payment webhooks.
5. Ledger entries are append-only. Corrections should be represented by a separately authorised compensating entry in a future admin workflow, not by editing history.
6. Every grant/debit has a unique idempotency key so retries cannot double-grant or double-charge.

## Package design (not priced yet)

Package names, rupee prices, included services, included resource credits, limits, expiry and overage rates remain **unpublished and undecided**. They must not be guessed in code. First measure real processing requirements and confirm commercial-use rights for each provider.

## Current implementation boundary

The resource ledger stores integer credits against an internal customer reference and supports balance checks, idempotent grants/debits and customer-isolated history. It is an internal backend foundation only:

- No public signup or customer identity/authentication yet.
- No package checkout or payment gateway.
- No credit purchase UI or self-service top-ups.
- No automatic job charging or provider spending.
- No customer-facing production deployment.

Do not expose ledger functions publicly until proper multi-user authentication, authorization, audit controls and abuse limits are in place.
