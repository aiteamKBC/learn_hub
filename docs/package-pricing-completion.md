# Package Pricing redesign: implementation status

Status: partial, pending explicit approval of the package-mode schema in [package-pricing-migration-proposal.md](package-pricing-migration-proposal.md).

Implemented:
- Course-first package editor with a direct GBP fixed price, automatic existing FX conversion, optional currency-specific fixed prices and live server-calculated comparison.
- One package quote in the existing commerce pricing module for Admin, public cards/details and checkout. Individual comparisons use current same-currency, same-region public purchase offers; personal coupons and subscription access are excluded.
- No-savings warnings and truthful savings badges. Existing allocation limits can also make a package unavailable in a currency; Admin receives a warning rather than silently changing commission allocation policy.
- Existing GBP-weight allocation policy retained. Reservation freezes the quoted comparison, weights, consideration, converted GBP allocation and country using existing orders, snapshots and outbox. Checkout replays resolve existing reservations before repricing. Payment creation, entitlements, K02/F02 and P06 safeguards remain unchanged.
- Price edits copy existing price storage, preserving currency locks. Retained package-course snapshot values are not rewritten. Template edits detach existing package prices as well as course prices.
- Checkout accepts currency but rejects client prices, coupons and discount fields.

Blocked:
- Persisted percentage mode and its Admin selector require the proposed explicit mode/discount columns and nullable price reference. No package-mode migration or model change has been added without approval. The shared calculator has covered percentage arithmetic ready for this integration; it is not exposed as a saved package mode yet.
- Existing course-pricing migration 0014 is a prerequisite. This task did not execute it or any other migration.
- Database integration, browser acceptance and real-provider tests were intentionally excluded by the requested offline-only scope.

Validation: 24 focused database-free tests passed (including existing reservation/idempotency and P06 regressions); TypeScript typecheck, scoped Ruff and scoped Oxlint checks passed. The offline harness replaces database connections with Django's dummy backend and blocks socket connections. No shared database writes or real payments were performed.

The existing uncommitted direct course-pricing implementation is recorded separately as a prerequisite commit. Unrelated report-schema staging, test-runner changes and the earlier course UI smoke harness are left outside these commits.
