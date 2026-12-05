# Tokens-first: phase 1 contract and transition map

Baseline: Learning Hub `1c3e8f7dd0b353a5f88f206bf53fe64f7faf83f3` (origin/main at branch creation). This document records the first phase; it does not implement or activate token-first sales. The owner provisionally accepted the principles below on 5 December 2026. Numerical rates and unresolved commercial terms require separate review before selling.

## Authority and boundaries

| Concept | Owner and current evidence | Phase 1 decision |
| --- | --- | --- |
| Source activity and measurements | `catalog`, Source adapters and `lms_selection` | Preserve stable source identity and reviewed measurements; an estimate is not a billing metric. |
| Token price, quote, wallet and receipts | `commerce`: `conversion.course_token_price`, `wallet`, `unlock` | New token-only prices must come from reviewed activity rules and published price versions, independent of the cash-to-token rate. Preserve the current price path for legacy offers. |
| Rights and learning history | `platform.access`, `ContentEntitlement`, `learning.Enrollment`, `LmsAccess` and `LmsSaleBinding` | Resolve existing rights before any new debit; retain receipt links, access expiry, attempts and progress. |
| Organization seats | `corporate.services.allocate_seat` and `programme.apply_paid_access` | Preserve paid legacy seat rights. A new token-funded seat needs an explicit mode and company-owned allocation; the seat alone must not grant all paid activities. |
| Instructor earnings | `payouts.services_tokens.record_token_spend_earning` | Derive eligible earnings from actual traceable funding and spending; demo funds must not create real payouts. |

Current Source partial sales lock an offer, validate its version and scope, spend and attach rights in a transaction (`learning.lms_token_sales.unlock`). The existing full-course upgrade test purchases a partial offer and then charges the full course price (`test_full_course_token_unlock_pins_source_identity_and_upgrades_the_same_partial_history`). Therefore differential upgrades are future work, not existing behavior. Current manual course pricing also prevents a full-course price below the sum of lecture prices (`commerce.pricing_service.set_course_price`); don't remove that guard globally for legacy offers.

## Provisional rules and examples

- Buying tokens with money and pricing activities in tokens are independent. Existing token quantities and historical cash receipts do not change when a new conversion rate is published.
- A priced activity uses `ceil(quantity / block_size) * tokens_per_block`, with the rounding once per sellable activity. Video/audio use original seconds, PDFs original pages and presentations original slides. A derivative preview is not a second product. Quiz, assignment and reflection start with an activity-level fixed price. Missing measurement is **needs review**, not zero; free is an explicit reviewed choice.
- For a 60-second block at 3 tokens, measured durations 1, 59, 60 and 61 seconds cost 3, 3, 3 and 6 tokens. A zero measurement is not automatically proof of a free activity and must be reviewed.
- A Section costs the sum of its unowned activities. For full course upgrade use `min(unowned_activity_total, max(0, discounted_course_price - eligible_net_spend))`. Eligible spend is for the same course, pricing agreement and permitted funding context, excluding refunded, reversed, Coach and duplicated amounts. An earlier gift contributes its actual eligible paid amount, not its nominal price. If raw activity sum is 100,000 and the course discount is 20%, the course price is 80,000; after eligible spend of 20,000 and with at least 60,000 unowned, the remaining price is 60,000. If unowned activities cost only 50,000, the remaining price is capped at 50,000. If eligible spend is 90,000 the remaining price is zero, without an automatic refund.
- Price and access terms must be fixed and visible at purchase. Access duration is set at purchase; inclusion of later content requires review before sale. An existing unexpired right must not be sold again. Browsing and previews do not debit; a deliberate Start is checked server-side, with atomic debit and entitlement and durable duplicate protection. A failed pre-launch preparation costs zero.
- A token-funded company seat distributes a company budget without an additional seat charge in this proposal. Allocations do not mint tokens or fall back to personal wallets. Existing company-account purchasing restrictions remain until an explicit company-funded flow is implemented. For a treasury of 100,000, allocating 10,000 to each of five seats leaves 50,000 unallocated; after one employee spends 2,000, treasury available is 50,000, allocations remaining 48,000 and consumed 2,000.
- Coach is optional and separate from course access. Session/package scope, cancellation and no-show terms must be reviewed before selling. Never expose a private booking link without the correct entitlement.

