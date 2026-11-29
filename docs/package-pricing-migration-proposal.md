# Package pricing: minimal migration proposal

Status: awaiting approval to add the model changes and migration file. Do not apply to any shared database in this task.

Dependency: the existing uncommitted course-pricing migration `commerce.0014_course_price_templates` (private prices and currency rounding). No second currency-price table or pricing engine is proposed.

## Proposed schema: commerce.cash_packages only

- `pricing_mode`: varchar(10), choices `fixed` / `percentage`, default `fixed`.
- `discount_bps`: nullable positive small integer. Percentage mode accepts 1-9999 basis points (0.01%-99.99%).
- Make the existing `price_tier` foreign key nullable. Fixed packages require it; percentage packages have no tier.
- Database check: fixed requires a price tier and null discount; percentage requires a null price tier and discount between 1 and 9999.

New fixed packages use a private PriceTier and existing PriceTierAmount overrides, like direct course prices. Existing packages remain fixed and retain their original tier, amounts and course allocation snapshots. Editing a fixed price creates an independent copy; a template edit must preserve package prices as well as course prices.

There is no historical data rewrite or recalculation. Orders, order items, commission snapshots, entitlements, checkout markers and outbox payloads are untouched by the migration. Downgrade is not safe after percentage-mode packages are created without explicitly converting those packages; do not invent fallback tiers during rollback.

## Pricing and reservation contract

Use existing course `pricing.quote` (public unconditional campaigns only) and existing currency conversion/rounding. Comparison uses sale_minor when available, otherwise list_minor, for each course in the same currency and region. Personal coupons, first-purchase offers and subscription ownership do not alter the comparison. Percentage pricing applies its configured percentage exactly once to that comparison; fixed prices receive no extra promotion or coupon stack.

The canonical backend package quote supplies admin previews, public listings/details and checkout. Savings <= 0 produce no savings badge and an admin warning; preserve the existing checkout guard against charging more than the available individual total. A new reservation freezes quoted prices, consideration, FX, country and per-course allocation in the existing order/snapshot/outbox infrastructure. Replays return the original reservation before repricing. Historical allocation snapshots are not rewritten. K02, F02 and P06 remain unchanged.

## Approval requested

Approve adding this migration/model change to the branch, without executing migrations or making shared-database writes. Percentage-mode persistence remains blocked until that approval; it will not be encoded in names, descriptions, tiers or unrelated JSON fields.
