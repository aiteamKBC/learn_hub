# Package Pricing redesign: implementation status

Status: implemented and checked offline. Migration source is approved and committed; migration execution is not authorized and has not been performed.

- Admin supports course-first selection, fixed price by default, and percentage discounts from 0.01% to 99.99%. Live summaries use the canonical backend quote. Fixed prices retain automatic currency conversion and optional currency overrides.
- Percentage packages store explicit pricing_mode and discount_bps, with no price tier. Prices recalculate from current individually available purchase prices in each currency/region, including public offers. Calculation rounds up to the currency minor unit; savings percentages are floored to avoid exaggeration. No personal coupons or subscription access enter the comparison.
- Admin rows/previews, public cards/details and checkout use the same package calculator in the existing pricing module. Public UI consumes quoted prices and savings, so no separate frontend percentage engine is introduced.
- Create, preview and sparse PATCH validation reject missing/null percentage discounts, mixed fixed/percentage inputs and out-of-range/non-integer discounts. Database constraint explicitly requires a non-null percentage discount and mutually exclusive price storage.
- Fixed edits retain currency locks through copy-on-edit. Switching a fixed package to percentage detaches its price reference without deleting the previous price rows; percentage mode has no currency overrides. Switching back requires an explicit fixed price.
- Existing GBP-weight commission allocation policy, per-course caps, historical snapshots, paid orders, entitlements and K02/F02/P06 safeguards remain unchanged. New reservations freeze current prices and allocation; retries return the original reservation before repricing.
- Nullable price-tier joins use PostgreSQL FOR UPDATE OF only the package row in Admin updates and checkout. No locking of the nullable joined tier is attempted.

Migration: [0015 proposal and deployment notes](package-pricing-migration-proposal.md), depending on committed commerce.0014_course_price_templates. Existing packages default to fixed; no historical financial data migration is included.

Validation: 33 focused database-free tests passed, covering percentage recalculation, Admin create/preview/mode switches, public card/detail payloads, checkout reservation, fixed-price preservation, strict inputs, migration/model state consistency, PostgreSQL constraint/lock SQL compilation, reservation idempotency and P06. TypeScript typecheck and scoped Ruff/Oxlint passed. The harness disables database connections and socket access.

Remaining deployment work: apply migration 0015 separately with authorization before deploying code that queries its fields. Browser, live PostgreSQL migration/concurrency and payment-provider acceptance were not run under the offline-only scope. No shared database writes or real payments occurred.

Unrelated test-runner changes and the earlier course UI smoke harness remain outside this change.