## Transition map

| Existing case | Preserve | New system boundary |
| --- | --- | --- |
| Native cash order, item, refund and course right | Receipts, refund associations, access expiry and progress remain authoritative. | No automatic conversion into token debt; resolve the existing right first. |
| Native token lecture, material or course entitlement | `TokenGrant`, `TokenSpend`, ledger and `ContentEntitlement` references and their expiry. | Do not reinterpret a prior receipt using new rates; verify any upgrade credit from actual eligible net spend. |
| Source LMS full or partial cash/token purchase | `LmsSaleBinding`, pinned Source scope, enrollment and progress; existing refund behavior. | Stable source identities and receipt lineage must be reconciled before calculating unowned activity and any upgrade. Do not rewrite the separate Source LMS. |
| Paid or partially paid organization seat | `SeatPurchase`, allocation, enrollment and rights actually granted by `apply_paid_access`. | Keep legacy mode; new budgeted seats are explicit and cannot silently inherit full-course entitlement. |
| Subscription, free preview, staff grant or promotional tokens | Existing source, eligibility, access and grant terms. | Resolve applicable rights without charging again; nominal gifts do not create refundable cash or artificial upgrade credit. |

Migration should be additive and independently reversible: leave historical records intact, enable new offers explicitly only after validation, and disable new sales on rollback while honouring acquired rights. Any backfill or historical interpretation needs a separately reviewed migration and reconciliation plan. This document performs no migration.

## Gates and unresolved decisions

Actual token values, supported currencies, per-type block sizes and tariffs, discount ranges, paid/bonus expiry and refund terms, future curriculum inclusion, Coach service/cancellation terms, and eligibility/allocation of instructor earnings require owner review before the relevant offers go live. The approved principles do not set these numbers or override existing contracts. Define linked refund adjustments before enabling upgrades that consume prior spend.

Each implementation phase must record expected and actual balances, receipts and rights, and pass its applicable arithmetic, authorisation, concurrency, sandbox-payment, integration and responsive UI checks before proceeding. Tests must use an isolated database and simulated external services. Reconcile ledger lots and payouts; verify two users, two companies and personal/company funding boundaries. Never run mutation tests against shared or production data.

The prior release report `COURSE-SETUP-RELEASE-VALIDATION-20261205.json` reports 183 passes and 23 errors in 206 shared checks, including three missing `fakeredis` errors and 20 publication-fixture errors, plus one separate native publication failure. Those are prior baseline observations, not proof of current test results or permission to weaken publication rules. Phase 1 does not claim that the new pricing, purchases, concurrency, UI or payments have been implemented or tested.

## Phase 1 verification (5 December 2026)

- An independent Python arithmetic check passed the four duration boundaries, three upgrade examples and company conservation example above. It checks examples in this contract, not production implementation.
- On a disposable local PostgreSQL 18 container, with synthetic roles, no real payment credentials, console email and Source disabled, the focused command was `python manage.py test apps.commerce.tests.test_wallet apps.commerce.tests.test_token_topups apps.learning.tests.test_lms_token_sales apps.corporate.tests.test_seat_ledger apps.corporate.tests.test_rls_isolation --keepdb --noinput`. The final run passed **55 tests**. The first run had three errors because the synthetic app role lacked the required search path for `django_session`; after correcting the local role, all three affected cases passed and then the complete 55-case set passed.
- These are baseline tests of existing functionality. They do not establish the new token-first rules, concurrency, complete payment journey, responsive interface, live integrations, or all known release-suite failures as passing. Those remain gates for the applicable later phases. No production data was used or changed.
