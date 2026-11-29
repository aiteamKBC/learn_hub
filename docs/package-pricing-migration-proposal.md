# Package pricing: minimal migration proposal

Status: approved for model changes and migration file only. Implemented in `commerce.0015_cash_package_pricing_modes`; NOT executed. Shared database writes remain prohibited for this task.

Dependency: the committed course-pricing migration `commerce.0014_course_price_templates` (private prices and currency rounding). No second currency-price table or pricing engine is proposed.

## Approved schema: commerce.cash_packages only

- `pricing_mode`: varchar(10), choices `fixed` / `percentage`, default `fixed`.
- `discount_bps`: nullable positive small integer. Percentage mode accepts 1-9999 basis points (0.01%-99.99%).
- Make the existing `price_tier` foreign key nullable. Fixed packages require it; percentage packages have no tier.
- Database check: fixed requires a price tier and null discount; percentage requires a null price tier, an explicit non-null discount, and a discount between 1 and 9999. The explicit non-null predicate prevents SQL CHECK unknown/null semantics from accepting an incomplete percentage configuration.

New fixed packages use a private PriceTier and existing PriceTierAmount overrides, like direct course prices. Existing packages remain fixed and retain their original tier, amounts and course allocation snapshots. Editing a fixed price creates an independent copy; a template edit must preserve package prices as well as course prices.

There is no historical data rewrite or recalculation. Orders, order items, commission snapshots, entitlements, checkout markers and outbox payloads are untouched by the migration. Downgrade is not safe after percentage-mode packages are created without explicitly converting those packages; do not invent fallback tiers during rollback.

## Pricing and reservation contract

Use existing course `pricing.quote` (public unconditional campaigns only) and existing currency conversion/rounding. Comparison uses sale_minor when available, otherwise list_minor, for each course in the same currency and region. Personal coupons, first-purchase offers and subscription ownership do not alter the comparison. Percentage pricing applies its configured percentage exactly once to that comparison; fixed prices receive no extra promotion or coupon stack.

The canonical backend package quote supplies admin previews, public listings/details and checkout. Savings <= 0 produce no savings badge and an admin warning; preserve the existing checkout guard against charging more than the available individual total. A new reservation freezes quoted prices, consideration, FX, country and per-course allocation in the existing order/snapshot/outbox infrastructure. Replays return the original reservation before repricing. Historical allocation snapshots are not rewritten. K02, F02 and P06 remain unchanged.

## Deployment and locking

Migration 0015 depends directly on 0014. It adds only the two configuration columns, makes the existing price reference nullable, and adds the mutually exclusive mode constraint. Existing packages default to fixed with null discount; their tier references and amounts stay unchanged. No data migration or financial snapshot rewrite is included.

Apply the approved migration separately before deploying code that queries these fields; applying it was not authorized in this task. Do not reverse it while percentage packages exist: explicitly convert those packages under a separately approved plan first.

Admin updates and checkout use `select_for_update(of=("self",))` with the price-tier join. This locks the package row while avoiding PostgreSQL's prohibition on locking the nullable side of an outer join. Both mode changes and new reservations serialize on that row. Existing reservation lookup still occurs before current package repricing.

The mode schema and PostgreSQL SQL were checked offline, without migration execution or database connections. Live PostgreSQL migration and concurrency acceptance remain deployment checks.
