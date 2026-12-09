# Build status

## Payment-logic audit fixes: subscriber repurchase + refund approval workflow — 7 December 2026

Two B2C/admin fixes from the payment-logic audit, both verified on the e2e Neon branch. No production data or payment was used; Stripe is mocked at the gateway boundary in tests.

**Fix #1 — a subscriber can buy a subscribed course to keep it.** `commerce/services.py::_owns` previously counted a still-ACTIVE subscription enrolment as ownership, so a learner on an unlimited plan (or one whose plan had lapsed) was blocked from purchasing the course outright. `_owns` now excludes `Enrollment.Source.SUBSCRIPTION` entirely (access during the subscription still comes from the live resolver), and `fulfil_order` upgrades an existing subscription enrolment in place to a real purchase (source/status/`access_expires_at` set from the course's access window or LMS binding). A test (`SubscriptionTest.test_subscriber_can_buy_a_subscribed_course_to_keep_it`) confirms the upgrade.

**Fix #4 — learner refunds now need admin approval (was: instant, self-service).** The old `request_refund` moved real Stripe money and revoked access in one learner-triggered call. It is now split:
- `create_refund_request` (learner): opens a `PENDING` `Refund` only — no Stripe call, no access change — and notifies staff. `POST /commerce/orders/items/{item_id}/refund` calls this instead of returning 403.
- `approve_refund` / `reject_refund` (staff): approve settles the money and revokes access; reject declines and tells the learner. A declined request can be re-submitted (the single `OneToOne` row resets to pending). The immediate `request_refund` is retained for the staff console (unchanged).
- `OrderItemOut.refund_status` (none/pending/succeeded/rejected) added; `refundable` now means "the learner may ask now" (in window, not already refunded, no pending/settled request).
- New console endpoints `POST /console/refunds/{refund_id}/approve` and `/reject` (`ConsoleNoteIn`, optional note). Frontend: learner Orders page gets a real request dialog + pending/declined states; console → Sales → Refunds gets Approve/Decline on pending rows. Notices `refund_requested` (staff) and `refund_declined` (learner).

**Migrations the user must run on Neon (dev and e2e), via the owner connection — both additive (only add columns/rows; nothing altered or dropped):**
- `commerce.0021_refund_review_fields` — `refunds.reviewed_by` / `reviewed_at` / `review_note` (nullable/blank) + the new `rejected` status choice (no DB change for the choice).
- `engagement.0012_refund_review_notices` — inserts the two notification templates (insert-only; staff edits preserved).

**Verification (e2e branch).** The full commerce suite passed (132 tests). `core.tests.test_api_contract` and `core.tests.test_rls` passed (5 tests). Ruff clean, `makemigrations --check --dry-run` clean, frontend `tsc -b` clean, `vite build` clean (entry chunk 579.86 kB / 175.85 kB gzip; no new dependency). Types regenerated from Django's OpenAPI. REFUND-1 in `docs/NEEDS-USER.md` is marked DONE. Still pending from the audit: B2B amount/currency verification in corporate fulfilment (B2B-1) and multi-currency for company purchases (B2B-2), then the UI pass.

## Payment is only ever taken in GBP or USD — 8 December 2026

Manager's decision: everywhere on the site (B2C and B2B) we charge the buyer in **GBP or USD only**. GBP is the base price (the company is in the UK). USD is derived from the daily ECB rate and rounded to a natural price — the same conversion the B2C catalogue already uses. Every other currency (AED, EUR, EGP, …) is shown to the buyer as an **indicative estimate** so they know what £50 or $50 is roughly in their own money, but the card is always charged in GBP or USD.

**Backend chokepoints — one source of truth.** `core.money.PAYABLE = ("GBP", "USD")` and `is_payable(code)`. `request_currency` now falls back to GBP when a user's old preference (e.g. EUR) is non-payable. Every payment-acceptance point refuses a non-payable currency up front:
- `/api/v1/commerce/currencies` returns GBP and USD only (used by the frontend currency picker).
- `commerce.services.create_order` (course checkout and the embedded Payment Element path).
- `commerce.services._price_for` (every Stripe `Plan`/`Addon` price lookup — subscriptions and add-ons).
- `commerce.course_coaching.upgrade` (coaching upgrades).
- `commerce.token_api._pay_with_cash` (token top-ups).

**B2B companies now pick GBP or USD at checkout.** New `apps.corporate.charging` module: `require_payable(currency)` and `charge_amount(gbp_minor, currency)` (GBP as-is; USD converts at `pricing.latest_rate("USD")` and rounds with `pricing.natural_minor`). The three direct-payment checkouts thread an optional `currency` through end to end — body-field on the recorded and basket checkouts, query-param on the live full-payment checkout — and store the USD amount on `SeatPurchase.total_minor`/`currency` while keeping `gbp_total_minor` as the canonical GBP value for reporting. The Stripe Checkout Session is created in the chosen currency (`currency.lower()`), and B2B-1's `verify_charge` already checks Stripe's `amount_total`/`currency` against that stored amount — so USD orders are protected by the same mismatch guard.

**B2B-2: live-booking deposit + instalments now take USD (manager's "lock rate at first payment" rule).** `apps.corporate.charging` gained `charge_amount_at_rate(gbp_minor, currency, rate)` and `rate_for(currency)`. `create_live_booking` now accepts `currency: "GBP" | "USD"` (default GBP), calls `rate_for("USD")` once at booking and persists today's rate on `SeatPurchase.fx_rate` + `currency`. The deposit is charged via Stripe in the chosen currency. When the deposit is fulfilled and `schedule_instalments` runs, it reads the deposit's locked `currency` + `fx_rate` and converts every scheduled instalment with `charge_amount_at_rate` — so the admin pays the same per-GBP amount on every part even if ECB drifts in the months between them. `pay_next` now creates the Stripe session in `inst.currency` (was hardcoded GBP), and renewal-due notifications format with the locked currency's symbol. No migration needed: `SeatPurchase.fx_rate`/`currency` and `SeatInstalment.currency` existed already; they stop being hardcoded. Added two tests (`test_booking_in_usd_locks_rate_for_every_instalment`, `test_booking_in_an_unsupported_currency_is_refused`). Stage-instalment agreements (`SeatPurchaseStage`) stay GBP: those are staff-authored invoice-settlement plans with no buyer-chosen currency, so there is no UI entry point for a non-GBP choice today.

**Frontend — not yet touched.** The GBP/USD switch, the country selector (search, flags, "≈ 200 AED" badge) and the public estimate endpoint will land in the next PR.

**Frontend (built in this PR).** New `GET /api/v1/commerce/countries` returns every ISO 3166-1 country with its ISO 4217 currency; new `GET /api/v1/commerce/estimate?amount_minor=&country=&source_currency=` returns the indicative local amount at today's rate (converts from GBP or USD; falls back to showing a USD figure for currencies without an FX rate yet; `source: "unavailable"` when no rate at all). New components: `components/layout/CountryMenu.tsx` (searchable, flag emoji per country, all ~250 countries, light/dark/phone) and `components/LocalEstimate.tsx` ("≈ 200 AED" badge). Wired into the signed-in `AuthenticatedHeaderMenu` as two sub-menus — "Pay in" (GBP/USD only, with a "We take payments in GBP or USD only" footer) and "Country" (search + flags). The country choice persists to `localStorage` and syncs to the user's profile `country` on PATCH `/identity/me`. `CourseCard.tsx`'s `Price` takes an optional `withEstimate`; `CoursePage` opts in, and `CartPage` shows the estimate under the order total.

**Verification.** The ECB feed was live-tested from this machine: HTTP 200, 1,547 bytes, day 2026-12-07, USD per GBP ≈ 1.30. Existing `pricing.fetch_ecb()` + `store_ecb_rates()` already stores rates per currency; no new library needed. Added two commerce tests (`test_only_gbp_and_usd_can_be_charged`) and two corporate tests (`test_checkout_in_usd_converts_from_gbp_and_sends_usd_to_stripe`, `test_checkout_in_an_unsupported_currency_is_refused`). Updated two existing tests that charged in EUR/JPY/KWD to use payable currencies instead (`test_free_course_and_full_coupon_need_no_payment` now uses USD; `test_checkout_converts_currency_minor_units_before_applying_token_rate` now covers only USD since JPY/KWD are no longer payable). Full corporate + commerce + api-contract + RLS suite on e2e: 294 tests, all passing after those two test updates. Frontend: types regenerated, `tsc -b` clean, `vite build` clean (577.76 kB entry chunk / 175.69 kB gzip; no new dependency). Ruff clean, migrations check clean.

## Payment-logic audit: B2B-1 — verify charged amount/currency in corporate fulfilment — 8 December 2026

The audit found that corporate `checkout.session.completed` fulfilment marked purchases paid **without** checking that Stripe's charged amount and currency matched the order (only `stage_instalments` did). A mismatched or tampered payment could fulfil. Added the B2C-style guard (`commerce.services.fulfil_order` is the model) across every corporate checkout-session handler:
- New shared `corporate.fulfillment.verify_charge(session, expected_minor, currency, what)` — raises `ServiceError("amount_mismatch")` when `session.amount_total` or `currency` does not match; the webhook (`commerce.webhooks.handle`) records the error, leaves the event unprocessed/retriable, and the atomic handler rolls back, so nothing is marked paid. Identical behaviour to the B2C order check.
- `fulfil_recorded_purchase` verifies against `SeatPurchase.total_minor` (gained a `verify=` flag). `fulfil_basket` verifies the **group** total once, then fulfils each line with `verify=False` (the session total is the whole basket, not one line). `fulfil_deposit` verifies the deposit `SeatPurchase.total_minor`. `live_renewals.instalment_paid` verifies `SeatInstalment.amount_minor` (which is built as `part × seats`, so the checkout's `amount_minor // qty × qty` loses nothing and matches exactly). `fulfil_live_purchase` is covered because it delegates to `fulfil_recorded_purchase`.
- Scope: the invoice-based `corporate.instalments.instalment_paid(inv)` was left as-is — it uses server-set invoice amounts guarded by `_matches` (org + invoice id), and was not in the audit finding.

No migration: this is a logic-only change. **Verification (e2e):** the full corporate suite passed (154 tests), including a new `test_wrong_amount_is_refused` and six existing fulfilment tests updated to send realistic sessions (`amount_total` + `currency`, sourced from each record). Ruff clean. Still pending from the audit: B2B-2 (multi-currency for company purchases — larger, needs a migration), then the UI pass.

## Tokens-first phase 1 contract — 5 December 2026

Recorded the provisionally agreed business rules, existing-rights transition map, examples and outstanding commercial decisions in `docs/lms-integration/TOKENS-PHASE-1.md`. This is a contract and review baseline; no token-first purchase flow, migration or UI was enabled. Independent example arithmetic passed. A focused isolated-local-PostgreSQL baseline passed 55 existing wallet, top-up, Source token-sale, seat and RLS tests after correcting the synthetic app role's search path; the initial run had three environment errors and the three retries passed. New-flow concurrency, end-to-end payment and UI checks remain future phase gates. No production data or payment was used.

## Tokens-first phase 2 — in progress, 5 December 2026

Token top-up calculations now respect currency minor-unit precision, capture new checkout quotes on paid grants, verify the payment currency and amount, and preserve old grants without inventing their historic quotes. Simultaneous webhook deliveries use the provider session's database uniqueness, while a checkout attempt identifier distinguishes a retry from a new purchase. Wallet balances exclude grants past their existing expiry; mixed paid/free spending no longer attributes a paid token's cost to every free token, and new spends keep their funded GBP total before unit-cost rounding. Learners can see new grant amounts and the LMS course pricing screen links to global token settings in a separate tab. Migrations `commerce.0017_tokengrant_purchase_quote` and `commerce.0018_tokenspend_funded_gbp_minor` are additive; they have only been applied to the isolated test database.

The phase is not complete: real Stripe sandbox journeys, responsive admin-course validation, bonus issuance and the audited funding-to-payout reconciliation still need verification. Automatic activity-based LMS pricing, learner token-first purchases and publication remain later-phase work; the existing manual LMS pricing workflow has not been replaced. Historic non-GBP pack sessions without a frozen GBP conversion do not have a reliable historical unit cost. No production database or payment was used.

Verification so far: 78 focused wallet, top-up, LMS sale, seat, RLS and instructor-earnings tests passed on local PostgreSQL after per-user wallet serialization; a separate API test confirmed a company member cannot initiate a personal top-up. A mocked-provider checkout-to-webhook test passed for failed and successful payments and duplicate delivery, as requested in lieu of a real sandbox for now. Two-thread tests covered duplicate delivery, distinct concurrent top-ups and insufficient balance under concurrent spending. Ruff, formatting, frontend lint, typecheck, build and `makemigrations --check --dry-run` passed. A mocked browser check displayed a synthetic JPY purchase on the learner wallet without horizontal overflow at widths 1440 and 390; this is not an end-to-end Stripe or admin-course test. The previous broad-release failures remain as documented in the handoff.

## Original media and learner-demo repairs verified; paired release pending (2026-12-02)

All28 broken legacy references now have typed grants through Source PR934. Both
truncated PDFs resolve read-only to complete existing originals, all10+26 pages
verified. Distinct demo Start/Submit/result/retake, quiz expiry and activity timers
are implemented; actual audio/Bunny playback starts/pauses time.88 destination
tests,68 hermetic shared Source tests and13+5+2 browser checks pass. Source
curriculum/database/storage and real learner attempts/tokens remain unchanged.
The previous purchase fixture explicitly declares Required activities; production
completion policy is unchanged. Source PR934 and updated LearnHub PR47 require
exact checked-main deployments and live acceptance. Production is stillbf938956;
the Hostinger updater has not run for this repaired release.

## Media audit fixes prepared; release still pending CI (2026-12-02)

Raised the bounded selected Office input to128MiB after13 actual large PPTX files
converted on Hostinger. Real learner Word/PPT now uses the protected same-origin
renderer with current access/asset checks, byte ranges and no progress writes.
53 focused backend tests, actual learner browser previews, generated types/build,
targeted lint, release Ruff and migration drift pass.3125 Source objects passed
bounded read/header checks; this does not prove every original renders.

28 legacy viewer references lack required file identities in the Source export.
22 have existing migrated files; six have none at the inspected exact paths.
Readiness now blocks these known incomplete references and preview explains the
Source repair. They are not repaired or silently hidden. Source remains read-only.
PR47 is not merged/deployed while GitHub Actions has a major outage. Existing
production remains bf938956; the existing updater has not been bypassed. The
distinct learner demo Start/Submit and running timers remain open.
See [audit and limits](lms-integration/BUNNY-ADMIN-MEDIA-AUDIT-20261202.json).

## Bunny admin deployment prepared; external CI pending (2026-12-02)

User requested deployment to the existing Hostinger site. PR47 contains exactly the
validated 33 application/test files and four evidence/scope documents, with the local
branch/index and unrelated WIP untouched. Installed the Ubuntu Office converter,
added only four selected Bunny environment references, and seeded all 24 eligible
courses before changing the filtered application. Unrelated environment values and
protected data were verified unchanged. Linux production checks, lint/build and real
Word/PPT conversion passed. GitHub's confirmed Actions/Webhooks incident currently
prevents PR checks from starting. Main/production remain bf938956; the updater has
not been invoked and no gate has been bypassed. See the
[deployment progress receipt](lms-integration/BUNNY-ADMIN-DEPLOYMENT-20261202.json).

## Bunny-qualified LMS catalogue and incremental review (2026-12-02, local only)

Implemented verified Bunny-only discovery, four teaching categories, metadata/week/
activity/resource loading on selection, local component visibility/removal/quiz/settings
edits and real instructor assignment. LMS and Bunny content remain read-only. Actual
Word/PPT/MP3/PDF, a 20-question quiz and 14 Teams links verified. Fixed Office Online
failure using selected, protected PDF conversion, and hidden/removed readiness checks.
50 focused tests and 13 real-source browser checks pass; media acceptance also passed.
Clean build/types/format/lint and migration drift checks completed. The broader suite
retains its known progress-fixture failure. With specific user approval, added only
LearnHub/local domains to both Bunny libraries; preserved Source domains and token
protection, then verified actual players. This new application work is NOT DEPLOYED.
See [checklist and exact limits](lms-integration/BUNNY-ADMIN-CHECKLIST-20261202.md) and
[local receipt](lms-integration/BUNNY-ADMIN-LOCAL-20261202.json). Isolated preview 5187/8018;
production remains bf938956. No new models, migrations, dependency files or Source changes.
Hostinger has no Office converter: an approved LibreOffice installation is required for
Word/PPT inline preview before deployment. No server installation/change was made here.
The new demo Start/Submit and running learner timers remain the requested next step:
[learner demo follow-up](lms-integration/LEARNER-DEMO-NEXT-20261202.md).

## Admin LMS course review (2026-12-02, local only)

Implemented a readable full-page Source course workspace, hierarchy filters, actual
material/quiz previews, local review drafts, pricing/home placement, local text overrides
and explicit week/component freeze. Native creation retains weekly authoring. See
[LMS admin review](lms-integration/ADMIN-REVIEW-20261202.md) for scope, evidence and limits.

42 distinct isolated destination checks and 21 hermetic Source checks pass, alongside
actual-source browser review, local save/publish/hide, types/build/lint/format and no
migration drift. These are focused results; historic whole-suite failures remain.

NOT DEPLOYED: public and normal local 5173 remain on PR45. New preview runs on 5187
against isolated local Postgres. Aggregate Source learner/date/recording facts and the
cover grant require the prepared read-only Source extension before deployed acceptance.
The learner journey is deliberately deferred until the user reviews the admin.

## Public KBC programmes and information-only modules (2026-12-01)

Added three editable learning areas, seven programmes and 37 real KBC course/module
information entries, with 32 ordered relationships. PCP retains one programme and three
pathways; Marketing Technology Executive shares Marketing Technology, while the two
Social Media entries remain separate as requested. Source URLs/checksums are retained.

Home/category/programme/course pages and filters use the typed API. Console > Programmes
& modules edits titles, captions, descriptions, covers, publication, module relationships
and order; Course management > Categories edits the homepage cards. Uploaded public
covers are size/type bounded, stripped of metadata and served as cached WebP. The ten
approved book-style covers use the exact brand **Evidrise**; individual Bunny/live course
artwork is deferred. Prompt recipes and the reusable template are saved in the repository.

New listings are browse-only drafts with no live version, price, lecturer or enrolment.
Their overview, actual outline and related programmes are public; checkout and learning
remain blocked. The fingerprint/actor-guarded, atomic import skips existing source rows
and every admin edit. KBC catalogue activation does not mutate the old course records.
Migration 0013 is additive; it creates three global catalogue tables and seven columns.

Validation: 39 isolated focused catalogue/archive/console/API/RLS/query-budget tests
passed. Complete local import and public detail/cover checks passed, including admin
edit reflection and unchanged old data. Frontend lint/build, backend lint/format,
generated types, migration drift and all three CI checks passed. PR 27 was merged and
deployed as `5f3b204`; migration 0013 preserved existing row signatures. The live bundle
and nine-role console permissions passed. The exact approved 17 legacy courses and six
categories were archived after readiness checks, with no deletion or video activation.

The 652-test full suite is not green: eight failures, 73 errors and one skip. It includes
publishing-fixture, pricing/payment and account-policy failures outside this feature.
An isolated baseline comparison at `0cd4779` reproduced catalogue query-budget and
company-purchase failures. The catalogue initially added one query; joined metadata now
restores the baseline count of ten (the older test still expects eight). Focused feature
tests and live checks remain the release evidence; do not claim the whole suite passed.
Native-browser visual verification is still pending.

## Workspace recovery, intro stalls and editable category cards (2026-11-30)

The locked workspace page now explains per-browser access and accepts the private
activation link/key directly. Activation reloads the picker with the accepted cookie,
and expired switches return to activation. Account listing/switching still requires
the private grant; role permissions and RLS are unchanged.

Live verification also found missing demo roles and an incompatible existing teacher
blocking transactional preparation. The instructor now uses a dedicated workspace
identity with a unique profile slug. Existing teachers retain their approval state;
an additional isolated regression verifies this and the workspace suite passed again.

The homepage preloads the same local WebM used by the intro, removing the unrelated
external preload. A playback-progress watchdog releases the page after six seconds
without progress, including stalls after playback starts; normal full playback,
Skip/Escape and reduced motion remain supported.

Console > Course management > Categories now edits each card's description alongside
its name/icon, with a shared live preview of the homepage card. Home page layout links
directly to this editor. Editing, visibility and ordering invalidate the public category
cache in both API and browser. Category links retain their slugs when renamed.

Migration `catalog.0011_category_description` adds one nullable column without
rewriting existing copy: NULL retains the existing default tagline until edited, while
an explicitly saved empty description hides it. No existing category is renamed or
reordered by deployment. Focused regressions run only against isolated local Postgres.
An existing console subscription test was aligned with the already implemented personal
unlimited-plan eligibility rule; no subscription or purchase behaviour was changed.

Validation: all 26 isolated category/console/workspace/API-contract tests and six
frontend activation/playback recovery checks passed. Frontend lint and TypeScript/
production build, full backend Ruff lint/format, migration drift and diff checks passed.

## Workspace entry before private activation (2026-11-30)

Workspace preview now shows **Workspace** instead of **Log in** in both shared
headers as soon as the server enables preview. Previously a fresh browser saw the
normal login button until it opened the private activation link. Login/signup routes,
protected visitor routes and the embedded auth card now point to the workspace picker
while preview is enabled, retaining the requested destination where supplied.

The locked entry does not enumerate accounts or grant session access. Switching still
requires the existing private grant and uses the nine allowlisted demo identities,
normal API permissions and RLS. Disabling preview restores the ordinary login UI.
There are no backend, dependency, migration or shared course/enrolment changes.

Validation: frontend lint and TypeScript/production build passed.

## Recorded catalogue source review (2026-11-29)

Prepared the first integration slice on `khaled-ashraf-changes`: read-only LMS/Bunny
inventory imports as hidden drafts, a **Courses → LMS recordings** review tab, and
approved lecturer photos/recording years in the public catalogue and course page.
No lecturer login accounts are fabricated. Publication retains the existing lesson
and pricing checks and additionally requires source review, an overview and recording
lessons. Public images follow publication; source images remain staff-only beforehand.

The isolated local preview imported 38 real draft editions (21 matched lecturer
portraits, eight available source overviews); a repeat import skipped all 38 and
preserved edits. No source system or shared database was written and no real course
was approved, published or deployed. Personal-token unlocks and live/B2B scheduling
are outside this slice. See [scope and import steps](milestones/recorded-catalog-source-review.md).

Validation: 31 focused source/contract/RLS/query-budget tests passed; backend lint
and format, frontend lint/build, and migration consistency passed. Browser verification
covered pagination, search, real images, a pending save, public exclusion, and phone
light/dark layouts. The wider 60-test run had eight failures also reproduced on
unmodified `bc36163`; see the scope note for their existing fixture/access issues.

## B2C token pricing and wallet follow-up (2026-11-28)

Completed the wallet/pricing follow-up on `enhance_diaa`, preserving the existing ledger,
historical grants, inactive bonus campaigns and the secure K02 content-unlock gate.

- The learner Buy Tokens page now accurately says that personal content unlocks are temporarily unavailable. GBP packs show their effective per-token price and a saving only where it is genuinely comparable to the live GBP token value; other currency prices are not given a fabricated saving.
- Console top-up policies now display and accept normal currency amounts using the configured currency exponent. Storage and checkout requests remain in canonical minor units. Where a currency has no policy, the learner sees the existing policy-free behaviour rather than a made-up limit; a product decision is still needed on whether those currencies should be permitted or blocked.
- Console wallet adjustments now require a review confirmation. Each submission carries an idempotency key; the server serialises on the learner row and uses the append-only audit record to make a repeated request with the same key a no-op. Existing FEFO removal, no-overdraft checks, ledger writes and audit trail are unchanged.
- Updated the in-progress Course Packages detail screen's generated-API typing only; no pricing or package data was changed by that repair.

Verification: focused Ruff check passed for the modified wallet service and console endpoint; frontend `npm run typecheck` passed. The focused Django wallet/top-up command was started with `--keepdb --noinput`, but the configured test database did not progress beyond `Using existing test database for alias 'owner'...` within the bounded run window, so it has no pass/fail result. No migration was created or applied, no shared database was written, and no payment provider was enabled. Relevant local routes: `http://localhost:5173/wallet`, `http://localhost:5173/wallet/buy`, `http://localhost:5173/console/token-pricing`, and `http://localhost:5173/console/wallets`.

## Company responsibility roles — first implementation slice (2026-11-22)

Added company responsibility assignments separate from membership access and job
titles: Executive, HR, department head, line manager and academy marketing. Each
person can hold multiple responsibilities; department head and line manager roles
require a unit scope. Owners/admins and assigned HR can manage assignments from a
person's Workforce profile. Platform staff use the existing explicit company
Workforce context. HR responsibility now grants access to the HR directory/profile
surface without changing the member's base login or membership role.

Added the `org.role_assignments` table migration and tenant/same-company database
constraints. Migrations `org.0003` and `org.0004` are applied to the Neon development
database only. HR and Executive access is wired through workforce, framework,
governance and performance endpoints; HoD/Line Manager access is unit-scoped, with
KPI proposal review stages. Platform Admin has direct company shortcuts for People,
Frameworks, Performance, Governance and Courses. Company HR and admins can author
private company courses in Studio; submissions now enter the existing Platform Admin
approval queue before publishing. This is a working first slice, not complete
EvidRise parity. No tests were run in this continuation. Django system checks, Ruff,
frontend TypeScript typecheck and production build are the implementation checks.

## EvidRise parity audit and role roadmap (2026-11-22)

The route/domain audit, production-data reality, persona permission model and phased
delivery plan are documented in `docs/evidrise-parity-roadmap.md`. The audit confirms
that M17–M20 are an implemented first slice, not a complete functional or content
port of the EvidRise prototype.

## M17–M20 UI completion and integration (2026-11-22)

Continued the interrupted Claude frontend work for HCM, Frameworks, PMS and
Governance. The existing 24 screens are integrated and their current API journeys
completed/repaired. Detailed scope, backend repairs, checks and remaining source
parity gaps: `docs/milestones/M17-M20-ui-handoff.md`.

Frontend typecheck/build and lint passed; Python domain lint passed. Focused
backend regressions passed 13/13. Browser UI contract checks passed 96/96 render
cases; a separate real-backend browser journey passed employee profile, wellbeing,
CPD and policy adoption plus all six employee mobile routes. No new
migrations, dependency additions or deployments. Earlier statements below that
M17–M20 completed the whole EvidRise port apply only to the selected backend scope,
not to every feature in the EvidRise source application.

Maintained by Claude Code (`/status`) and read by the planner session. Newest milestone first.

## M20 Governance — backend: Strategy + Policies + Question bank (2026-11-22)

New `governance` schema/app completing the EvidRise feature port. Company strategy
(versioned objectives), policy documents (allocation + per-member adoption tracking)
and a technical question bank — all admin-authored. **Migrations applied to Neon dev**
(`governance/0001`, `governance/0002`). Backend only; frontend next.

### What was built

- **`apps/governance/models.py`** — 8 models: `Strategy`/`StrategyVersion`/`StrategyObjective`,
  `PolicyDoc`/`PolicyVersion`/`PolicyAllocation`/`PolicyRecord`, `TechQuestion`. All
  company_only except `PolicyRecord` (`manager_of_unit` on `member`).
- **Migrations:** `0001_initial` (schema + 8 tables + grants), `0002_security`
  (company_only ×7, manager_of_unit ×1, 8 composite FKs).
- **services / selectors / schemas / permissions:** strategy versioning + approval
  (supersede prior), policy authoring + approval + new-version (carry-forward) +
  allocation rule, member adoption (read/acknowledge/check → stage
  Aware→Understands→Applies→Embedded) + admin observations, question-bank CRUD +
  archive. `require_governance_admin` gates authoring.
- **`api.py`** — 21 endpoints at `/api/v1/governance/`.
- **`tests/test_governance.py`** — 9 tests (strategy approval + no-edit-after-approve,
  policy authoring/approval, full member adoption flow, wrong-answer scores 0, question
  CRUD + archive, non-admin guards, typed-response contract).
- **Registration:** `apps.governance` in `DOMAIN_APPS`; `governance` in
  `test_rls.DOMAIN_SCHEMAS`, `tests/base.TRUNCATE_SCHEMAS`; `/api/v1/governance/` in
  `test_api_contract.TYPED_PREFIXES`.
- **`docs/milestones/M20-governance.md`** — milestone brief.

### Checks passed

- `manage.py check` 0 issues · `makemigrations --check` clean · `ruff` clean.
- `core.tests.test_rls` 3/3 (governance schema structurally validated — 8 tables FORCE RLS).
- `apps.governance` (9) + `test_rls` (3) + `test_api_contract` (2) — **14/14 pass** on Neon dev.

### No migrations left to apply

All applied. The selected M17–M20 backend scope is complete on Neon dev; this does
not mean full EvidRise route, workflow or content parity.

---

## M19 PMS — backend: KPIs + reviews + AI analysis (2026-11-22)

New `pms` Postgres schema and app completing the EvidRise port (Phase 2). KPIs with a
HoD→HR→Exec approval route, quarterly performance reviews with snapshotted scores, and
an AI analysis service. All sample content is generic and name-free. Backend only;
frontend awaits mockups. **Migrations applied to Neon dev** (`pms/0001`, `pms/0002`).

### What was built

- **`apps/pms/models.py`** — 8 models: `Kpi`, `KpiProposal`, `KpiProposalHistory`,
  `KpiMeasurement` (all company_only); `ReviewCycle` (company_only); `PerformanceReview`,
  `ReviewObjective`, `ReviewAnalysis` (`manager_of_unit` RLS on a denormalised `member`).
- **Migrations:** `pms/0001_initial` (CREATE SCHEMA + 8 tables + grants),
  `pms/0002_security` (company_only ×5, manager_of_unit ×3, 12 composite FKs).
- **`schemas.py` / `selectors.py` / `permissions.py`** — typed `Pms*` schemas,
  optimised reads, `require_pms_admin` (admin/owner).
- **`services.py`** — KPI approval state machine
  (`draft → hod_review → hr_alignment → exec_approval → active`, + `changes_requested`
  which bumps the version; reaching `active` creates the live `Kpi`), measurement upsert,
  review-cycle open/close, review create/edit/objective/submit/acknowledge.
- **`scoring.py`** — `kpi_attainment` (baseline→target progress), `member_kpi_score`
  (weighted), `member_competence_score` (reuses Frameworks evidence), `member_wellbeing_score`
  (latest HCM survey), `review_snapshot` (assembles all three at submit time, P4).
- **`analysis.py`** — `generate()` produces a development narrative. Default is a
  deterministic **heuristic** analyser (works with no dependency/key); an optional
  **Claude API** path (`claude-opus-5-5`) activates only when the `anthropic` SDK is
  installed AND `ANTHROPIC_API_KEY` is set. Never raises into the request (P5).
- **`api.py`** — ~26 endpoints at `/api/v1/pms/`: KPIs + measurements, proposal CRUD +
  workflow + history, review cycles + open/close, reviews + objectives + submit +
  acknowledge, analysis generate/read, health.
- **`tests/test_pms.py`** — 9 tests: KPI approval workflow, non-admin guard,
  request-changes version bump, measurement/attainment, review round-trip with snapshot,
  acknowledge-only-own-review guard, heuristic analysis, typed-response contract.
- **Registration:** `apps.pms` in `DOMAIN_APPS`; `pms` in `test_rls.DOMAIN_SCHEMAS`,
  `tests/base.TRUNCATE_SCHEMAS`; `/api/v1/pms/` in `test_api_contract.TYPED_PREFIXES`.
- **`docs/milestones/M19-pms.md`** — milestone brief.

### Checks passed

- `manage.py check` 0 issues · `makemigrations --check` clean · `ruff` clean.
- `core.tests.test_rls` 3/3 (pms schema structurally validated — all 8 tables FORCE RLS).
- `apps.pms` (9) + `core.tests.test_api_contract` (2) — **11/11 pass** on Neon dev.

### Enabling the real Claude API (optional)

The AI analysis runs on the built-in heuristic out of the box. To use the Claude API:
`pip install anthropic` (**needs your approval — adds a dependency**) and set
`ANTHROPIC_API_KEY` in `backend/.env`. No code change; `analysis.py` auto-detects both.

---

## M18 Frameworks — backend Wave 2: services + API + scoring + tests (2026-11-22)

Wave 1 migrations were applied to Neon dev (`frameworks/0001–0003` + `hcm/0004`, all
OK). Wave 2 adds the full backend service layer, real API and tests. Frontend still
awaits mockups (BLOCKED, unchanged).

### What was built

- **`apps/frameworks/schemas.py`** — typed In/Out schemas (prefixed `Fw*` for
  project-unique class names): competencies, content tags, role versions/requirements,
  competence/readiness/recommendations, maturity campaigns/responses/scores.
- **`apps/frameworks/selectors.py`** — optimised reads (competency catalogue relying on
  `scoped_content` for platform+org hybrid visibility, role/version/history, campaigns).
- **`apps/frameworks/permissions.py`** — `require_framework_admin` (role admin/owner, D3).
- **`apps/frameworks/services.py`** — writes: competency create/clone/update, course
  tagging, role framework create, version draft/edit (carries requirements forward from
  the approved version), add requirement, and the **approval state machine**
  (submit → approve [supersedes prior approved atomically] / request-changes), each
  transition logged to `RoleFrameworkHistory`; maturity campaign create/respond/close
  (snapshots scores onto `MaturityVersion.last_scores`, D5).
- **`apps/frameworks/scoring.py`** — pure compute: `evidenced_levels` (max target level
  across the member's completed, competency-tagged courses), `competence_score`
  (weight-weighted attainment 0..100), `readiness` (score + required-qualification match
  + gaps), `recompute_evidenced` (refreshes `MemberProfile.evidenced_cached`), and
  `score_campaign` (criterion→dimension→overall weighted rollup with a flat-mean fallback).
- **`apps/frameworks/recommender.py`** — gap → course (tags meeting the required level,
  excluding already-completed courses).
- **`apps/frameworks/api.py`** — real endpoints at `/api/v1/frameworks/` (~23 routes):
  competencies (CRUD + clone), course tagging, roles + versions + workflow transitions +
  history, `/me/competence`, `/versions/{id}/readiness` + `/recommendations`, maturity
  frameworks/campaigns/responses/close/scores, health. Admin-gated writes; self-service
  reads open to any member.
- **`apps/frameworks/tasks.py`** — Celery `recompute_evidenced_for_member` +
  nightly `recompute_all_evidenced` fan-out.
- **`apps/frameworks/tests/test_frameworks.py`** — 12 tests: competency hybrid + clone +
  platform-readonly + non-admin guard, role approval workflow + no-edit-after-approve,
  evidenced/readiness scoring + gap, maturity campaign round-trip, typed-response contract.
- **`core/tests/test_api_contract.py`** — `/api/v1/frameworks/` added to `TYPED_PREFIXES`.

### Checks passed (Wave 2)

- `python manage.py check` — 0 issues · `makemigrations --check` — no changes.
- `ruff check` / `ruff format --check` — clean.
- `apps.frameworks` (12) + `core.tests.test_rls` (3) + `core.tests.test_api_contract` (2)
  — **17/17 pass** on Neon dev (`--keepdb`).

### Notes / gotchas fixed during Wave 2

- An empty leftover `apps/frameworks/services/` package was shadowing `services.py`
  (`AttributeError: no attribute 'create_competency'`) — removed the stray package dir.
- Tests must **not** seed via the `owner` connection: a stale snapshot on that separate
  psycopg connection caused FK-not-found + leftover-user errors and broke truncation.
  Platform rows (owner_org NULL) are now seeded on the default connection under
  `tenant_context(staff=True)`; enrolments under the member's own context.

### Wave 2 — no migrations to apply

All Wave 2 changes are code + tests only. No new migrations. (Wave 1 migrations were
already applied.)

---

## M18 Frameworks — backend Wave 1: models + migrations (2026-11-21)

New `frameworks` Postgres schema and Django app: competency catalogue (KSB), role
frameworks with HR approval workflow, and department maturity surveys. Models + RLS +
seed only; services, API and tests are Wave 2 (not yet built).

### What was built

- **`backend/apps/frameworks/`** — app skeleton + 13 models across 3 files:
  - `models/competency.py` — `Competency` (hybrid platform/org, kind K/S/B/P),
    `CourseCompetency`, `LectureCompetency`, `QuizQuestionCompetency` (KSB tagging on
    content). All `scoped_content` RLS on `owner_org_id` (same pattern as catalog).
  - `models/role_framework.py` — `RoleFramework`, `RoleFrameworkVersion` (5-state
    approval: draft/submitted/changes_requested/approved/superseded), `RoleRequirement`
    (per-KSB), `RoleFrameworkHistory` (audit). `required/recommended_qualification_ids`
    are `ArrayField(UUID)` → hcm.Qualification (no M2M join table to secure).
  - `models/dept_maturity.py` — `MaturityFramework`/`Version`/`Dimension`/`Criterion`
    (hybrid catalogue), `MaturityCampaign` (company_only survey wave), `MaturityResponse`
    (`manager_of_unit` RLS — member + managers see raw rows, peers don't).
  - `api.py` — empty router placeholder (keeps auto-mount from breaking).
- **Migrations:**
  - `frameworks/0001_initial` — CREATE SCHEMA frameworks + 13 tables + grants.
  - `frameworks/0002_security` — `scoped_content` ×8, `company_only` ×5,
    `manager_of_unit` on maturity_responses, 5 composite FKs.
  - `frameworks/0003_seed` — 8 platform KSBs (C1–C8, generic trade/ops starter set) +
    one starter maturity framework (3 dimensions, 6 criteria). Idempotent, `.using(db)`.
  - `hcm/0004_evidenced_cache` — adds `evidenced_cached` JSON + `evidenced_cached_at`
    to `MemberProfile` (for the M18 recommender; filled nightly in Wave 2).
- **`backend/config/settings/base.py`** — `apps.frameworks` added to `DOMAIN_APPS`.
- **`backend/core/tests/base.py`** — `frameworks` added to `TRUNCATE_SCHEMAS`.
- **`backend/core/tests/test_rls.py`** — `hcm` + `frameworks` added to `DOMAIN_SCHEMAS`
  (they were previously NOT structurally validated — now they are).
- **`docs/milestones/M18-frameworks.md`** — milestone brief.

### Bug fixed during build

- `frameworks/0003_seed` and `hcm/0003_backfill` RunPython seeds queried the new tables
  on the default (`lms_app`) connection, which cannot see tables created in the same
  uncommitted migration → `relation does not exist`. Fixed to use
  `.using(schema_editor.connection.alias)` (the owner connection), per the project's
  existing seed-migration convention (`commerce/0003`, `engagement/0003`).

### Checks passed

- `ruff check` / `ruff format --check` — clean
- `python manage.py check` — 0 issues
- `makemigrations --check --dry-run` — no additional migrations
- `core.tests.test_rls` — 3/3 (frameworks schema + all 13 tables forced RLS with policy)

### ⚠ Migrations NOT yet applied to Neon

The user must run:

```sh
python manage.py migrate --database owner
```

Applies `frameworks/0001–0003` and `hcm/0004_evidenced_cache`.

### Wave 2 (not yet built)

- `schemas.py`, `selectors.py`, `services/` (scoring: evidenced/competence/readiness;
  workflow: approval state machine; recommender: gap → course), `permissions.py`,
  `api.py` endpoints, `tasks.py` (nightly recompute_evidenced), `tests/`.
- Studio KSB tagging (course/question/assignment rubric) and all frontend — awaiting
  mockups.

---

## M17 HCM Foundation — backend Wave 1 + Wave 2 (2026-11-21)

New `hcm` Postgres schema and Django app: member profiles, qualifications catalogue, CPD log,
quarterly rollup table, wellbeing surveys, activity sessions.

### What was built

- **`backend/apps/hcm/`** — full app, no frontend yet (see brief; awaiting mockups).
  - `models.py` — 7 models: `MemberProfile`, `Qualification`, `MemberQualification`,
    `MemberQuarter`, `WellbeingSurvey`, `CpdEntry`, `MemberActivity`. Every table in the
    `hcm` schema with FORCE RLS, composite FKs `(org_id, x_id)`, and business-rule check
    constraints (level 1-4, no self-manager, 0-1 scalars, etc.).
  - `migrations/0001_initial.py` — CREATE SCHEMA hcm, 7 tables, GRANT to lms_app.
  - `migrations/0002_security.py` — `company_only` RLS on 6 tables; `manager_of_unit` on
    `wellbeing_surveys` (members + their managers only); 8 composite FKs.
  - `migrations/0003_backfill.py` — idempotent `get_or_create` of `MemberProfile` for every
    active `OrgMember` at migration time.
  - `schemas.py` — `ProfileOut`, `MyProfilePatch`, `HrProfilePatch`, `QualificationOut`,
    `MemberQualificationOut`, `CpdOut`, `WellbeingIn`, `WellbeingOut`, `HcmOk`.
  - `selectors.py` — `profile_for`, `profile_payload`, `member_in_org`,
    `qualification_catalogue`, `member_qualifications`, `cpd_entries`, `recent_wellbeing`.
  - `services.py` — `update_my_profile`, `update_hr_profile`, `create_qualification`,
    `award_qualification`, `record_external_cpd`, `submit_wellbeing` (mirrors latest scalars
    onto `MemberProfile` on each submit; bumps `cpd_hours_cached` after CPD entry).
  - `permissions.py` — `active_member_id`, `is_self`, `is_hr_admin`, `require_hr_admin`,
    `require_self_or_hr`.
  - `api.py` — 11 endpoints at `/api/v1/hcm/`: self-service (`/me/profile`, `/me/cpd`,
    `/me/wellbeing`, `/me/qualifications`) + HR admin (`/qualifications`, `/people/{id}/…`).
  - `tests/test_hcm.py` — 14 integration tests covering profile read/patch (self + HR),
    qualification create/award, CPD add/list + cache update, wellbeing submit/list + scalar
    mirror, typed-schema contract check. **14/14 passed**.
- **`backend/core/rls.py`** — `MEMBER`, `ORG_ROLE` constants; `manager_of_unit()` helper
  building an LTree ancestor EXISTS policy (staff / self / admin / manager).
- **`backend/core/tenancy.py`** — `TenantMiddleware` now also sets `app.member_id` and
  `app.org_role` per request; `tenant_context` context manager extended with the same kwargs.
- **`backend/apps/org/selectors.py`** — `active_member_scope()` (single query resolving
  member_id + role; replaces `is_active_member` for the middleware).
- **`backend/config/settings/base.py`** — `apps.hcm` added to `DOMAIN_APPS`.
- **`backend/core/tests/base.py`** — `hcm` added to `TRUNCATE_SCHEMAS`.
- **`backend/core/tests/test_api_contract.py`** — `/api/v1/hcm/` added to `TYPED_PREFIXES`.
- **`docs/milestones/M17-hcm-foundation.md`** — formal milestone brief.
- **`docs/client-questions.md`** — entries 23–29 (PsyCap scale, wellbeing retention, manager
  visibility, CPD verification, line manager assignment, manager unit scope, adjustments).

### Checks passed

- `ruff check` / `ruff format --check` — clean
- `python manage.py check` — 0 issues
- `makemigrations --check --dry-run` — no additional migrations
- `core.tests.test_rls` — 3/3 (hcm schema + RLS policies)
- `apps.hcm.tests.test_hcm` — 14/14

### ⚠ Migrations NOT yet applied to Neon

The user must run:

```
python manage.py migrate --database owner
```

This applies `hcm/0001_initial` (schema + tables), `hcm/0002_security` (RLS + composite FKs)
and `hcm/0003_backfill` (MemberProfile rows for all existing OrgMembers).

### Not in this milestone

- **Frontend:** no HCM screens yet — awaiting mockups (see M17 brief BLOCKED section).
- **Celery tasks:** `refresh_cpd_cache`, `create_next_quarter`, `rollup_quarter` — deferred to
  the tasks wave of M17 or the next milestone.
- `MemberQuarter.kpi_score` and `competence_score` stay NULL until Phase 1 (Frameworks) and
  Phase 2 (PMS) fill them.

---

## Embedded course checkout — Stripe Payment Element (2026-11-17)

Our own branded checkout page for a single-course "Buy now", replacing the jump to Stripe's
hosted page. Additive: the hosted Checkout Session flow is untouched and still used by the
cart and all other purchases.

- **Backend (additive, no migrations):**
  - `gateway.create_payment_intent` / `retrieve_payment_intent` (the only new Stripe calls).
  - `services.create_order_intent` — prices the cart (same `price_cart`), builds the PENDING
    order (shared `_build_pending_order`, also used by `create_order`), creates a PaymentIntent
    and returns its `client_secret`. Free / 100%-coupon orders fulfil at once (no intent).
  - Webhook `payment_intent.succeeded` → `fulfil_order` (idempotent, same amount/currency
    checks). `sync_order_from_stripe` now also completes PaymentIntent orders (success-page
    fallback when the webhook is late / no Stripe CLI locally).
  - Endpoint `POST /api/v1/commerce/checkout/intent` (`CheckoutIntentOut`) returns the
    client secret + the public key. `settings.STRIPE_PUBLISHABLE_KEY` added (public `pk_`,
    safe for the browser; still `.env` only).
  - Tests: `EmbeddedCheckoutTest` (3) — enrol only after the signed webhook, idempotent
    retry, amount mismatch refused, free course needs no intent. Full `test_commerce` green.
- **Frontend:**
  - `lib/stripe.ts` loads Stripe.js from `js.stripe.com` (no npm dependency; card fields are
    Stripe's iframes, never our server).
  - `pages/shop/CheckoutPayPage.tsx` at `/checkout/pay/:slug`: course + order summary on the
    left (our `CourseThumb` artwork, real course data, 30-day refund), the Stripe Payment
    Element on the right, styled via the Appearance API to our tokens (light/dark). Falls back
    to hosted checkout if the publishable key is not set. "Buy now" on a paid course routes here.
  - `useCheckoutIntent` hook; `schema.d.ts` regenerated. `tsc -b` and `vite build` pass (the
    page is a separate lazy chunk; main entry unchanged).
- **Fixture repair (same B2C-03 pattern already applied to `core/tests/factories.py`):**
  `test_commerce.CommerceBase.course()` priced the course *after* `submit`, which the publish
  checklist now rejects; it now sets the price + `cash_price_tier` before submit and seeds one
  live `TokenRate`. This had been failing every test in the file.
- **USER MUST DO:** add `STRIPE_PUBLISHABLE_KEY=pk_…` (the sandbox's public key) to
  `backend/.env`. Without it the page falls back to hosted Stripe (still works). See NEEDS-USER.

## Site-wide dark-mode native-control fix (2026-11-12)

- Native form controls now inherit the active browser `color-scheme`; `select` option
  sheets have explicit surface/text colours, fixing white Windows/Chrome dropdowns with
  unreadable dark-mode text across every shared `NativeSelect` usage.
- Browser autofill, native popup scrollbars, the document/root canvas and the browser
  theme colour now follow light/dark mode without white flashes.
- Intentional white document surfaces (certificate previews and QR codes) are unchanged.
- Verification: TypeScript and the production build pass; focused lint is clean. A
  headless Chrome dark-mode capture confirmed the page canvas, loading state, header and
  footer remain dark. The live logged-in Chrome inspection was unavailable because its
  window was minimised; the compiled CSS contains the native option/autofill rules.

## B2C-FE PR1 — Learner wallet & monetization UI (2026-11-11, built, not yet router-wired)

Developer A (B2C), branch `feat/frontend-b2c-v2`. The learner-facing half of the B2C v2 frontend.
Owner decision (2026-11-11): build the learner surface first, admin console after.

**Shared baseline (integrator step, done first):** regenerated `frontend/src/api/schema.d.ts` from the
audited backend (`tools/dump_openapi.py` → `openapi-typescript`). The committed schema predated the
whole token backend; it now carries all 15 `/commerce/tokens/*` learner endpoints and the
`/console/pricing/token/*` + `/console/wallet/*` admin surface.

**New files**
- `frontend/src/features/b2c/api.ts` — typed query/mutation hooks for wallet, packs, rate, top-up
  limits, access resolver, unlock, cash packages, subscriptions. Every money/wallet call sends
  `X-Org-Id: ''` (personal). No amount is computed in the browser.
- `frontend/src/features/b2c/UnlockButton.tsx` — the single content gate. The server access resolver
  decides whether to show a purchase prompt at all, so a person with existing access (subscription,
  package, legacy, prior unlock) is never asked to pay again. Confirm-to-spend dialog; 409 treated as
  already-unlocked; insufficient balance routes to buy tokens. No optimistic unlock.
- `frontend/src/pages/b2c/WalletPage.tsx` — balance, expiring-soon (FEFO) warning, grants + ledger tabs.
- `frontend/src/pages/b2c/TokenBuyPage.tsx` — token packs + custom top-up (truthful "no rate configured"
  state when `/rate` is null; min/max from `/topup-limits`; token estimate is preview-only).
- `frontend/src/pages/b2c/TokenResultPage.tsx` — Stripe return for packs/top-ups. Polls the wallet
  balance against a pre-checkout baseline (sessionStorage); never grants from the URL; graceful timeout.
- `frontend/src/pages/b2c/SubscriptionPage.tsx` — unlimited personal plan: plans, checkout, active
  status (active/trialing/past_due), renewal/cancel state; manage/cancel via the Stripe billing portal.
- `frontend/src/pages/b2c/PackagesPage.tsx` — cash course bundles; success lands on My Learning (real
  server-granted enrolments).
- `docs/features/b2c-monetization-v2/frontend-b2c-route-manifest.md` — route/nav manifest for the integrator.

**Workaround (contained):** `frontend/src/features/commerce/api.ts` `useCheckout` now asserts the true
commerce checkout shape, because the B2B `apps/corporate/api.py` reuses the Ninja class names
`CheckoutIn`/`CheckoutOut` and corrupts the generated types. Runtime is unaffected. See NEEDS-USER item 0.

**Checks:** `tsc -b` clean, `oxlint` clean on the new files, `vite build` passes (main entry unchanged at
339 kB — the B2C pages aren't bundled until the integrator wires the router). No automated UI tests added
yet; no E2E yet; no browser screenshots yet.

## B2C-FE PR2 — CoursePage, catalogue exposure, admin console (2026-11-11, built, not router-wired)

Continues PR1 on the same branch.

**Backend (additive, typed):** `apps/catalog` now exposes the B2C token fields the learner UI needs.
`CourseDetail` gains `full_course_token_price`, `token_pricing_mode`, `in_subscription`; `LectureOut`
gains `id` (the unlock/access `target_id`), `token_price`, `is_free_preview`, `excluded_from_subscription`.
Populated in `apps/catalog/api.py::course_detail` (the curriculum selector already loads the rows; no
`.only()` to extend). Test added: `core/tests/test_m1_marketplace.py::…::test_course_detail_exposes_b2c_token_fields`.
`manage.py check` clean, `makemigrations --check` clean (no model/migration change). **The focused test
could not be run to green** — the shared Neon dev DB killed the connection mid-run ("terminating connection
due to administrator command" / deadlock), the documented shared-branch hazard; the change is verified by
`check`, the OpenAPI rebuild and `tsc`.

**Frontend added:**
- `pages/CoursePage.tsx` — resolver-gated: an already-entitled person (subscription/package/legacy/token)
  sees "Unlocked via …" and Start learning instead of any purchase prompt; a token full-course unlock path
  (`UnlockButton`) when `full_course_token_price` is set; per-lecture token badges in the curriculum; an
  "included in the Unlimited plan" cross-link.
- `features/b2c/console.ts` — admin hooks: price tiers, packs CRUD, rates, top-up policies, bonus campaigns,
  token audit, wallet detail/ledger/adjust, student search. Bodies typed straight from the schema.
- `pages/console/b2c/TokenPricingPage.tsx` — tabs: packs, exchange rate (handles `RATE_EFFECTIVE_FROM_PAST`),
  top-up limits, bonus campaigns (activation shown as blocked by F02), audit (paged).
- `pages/console/b2c/AdminWalletPage.tsx` — learner search → balance, grants, ledger, mandatory-reason adjust.

**Checks:** `tsc -b` clean, `oxlint` clean on all B2C files, `vite build` passes.

**Deferred (documented in NEEDS-USER 0b/0c):** player in-token-unlock (deliverable 7 — needs player-outline
exposure of lecture pk/token_price/lock-reason + the entitlement-vs-enrolment question); admin
per-course/-lecture price + distribution-preview UI (`__UNSET__` sentinels); per-material unlock (materials
not in the curriculum/player outline). **Deferred by boundary:** PlansPage team-subscription removal
(deliverable 10) — it is B2B company billing; left to B2B coordination per the owner's "don't touch B2B".

**Git writes (branch/commit) still not performed — awaiting owner authorization.**


## B2C-01 — Unified Content Access Engine (2026-11-10, landed)

Milestone brief: `docs/milestones/M9-b2c-token-unlock.md` (done section at the end).
The additive foundation for B2C content authorization. **No wallet spending, no Stripe
changes, no B2B logic changes.** New `platform.ContentEntitlement`, `platform.AccessAuditLog`
and `apps.platform.access.resolve()` wire into `learning._check_unlocked` for personal
enrolments. B2B assignments bypass the B2C resolver (`Enrollment.org_id IS NOT NULL`).

Migrations generated (NOT applied to Neon by this milestone):
- `platform 0004_accessauditlog_contententitlement` — the two new tables, all additive.
- `platform 0005_b2c_access_engine_rls_and_backfill` — user-scoped RLS on both tables
  plus idempotent `legacy_purchase` backfill (`ContentEntitlement` mirror for every
  non-expired personal `Enrollment`). Safe to re-run; the existing `Enrollment` row is
  never touched.

Unblocks: M-wallet / M10 (cash package fulfilment), M12 (course-outline bulk fast path,
Bunny/Azure/live-join gating), M16 (grandfathering completion).

## Where things stand (2026-11-08)
| Area | State |
|---|---|
| Backend | Complete for the demo: 191 tests in 42 files (counted 2026-11-08; the last full run was 103 at M3, the next is in the verification pass), ruff clean. All learner/business/studio/console APIs exist. |
| M0 foundation | Done: design system (`/design`), layouts, sign-in, workspace switcher, home, course page, My learning, HR compliance overview |
| M1 marketplace | Done |
| M2 learning | Done |
| M3 business | Done |
| M4 studio | Built (checkpoint, pushed). Its E2E, phone check and reviewer pass are moved to the final test round after M6 (user decision, 2026-11-07) |
| M5 console | Built: P1–P20 committed, every M5-gaps line ticked. Lean verification (section V); the full pass is deferred (below) |
| M6 polish | To do |
| Testing | **All browser testing happens after M6** (user decision): the E2E scripts for M4 to M6, the phone check, the reviewer and a full-site demo run. Backend tests are still written with each change |
| Deployment | To do: production migrate + seed, public webhooks (Stripe, Bunny), Azure CORS |

## M5 review fixes (2026-11-08, planner review; commit "M5 review fixes")
- **Stripe events added by the user (production endpoint `https://learnhub.abcsolutions.ai/api/v1/commerce/webhooks/stripe`):**
  `checkout.session.async_payment_failed` closes the pending order as failed and tells the buyer;
  `customer.subscription.paused / resumed / trial_will_end` tell the subscriber (access already follows the
  status); `pending_update_*` re-sync; `invoice_payment.paid` and `payout.paid` are stored and ignored on purpose.
  The handler also uses `invoice.payment_failed` and `charge.succeeded`: add them in Stripe. New wording:
  engagement **0008_payment_notices** (insert only), applied on dev and e2e; production runs it on deploy. Tested.
- **Forgot password (user request):** `/account/password/reset` (email → link, same answer for unknown addresses)
  and `/account/password/reset/key/:key` (link checked first; new password with show/hide, strength meter and
  confirm; expired or used links offer a new one). Uses allauth's headless reset endpoints; the email links to
  `FRONTEND_URL`. Backend test covers the whole flow, one-time links and unknown emails.
- **Bug (user): a fully watched video said parts were skipped.** The lecture was saved with length 0 (the video
  was attached before Bunny finished encoding it), and completion ignored lectures without a length. Completion
  now uses Bunny's length for the video when the lecture has none, and when Bunny reports a length, lectures
  still at 0 get it. Tested. Existing lectures already at 0 with a ready video keep showing 0 as their length
  (a one-off data fix on Neon needs the user's OK); they do complete now.
- **Bug (user): "Learning as" Personal / company did nothing.** Switching removed cached data but did not reload
  what was on screen. It now resets those queries (the page reloads for the new space) and confirms the switch.
- **Bug (user, 2026-11-08): "Lecture finished" but the lecture wasn't ticked.** With Redis on, watch time sits
  in Redis until the once-a-minute Celery flush, so the player's check 2.5 s after the end found nothing. The
  beat sent when a video ends (`heartbeat` with `ended: true`) is now written at once and returns
  `completed`; the player says "Lecture complete", or explains that skipped parts mean it isn't complete yet.
  The rule is unchanged (real watch time ≥ the lecture's minimum, 90% by default). Tests added.
- **Neon migrations and seeds (user said Claude Code runs them).** `showmigrations` was checked before each run;
  every pending migration was additive. **dev:** already migrated and seeded when checked (by the planner, 08:26 UTC);
  then identity **0003_instructor_invites** applied, and `seed_console_demo` re-run (added the instructor earnings
  and 25 certificates). **e2e:** the 11 pending migrations (engagement 0005, catalog 0005, identity 0002, the 9 M5
  ones) applied, then identity **0003_instructor_invites**; `seed_console_demo` ran. `seed_demo` on both: demo
  data already there, so it refused and changed nothing (never reset). e2e runs use `tools/harness/on_e2e.py`
  (loads `backend/.env.e2e` without printing it).
- **2-step sign-in QR code:** `GET /identity/mfa/totp-qr` draws the pending key's QR as SVG on the server with
  allauth's own `qrcode` (no new dependency); the set-up card shows it next to the key. Only signed-in users
  with a set-up in progress get one; the key is never in the response as text (tested).
- **Studio > course builder > Certificate tab (mockup 23):** pick the platform default, an approved platform
  template or an approved own design; design your own (style, colours, wording, what's shown, signatory) with
  the live preview. Own designs go to staff for approval (pending / not approved with the reason shown); editing
  an approved one sends it back for approval.
- **`seed_console_demo` earnings:** seeded paid orders get sale earnings and refunded items refund earnings,
  dated like the order, so commissions, balances and payouts match sales (adds rows only; tested).
- **Settings > default currency** now decides a new visitor's first currency (server: `?currency=` → saved
  preference → setting → GBP, active currencies only; the currency menu shows the same). Tested.
- **Pending instructor invitations (client question 22):** new table `identity.instructor_invites` (staff-only
  RLS). Console > Instructors > Invitations lists invitations not yet accepted or cancelled (expired ones too),
  with Resend (fresh 7 days, audited) and Cancel (every emailed link for it stops working, audited). Inviting the
  same email again reuses the pending row. Accepting closes it. Links sent before this change still work.
- Checks (lean, section V): ruff clean, `makemigrations --check` clean, `tsc -b` and `vite build` pass (main entry
  unchanged at 372 kB). Tests run: seed, MFA QR, default currency, console people (invites), API contract, RLS: all OK.
  The full suite is not run now (user, 2026-11-08): it belongs to the verification pass.

## M5 console (2026-11-08, built; verification pass pending)
Every control in mockups 26, 25, 45, 05, 22, 20, 13, 33, 30, 36, 18 and 02 is wired to the real API; no
`ComingSoon` page is left. Packages, one commit each: P1 contract/routes/nav/search, P2 `seed_console_demo`,
P3 dashboard, P4 approvals, P5 courses, P6 students and instructors, P7 sales, P8 subscriptions, P9 pricing,
P10 promotions, P11 commissions, P12 payouts (+ `/studio/payouts`), P13 certificates, P14 communications,
P15 moderation (+ learner Report), P16 companies, P17 reports, P18 settings (+ 2-step sign-in), P19 audit.
Built by four parallel helpers by area plus the coordinator; every helper's suites were re-run by the
coordinator before committing (B 36, D 31, A+C 69 tests: all OK).

**Checks run (lean, section V):** backend tests per area (above), ruff, `makemigrations --check` clean,
`tsc -b` and `vite build` pass. The main entry chunk grew 363 → 372 kB: the site-wide wrapper (`SiteRoot`:
banner, maintenance page, branding) and the 2-step sign-in hooks load on every page by design.

**Seeding:** `python manage.py seed_console_demo` after `seed_demo` (dev and e2e, after the migrations). Adds
only; every row has a fixed marker, a second run adds nothing (tested). Seeded learners have no password. Its
orders get instructor earnings through the real `record_sale` / `record_refund` path (review fix, below).

**Bugs found and fixed while integrating**
- Duplicate schema names across helpers (`ConsoleReportOut`, `ConsoleActivityOut`, `ConsoleCoursePriceIn`): renamed.
- Price rule "Apply" crashed (`select_for_update` over a nullable join): it now locks the rule row only.
- `/people/{user_id}` swallowed `/people/students` (405): account routes moved to `/people/accounts/…`.
- Maintenance mode and cached settings leaked between tests: the test base now clears the cache after each test.
- The seed duplicated rows on a re-run (shared random stream): each order now has its own stream.

**Known limits (not hidden in the UI)**
- The language setting sets `<html lang>` only (the UI is English).
- Subscription promotions are redeemed through Stripe coupons, so their per-person limit is not counted.
- `SchemaTransactionTestCase` does not restore the seeded `revenue_shares` rows; tests that change them reset them.

**Staff bell:** applications, course and template submissions, tickets and replies, reported content, learner
refunds, payout requests and due payouts, FX failures and red health tiles (once an hour per service).

**E2E:** `tools/harness/e2e_m5.js` (acceptance 1–17) and the fixture `tools/harness/e2e_staff.py` are written,
**not run**. Their labels come from the builders' reports; reconcile on the first red run. 2-step sign-in with a
real TOTP code is a manual step in that pass.

### Verification pass M4 + M5 (deferred by the user, run later)
Full backend suite, `e2e_m4.js`, `e2e_m5.js` (acceptance 1–17), M1–M3 E2E reruns, phone check on every console
route, light/dark screenshots vs mockups, reviewer agent.

## Migrations the user must run on Neon
- `python manage.py migrate --database owner`: engagement **0005** (M2): inserts the "work_marked" notification wording. Adds only.
- Same command, **on dev and on e2e**, for two new columns (2026-11-07). Both add a nullable column only; no existing data changes. The app's table grants already cover new columns:
  - catalog **0005** `lectures.prerequisite_key` (prerequisite lessons);
  - identity **0002** `instructor_profiles.platform_fee_bps` (each instructor's platform fee).
  Until they run, the studio, player and console pages that read these columns fail on Neon.
- **Done 2026-11-08 by Claude Code (user's answer): all of the above and the M5 set below ran on dev and e2e,
  plus identity 0003_instructor_invites (new table, staff-only RLS).** Nothing is pending.
- **M5 (dev and e2e, same command; adds tables, columns and rows only, checked with `sqlmigrate`):** catalog **0006_console**, learning **0004_console** and **0005_console_a_verify** (a new certificate-check function; the old one stays), commerce **0004_console**, payouts **0003_console**, engagement **0006_console** and **0007_console_templates** (inserts notification wording), payouts **0004_console_c_request_failed** (choices only, no SQL), platform **0003_console_settings** (inserts settings). The console fails on Neon until these run.

## Settings still needed
- **Production web server (LiteSpeed): app links opened directly return 404** (`/login`, email links such as
  `/account/password/reset/key/…`, any refresh). The site's `.htaccess` needs the single-page-app fallback below,
  added **after** any existing rules that send `/api` and `/_allauth` to Django (not shipped in the build, so it
  can't overwrite those rules):
  ```
  RewriteEngine On
  RewriteCond %{REQUEST_URI} !^/(api|_allauth|admin|static|media)(/|$)
  RewriteCond %{REQUEST_FILENAME} !-f
  RewriteCond %{REQUEST_FILENAME} !-d
  RewriteRule ^ /index.html [L]
  ```
- **Production: `FRONTEND_URL`** = the site's public https address (e.g. `https://learn.example.com`). Every link in emails (sign-up confirmation, notifications, reminders) and Stripe's return pages use it. Unset, it was `http://localhost:5173`; production now refuses to start without a public https value.
- Azure storage account → Resource sharing (CORS) → Blob service: allow the frontend origin, methods PUT/GET/HEAD, headers `*`. Without it, browser file uploads fail (assignment hand-ins, and later studio files).
- Google/Microsoft sign-in: app registrations (`MICROSOFT_LOGIN_*`, `GOOGLE_*`); the buttons appear automatically.

## Live service checks (all PASS; they never print secrets)
| Service | Check |
|---|---|
| Azure Blob (learnhubfilesdemo / lmsdemo-resources) | `python manage.py check_storage` |
| Stripe test sandbox "KBC sandbox" | `python manage.py stripe_setup` |
| Microsoft Graph email (MAIL_MODE console for now) | `python manage.py check_mail <address>` |
| Bunny Stream library 798627 | `python manage.py check_bunny` |

Local Stripe webhooks: `stripe listen --forward-to localhost:8000/api/v1/commerce/webhooks/stripe --events checkout.session.completed,checkout.session.async_payment_succeeded,checkout.session.expired,customer.subscription.created,customer.subscription.updated,customer.subscription.deleted,invoice.paid`

---

## Basic payouts with an admin-set fee (2026-11-07, user decision; closes NEEDS-USER 2)
The user asked for something simple and flexible for the demo:
- **Default fee for new instructors.** Staff set the platform's cut of a marketplace sale (for example 20%). `GET/PUT /console/platform-fee` stores it as the marketplace row of `payouts.revenue_shares` (`instructor_bps = 10000 - fee`), so there is one source of truth.
- **Kept on approval.** Approving an instructor (`POST /console/instructors/{id}/decision`) copies the default at that moment into `instructor_profiles.platform_fee_bps`. Changing the default later only affects instructors approved after the change (and anyone with no fee of their own).
- **Per-instructor fee.** `PUT /console/instructors/{id}/fee` with `{"fee_pct": 12.5}` sets a custom fee; `{"fee_pct": null}` returns them to the default. `GET /console/instructors` shows `platform_fee_pct` and `fee_is_custom`. Every change is audited.
- **Where it applies.** `payouts.services.record_sale` uses the instructor's own fee for marketplace sales. Sales through the instructor's own coupon (97%) and the subscription pool (25%) keep their channel rates. Each earning line stores the rate it was made at (`share_bps`), so changing a fee never rewrites past earnings.
- **Instructor view.** `GET /studio/revenue` returns `platform_fee_pct` and `fee_is_custom`. The Sales & earnings page says "You keep X% of each marketplace sale".
- The console screens for these settings are built in M5 (P4 Instructors, money settings). The API is ready and tested.
- Not built (out of scope by the user's choice): a payout request button, payout schedule settings, more than one payout method, and Stripe Connect onboarding. The monthly bundle, £25 minimum and 30-day hold stay as they are (client question 2).
- Tests: `apps/payouts/tests/test_payouts.py::test_instructor_fee_replaces_default_on_marketplace_only`, and the fee steps in `core/tests/test_api_console.py`.

## Prerequisite lessons (2026-11-07, user request; closes NEEDS-USER 3)
**What it does.** An instructor can make a lesson require another lesson first ("Require students to complete another lesson first" in mockup 12). The learner can't open the locked lesson until the earlier one is complete.

**Rules**
- Data: `catalog.lectures.prerequisite_key` (nullable UUID). It points to the other lesson's `lecture_key`, not its id, because keys stay the same across course versions (new drafts copy the field).
- When the instructor sets it (`PATCH /studio/lectures/{id}` with `prerequisite_key`, or `null` to remove it), `services._check_prerequisite` rejects:
  - the lesson itself;
  - a lesson from another course or version;
  - a lesson that comes later in the course order (module position, then lesson position).
  The error code is `bad_prerequisite`.
- Lessons can be moved or deleted after the prerequisite is set. If the prerequisite is then missing or comes after the lesson, the **publish checklist** shows "Lesson 'X' needs a prerequisite that comes before it." and blocks submitting.
- Learner side (`apps/learning/api.py::_check_unlocked`, run inside `_lecture`): the lesson content, heartbeat, mark complete, quiz start, assignment hand-in and upload, file downloads and new notes all answer **403 `locked`, "Finish “X” first."** until the prerequisite has a completed progress row. If the prerequisite is missing from the live version, nothing is locked (fail-open, so learners are never stuck).
- The player outline (`GET /learning/enrollments/{id}`) gives each lesson `locked`, `prerequisite_key` and `prerequisite_title`, using the same rule with no extra queries.

**UI**
- Studio, Lesson settings card: a "Prerequisite lesson" switch. When it's on, a list of the lessons before this one (numbered `1.2 Title`), with the previous lesson chosen by default. A broken prerequisite is shown as "Missing lesson" with an error.
- Player: a lock icon and "Finish “X” first" in the course outline. Opening a locked lesson shows a locked screen with a button to go to the prerequisite. The page never asks the server for a locked lesson. "Resume" skips locked lessons.

**Tests:** `core/tests/test_api_studio.py::PrerequisiteTest`, covering the studio rules, the checklist after a reorder, the 403 lock, unlocking after completion, and the outline flags.

## M4 change log (everything changed since M3, for the planner's review)
Checkpoint commit `bff6820`, then the payouts and prerequisite work above.
- **Studio screens:** teach/apply; dashboard; my courses; the course builder:
  - Details: outcomes, requirements, rich-text description;
  - Curriculum: the mockup-12 inline editor;
  - Pricing, Coupons and Publish (checklist, submit, versions).
  Also: students, marking (files, rubric scores, essay prompts), Q&A, reviews and announcements, revenue, payouts. New artwork: `storyboard` and `coins`.
- **Studio API (all typed, in `studio_schemas.py`):**
  - dashboard;
  - instructor status on `/identity/me`;
  - submission file download;
  - draft status on course rows;
  - video details, parts, key moments, thumbnail, subtitles and fetch-by-link;
  - the editor tree carries the video's file name and size, and `prerequisite_key`.
- **Bunny:**
  - connect timeout and one retry; network errors return 503 (they used to be 500s);
  - status poll fallback when webhooks can't reach a laptop;
  - the publish checklist refreshes unfinished videos;
  - reapplying after rejection resets the application to pending.
- **Stripe:** the thank-you page asks Stripe for the Checkout Session when the webhook hasn't arrived (rate-limited, same checks as the webhook). The page no longer waits for ever: it shows a slow state and a retry button.
- **Learner:**
  - video parts and key moments listed under the video, and clicking one seeks the player;
  - notes capture the current second, which can be edited (`PATCH /learning/notes/{id}`), and clicking the time seeks the video;
  - prerequisite locks.
- **Fixes:**
  - feedback showed `<p>` tags: the learner views now render rich text safely (`RichOrText`);
  - `core.html.plain` stored `&amp;`: it now unescapes. Old dev rows are left as they are;
  - learner answers were rendered as HTML on the marking screen (XSS risk): now plain text;
  - the Swagger docs page lacked CSRF;
  - sign-up with an existing email now shows a safe hint (no account probing);
  - the contract test reads files as UTF-8.
- **Payouts:** basic fee settings (see above).
- **Migrations to apply:** catalog 0005, identity 0002 (see the top of this file).

## Extra (agreed with the user, 2026-11-07): video parts, notes moments, thumbnails (built)
Built 2026-11-07, waiting for the user's manual test.
- API: `GET studio/media/{id}/details`, `PUT studio/media/{id}/parts`, `PUT studio/media/{id}/thumbnail`; learner lecture content has `parts` and `moments` (from Bunny, cached 10 min, refreshed on save); `PATCH learning/notes/{id}` (time, clear time, text). Tests in test_api_studio / test_api_learner.
- Bunny thumbnails: the API can't pick a frame by second, so the picker offers Bunny's 5 frames or an https image link (file upload would stream through Django). The pull zone blocks requests without a referrer: `<img>` tags send one; **the production domain must be in Bunny's allowed referrers**.
- Webhook fallbacks for laptops: the order poll asks Stripe for the Checkout Session, the video status poll asks Bunny (both rate-limited, same checks as the webhooks).
1. **Instructor, in the builder's video sheet (both saved to Bunny through its API, so they show in Bunny's own player):**
   - **Parts = Bunny chapters:** name + start time (pick from the preview or type `mm:ss`); each part runs to the next one's start.
   - **Key moments = Bunny moments:** a label at a single second (e.g. "Key formula", "Common mistake").
2. **Learner: the video's parts and key moments** in Bunny's player, and also listed under the video in our style (parts as a list, moments as chips); clicking one seeks the player there (player.js `setCurrentTime`, no reload).
3. **Learner notes moments** (our style, nothing drawn in the iframe): a new note gets the current second automatically; the time can be edited by hand (`mm:ss`) before or after saving; notes are listed under the video and clicking the time seeks the video instantly. Private to the learner (notes are already private rows; needs a note-update endpoint for the time).
4. **Thumbnail picker** in the video sheet: the frame at a given second, or an uploaded image, saved to Bunny.
Keep Bunny's player (no custom player, no hls.js).

## Curriculum redesign to mockup 12 (2026-11-07, user request)
- The drawer is replaced by an inline editor: course content tree on the right (modules, drag + menu reorder, Add module, Bulk upload, tips), lesson editor in the centre (type list, video source upload / external link, file row, processed versions, subtitles, parts/moments/thumbnail), Lesson settings card (free preview, duration hh:mm:ss, completion %, required, Cancel / Save lesson). `?lesson=<id>` in the URL; phones show the list first.
- API (typed, tested): `POST studio/media/videos/fetch` (Bunny fetches a direct file link; found again by a marker title, since Bunny's fetch returns no id), `POST/DELETE studio/media/{id}/captions` (.srt/.vtt up to 1 MB: **the one upload that passes through Django, approved by the user**, forwarded to Bunny, never stored), details add `resolutions` and `captions`, the editor tree's video adds `filename` and `size_bytes`.
- Prerequisite lesson: built later the same day (section above). No autosave claim.
- Also fixed today: learner feedback showed `<p>` tags; `core.html.plain` stored `&amp;` (now stores the text); learner answers were rendered as HTML on the marking screen (stored-XSS risk, now plain text); course description uses the rich-text editor.

## M3 business (done)
- **Screens (all `/business/*` placeholders replaced):**
  - training matrix: KPI strip, URL filters (`unit`, `role`, `status`, `req`, `q`), sticky header/column, keyset "Load more", legend; cell → side sheet with the person's requirement: Extend, Exempt / Revoke, Record completion, Void, Send reminder, history timeline; phone = list of people by worst status;
  - requirements: compliance ring, targets as chips, sheet form (Course, Schedule, Reminders, Who it applies to), archive with confirmation; read-only for managers;
  - reports: by requirement, by location, audit trail (admins), CSV export with unit filter;
  - people (KPIs, filters, keyset) and person page (Profile / Training tabs, role and unit edits, remove with confirmation);
  - locations & teams: tree with per-node actions, managers picker, job roles;
  - invitations (single or bulk) and the public `/invite/:token` page (expired/used, wrong account, sign up → confirm email → back to the invite → accept → company workspace);
  - course library (assigned/completed, progress sheet) and 3-step assign with an exact count;
  - billing (plan, seats, portal, buy seats via the M1 team-plan flow) and company settings with live branding preview.
- **Runtime branding:** company colours tint the sidebar's active item and the header (CSS variables on the layout root and the phone drawer only; tokens untouched; text colour picked for contrast). Logo shown when it is an https link.
- **Layout:** `lib/page-art.ts` lets any workspace route pick its artwork (`handle: { art }`); the header search is real (business → `/business/people?q=`) and hidden where an area has none. New artwork: `chartgrid` (reports), `orgchart` (people, invites), `floorplan` (units).
- **API (all additive, typed, tested; no migrations):**
  - every `/api/v1/org/` and `/api/v1/compliance/` endpoint is typed (both in `TYPED_PREFIXES`; `export.csv` in `NOT_JSON`);
  - person view: `units`, `job_roles`, `requirement_id` on records/exemptions, `void_reason`, revoked exemptions kept as history (`revoked_at`);
  - `org/invitations/{token}` returns `role`; units return `manager_ids`; dashboard returns `people_overdue`; `org/assign` accepts `dry_run`.
- **Bugs found and fixed:**
  - managers received the whole company's unit tree (now only their own units);
  - archived requirements' cells leaked into the matrix (status filter, phone worst status);
  - people and matrix lists were in UUID order (now alphabetical: keyset on name + id);
  - the header search box did nothing;
  - unit detail claimed "no training" for sites/teams (now per-unit summary);
  - removing a person flashed an error page; admins were offered "remove yourself";
  - role badges stayed stale after assigning managers; invite redirect used the invited role instead of the real one; a dead pending invite could be offered after email confirmation;
  - CSV download could be cancelled in Firefox/Safari; compliance actions waited for every list to refetch;
  - unit pickers indented by company depth for managers; custom radio groups had no arrow-key support;
  - `/business/units` overflowed on phones (implicit grid column);
  - `serve.py` never started the Celery worker when `REDIS_URL` lives in `backend/.env` (requirement statuses never computed in E2E);
  - a killed test run left rows in the reused test database (the test base now truncates once at the start of each run).
- **Verified:**
  - backend: full suite 103 tests OK (32 min on Neon), ruff clean, `makemigrations --check` clean, query budgets now cover the person view and assignments;
  - `tsc -b` and `vite build` pass; main chunk 384 KB (115 KB gzip), unchanged;
  - `tools/harness/e2e_m3.js`: 21 steps covering acceptance 1–10 (admin, manager and learner, invite sign-up with real email confirmation, CSV header, audit, billing, branding, phone); `e2e_m1.js` and `e2e_m2.js` re-run green;
  - phone overflow + light/dark screenshots on every business route and the invite page: `node tools/harness/phone_business.js shots/phone` (builds its own company, so no demo password is needed); screenshots checked against the specs and mockups 26/05/33.
- **Reviewer:** run on the whole M3 change; all 16 findings fixed (listed above).
- **Harness additions:** `e2e_org.py` (fresh company), `e2e_wsgi.py` records `email<TAB>token` in `invite.log` when the API enqueues an invite (the app never stores or logs the token), `e2e_verify_key.py` (allauth's HMAC confirmation key), `stop.py` (stops the harness processes), `phone_business.js`; `phone_check.js` can switch company (`E2E_DEMO_ORG`).
- **Type generation without a running server:** `tools/dump_openapi.py` writes `logs/openapi.json`; then `npx openapi-typescript ../logs/openapi.json -o src/api/schema.d.ts` in `frontend/`.
- **Lessons:** never run two Django test processes at once against Neon (shared `test_*` database: deadlocks, duplicate keys); Django 5.2 calls `_fixture_setup` at class level, so hook `setUpClass`.

## M2 learning (done)
- **Player** `/learn/:slug/lecture/:key`; `/learn/:slug` resumes; `/learn/:slug/qa/:id` and `/announcements/:id` are notification links.
  - Curriculum sidebar on desktop, drawer on phones; progress ring; prev/next.
  - Finishing the course shows a celebration dialog with the certificate.
- **Lecture kinds:**
  - video: Bunny iframe + player.js; resume, real watch time every 30 s and on leave; placeholder with manual complete when not uploaded;
  - reading, external link, download;
  - live session (countdown; join link from 15 min before);
  - quiz: 7 answer types, timer with auto-submit, drafts survive a reload, review after submitting;
  - assignment: text, https link, up to 5 files sent directly to Azure; rubric; feedback.
- **Tabs:** overview + files, notes (pinned to video time), Q&A, announcements, review.
- **Pages:**
  - certificates (PDF, verify link) and public `/verify/:code`;
  - achievements;
  - required training (per company);
  - notifications page and bell;
  - settings (profile, time zone, currency, password, notification preferences, companies);
  - support tickets.
- **Backend additions:**
  - typed responses for learning/engagement/identity;
  - reloadable quiz review;
  - `my/courses?slug=`;
  - `my-review`, `my/badges`;
  - assignment file uploads (`apps/learning/uploads.py` + purge job);
  - notifications for certificate issued and work marked;
  - badges for personal completions;
  - name sanitising;
  - free enrolment goes straight to the player;
  - order items carry the course slug.
- **Bugs fixed:**
  - the workspace bell was a fake dot;
  - the review-reply link 404'd;
  - badges could get the wrong name;
  - the file purge would have crashed on hand-ins;
  - the quiz result was lost after submit;
  - a stale-cache redirect after enrolling;
  - a self-vote error;
  - an 800 KB icon bundle.
- **Verified:** `tools/harness/e2e_m2.js` (18 steps, every lecture kind, desktop + phone), M1 E2E re-run, phone overflow check, light/dark screenshots.

## M1 marketplace (done)
- **Built:**
  - catalogue filters (sidebar + phone drawer), chips, sort, grid/list, infinite load;
  - course page buy modes;
  - cart with coupon + currency;
  - Stripe checkout + thank-you polling;
  - plans (personal trial, team seats, billing portal);
  - wishlist;
  - purchase history with refunds.
- **Verified:** `tools/harness/e2e_m1.js`.

## STANDING RULES (from the user; apply to every milestone)
1. **Artwork on every page** (no flat backgrounds): see `frontend/README.md` for the variant per area.
2. **Motion**:
   - View Transitions;
   - skeleton cross-fade;
   - stagger;
   - living numbers;
   - micro-interactions;
   - subtle (150-300 ms), reduced motion respected.
3. **Design**: the approved mockups, refined; light and dark mode.
4. **Security and data**:
   - secrets only in `.env`;
   - the app never uses `lms_owner`;
   - no `--fake`;
   - Neon only gains tables, columns and rows; anything touching existing data → ask the user.

## Working rules learned (bugs these prevent)
- Duplicate Ninja schema class names silently corrupt the OpenAPI types → the contract test.
- React Query mutation callbacks don't fire if the component unmounts → derive views from server state, not local flags set in `onSuccess`.
- Never decide a redirect from cached data while it's refetching.
- Grid children need `min-w-0`; tables with `sr-only` need a `relative` wrapper (phone overflow).
- Celery must run (with Redis) for badges and emails; tests run tasks eagerly.
- Import icons one by one (the whole lucide set is ~800 KB).

## Next
1. M5 console, starting fresh. It includes the console screens for the platform fee (default and per instructor).
2. M6 polish (check the main bundle size: ~520 KB minified / 160 KB gzipped).
3. **Final test round after M6** (user decision):
   - the full backend suite. The stopped run on 2026-11-07 had two unidentified errors, around tests #30 and #97: find them;
   - the E2E scripts for M4, M5, M6 and the demo, plus every earlier one;
   - the phone check on every route, in light and dark;
   - the reviewer over the whole branch;
   - a click-through of the whole demo.
4. Deployment.

## B2C-03 — PR 2 done (2026-11-11)

Admin monetization console endpoints + token-pricing contract wired in (PR 2 of 3).
Django-Ninja routes under `/api/v1/console/pricing/token/*`, mounted alongside the
existing cash pricing console via `apps/platform/console/__init__.py`. All endpoints
require `StaffSessionAuth` + `staff(request)`; mutations forward `actor`, `reason`,
and `request` to `apps.commerce.pricing_service`, which continues to own all state.

New files:
- `backend/apps/platform/console/token_pricing.py` — the whole token-pricing surface
  plus `Console…`-prefixed request/response schemas.
- `backend/apps/platform/tests/test_console_token_pricing.py` — 14 endpoint tests.

Modified:
- `backend/apps/platform/console/__init__.py` — registers the new module.
- `backend/apps/catalog/services.py` — `create_draft` now runs
  `pricing_service.migrate_token_pricing_on_republish` after `_copy_content`,
  wrapped in try/except so republish semantics never change on failure.

Endpoints: course list/detail/PATCH, `distribute-tokens` (server-authoritative,
Hamilton allocation; client-side amounts are ignored), per-lecture/per-material
PATCH, bulk course PATCH, token pack CRUD + soft delete, token rate list + create
(past `effective_from` → 400 `RATE_EFFECTIVE_FROM_PAST`), per-currency top-up policy
upsert, bonus campaign list/create/update (activation stays blocked → 409
`F02_BLOCKED`), audit page scoped to token-pricing targets.

UNSET vs null: PATCH bodies default each optional field to the string sentinel
`"__UNSET__"`. The endpoint reads `payload.dict(exclude_unset=True)`; missing →
UNSET (service leaves the column alone), explicit `null` → clears the column,
value → sets the column. `price_tier_id` is resolved to a `PriceTier` row (404 on
unknown id) before forwarding.

Contract test (`core/tests/test_api_contract.py`) still passes — the `Console`
schema-name prefix was already enforced for the console surface; every new schema
starts with `Console…` and every typed response declares its shape.

No new models or migrations. All BLOCKED items from PR 1 (C05, F02, T03, default
top-up bounds) remain BLOCKED.

## B2C-03 — PR 1 done (2026-11-10)

Admin monetization & token pricing — foundation layer (PR 1 of 3). Models, migrations,
service, and tests only. No API routes or UI yet (PR 2 / PR 3).

New tables (all additive):
- `commerce.token_packs`, `commerce.token_rates`, `commerce.topup_policies`,
  `commerce.bonus_campaigns`, `commerce.price_snapshots`.
- Partial unique index `uq_trate_one_open` — at most one open-ended `TokenRate` at a time.
- Partial unique index `uq_topup_active_cur` — at most one active `TopUpPolicy` per currency.

New columns (nullable / defaulted — existing rows unaffected):
- `catalog.courses`: `cash_price_tier_id`, `full_course_token_price`, `token_pricing_mode`.
- `catalog.lectures`: `token_price`, `is_free_preview`.
- `catalog.lecture_resources`: `token_price`, `is_free_preview`.

Service: `apps.commerce.pricing_service` (see M13 brief for signatures).
Audit reuses the existing `platform.audit_logs` partitioned table via
`apps.platform.services.audit()`.

Migrations the user must run (owner connection, Neon):
- `commerce.0005_tokenrate_pricesnapshot_topuppolicy_bonuscampaign_and_more`
- `commerce.0006_token_pricing_constraints`
- `catalog.0007_course_cash_price_tier_and_more`

BLOCKED items (still open — PR 2 cannot close):
- **C05** default auto-weights for token distribution.
- **T03** default grant expiry duration.
- **F02** bonus-campaign activation funding model.
- Default TopUp bounds per currency.

## Delivery-day fixes — token pricing source of truth + suite repair (2026-11-14)

**Token pricing (B2C): one source of truth.** Programme token prices are now derived,
not stored: `apps/commerce/conversion.py` (new) computes
`tokens = round_half_up(cash_price_tier.gbp_minor x TokenRate.current().tokens_per_gbp_minor)`.
- `unlock_course` charges the derived price; `TokenSpend.tokens_total` is the snapshot;
  historical rows untouched; FEFO unchanged.
- Catalog detail + console return the derived price; console also shows the stored value.
- `pricing_service.set_course_price` refuses a stored `full_course_token_price` unless
  `allow_override=True` (console: `price_override: true`) with a reason. Clearing is free.
- The stored column remains as a legacy override used only when no cash tier is set.
- Tests: `apps/commerce/tests/test_conversion.py` (18, all green). No migrations.

**Suite repair (no business-logic changes):**
- Console auth 401→403 bug: `StaffSessionAuth.authenticate` now raises Django's
  `PermissionDenied` (mapped to 403 by core.errors) instead of `ServiceError`, which the
  auth phase surfaced as 401. Verified: learner GET/PUT (any body) → 403, anon → 401,
  staff → 200. `test_console_access` fully green (~600 subtests).
- Test factory bug behind the mass setUp ERRORs: `core/tests/factories.py` submitted the
  course before creating its price; the B2C-03 publish checklist rejects that. The factory
  now creates `CoursePrice` (and, for paid courses, a token price) before submit.
- `test_api_business` expectation updated for the `seats` key added to the assign preview.
- Ruff I001 autofix in `seed_corporate_demo.py`. Ruff + `makemigrations --check` clean.

**Frontend:** `npm run gen:api` regenerated `schema.d.ts` (picks up `price_override`,
`derived_token_price`, and the `flush_now` heartbeat field). `sendHeartbeat` now always
sends `flush_now`. `tsc -b` clean.

Full suite re-run was in progress at the time of writing; earlier targeted runs:
conversion 18/18, unlock+wallet 24/24, console token pricing 22/22,
console access + business API all green.

## B2B Recorded staged instalments (2026-11-16)

Implemented opt-in staged access for new B2B Recorded agreements. Admins configure named lesson stages and map scheduled agreement instalments to them. Employers can view the agreement total, settlement status and dates, plus each allocated learner's progress by stage. Learner lecture access is enforced server-side: confirmed payments release mapped stages, and full settlement releases the whole course. Existing agreements retain their prior behavior by default.

The new `StageInstalment`, `SeatPurchaseStage`, and `StageLecture` records form a provider-neutral schedule and settlement contract. Admin payment requests update local ledger status only. A future payment integration may call the settlement function with a verified reference, amount and currency; this code does not create or send Stripe invoices, process invoice webhooks, collect payment, or run automatic retries. Partial settlements are represented as `partial_paid`; reports use confirmed installment amounts for cash received. Legacy `SeatInstalment`, `covers_months`, and `InstalmentCover` remain a separate time-based seat-coverage path and were not repurposed.

Verification recorded during implementation:
- A focused B2B staged-access run passed (3 tests, using `--keepdb`). This saved run predates the provider-neutral refactor, so it does not verify any invoice integration; the current `test_staged_payment_request_is_local_and_settlement_is_provider_neutral` covers the local request/settlement contract in source.
- A broader B2B programme run was stopped after more than two minutes with four tests reached and no failure output; it is not counted as a pass.
- The saved frontend typecheck, Ruff, format and migration dry-run logs reported success for that implementation snapshot. They were not rerun specifically for this documentation correction.

The staged B2B source migrations (`corporate.0016_recorded_stage_instalments`, `0018_partial_staged_settlement`, and `0019_provider_neutral_stage_payments`) have been applied to the dev owner database in the approved session. They have not been applied to production.

## B2C fixed course instalments (2026-11-16)

- Admins can configure a separate fixed total and installment count per course. The system splits the total evenly in minor units, places any remainder on the final installment, and derives monthly due dates from the course schedule start date. Admins map installments to named lesson stages, configure retry policy for a later integration, choose the early-payment release rule, and decide whether and how existing or late-entering learners use the schedule.
- The ledger supports learner status, cancellation, manual-payment requests and early-payoff requests. Cancellation stops future installments while preserving access to paid stages; refunds require manual review. Confirmed settlement is recorded through a provider-neutral contract. The current code does not collect card details or consent, create a checkout session, schedule or execute charges, run retries, or handle payment-provider callbacks. Learner UI states that payment integration is pending.
- Existing valid cash, token and personal subscription grants retain precedence over staged access. The server checks mapped-stage access and the existing course access-duration rule remains in force.
- Source migrations are `commerce.0011_b2c_course_instalments`, `engagement.0009_course_instalment_notice`, and `learning.0006_fixed_instalment_enrollment_source`. They have been applied to the dev owner database in the approved session; not to production.
- Verification record: the focused B2C instalment suite passed 9 tests with `--keepdb --noinput`; `CommerceBase` pricing regression passed 1 test with the same flags. Ruff passed for `test_commerce.py` and `test_course_instalments.py`. Saved logs also show OpenAPI generation, Django check, frontend typecheck and build succeeded. The initial B2C Ruff run reported 11 issues; there is no saved clean Ruff result specifically for the provider-neutral B2C production modules. The separate Team Live follow-up suite passed 10 tests and included a personal-subscription access regression, not the B2C instalment ledger.


## Personal subscription course access alignment (2026-11-17)

- Personal unlimited subscriptions now include every published personal course marked `in_subscription`, regardless of legacy `PlanCourse` rows. Enrollment, catalog plan-access, and package ownership checks use the same rule. Existing plan-course rows remain untouched; no migration or database write was made.
- The console course picker remains available for Team plans. For personal plans, the admin UI explains that course inclusion follows the course subscription setting and ignores saved course selections.
- Course detail lists only currently active personal unlimited plans. Deactivated plans can still serve existing subscribers through their remaining subscription period.
- Verification: focused subscription access test passed (1 test) with `--keepdb`; `python manage.py check` passed; Ruff check and format checks passed on the five changed Python files; frontend `tsc -b` passed.

## Team subscription Live seat allowance (2026-11-17)

- Team plans can optionally include a configured number of Live seats per billing period. An offered cohort consumes quota only when a company admin accepts it. Acceptance locks the subscription row and rechecks the period cap; requests and existing paid bookings do not consume this quota.
- Companies without an active Team Live allowance retain the existing one-time Live checkout. A company with a configured allowance cannot use paid checkout as an overage path. Included bookings can name attendees, and company-approved cancellation restores quota. Postponement moves included seats to the replacement cohort while preserving the same subscription-period reservation.
- Team subscription entitlements no longer add recorded marketplace courses to the company assignment library; manual business grants still do. Personal subscription course access was not changed.
- Additive source migrations: commerce 0012_plan_live_seat_cap, commerce 0013_plan_live_seat_cap_effective_at, and corporate 0020_team_live_included_bookings. They have been applied to the dev owner database in the approved session; not to production.
- Verification: seven focused tests passed with `--keepdb --noinput`, including concurrent cap enforcement, period reset, cancellation, postponement, paid-checkout bypass prevention, recorded-library exclusion, and existing personal unlimited access. Django system check, Ruff check, and migration dry-run passed. Frontend API type generation completed; typecheck/build results are listed in the handoff.
- Final focused rerun: 8 tests passed, including the employer acceptance endpoint and remaining-quota response.
- Follow-up migration commerce 0013 records when a Team Live cap takes effect. New and changed caps affect offers created from that timestamp onward; older offers retain their previous checkout option. Zero is rejected by the Admin API and UI, and an invalid zero value does not count as coverage.
- Final PM-review verification: 10 focused tests passed, including zero-cap validation and preservation of offers created before a Team Live cap took effect.

## Habiba and Diaa branch integration (2026-11-28)

Integrated `enhance_habiba` (`ebaca13`) and `enhance_diaa` (`1ee1f63`) into main. The separate `enhance_Nieer` intake work is outside this integration.

Conflict decisions:
- Retained the updated course/player layout and category cover images, including fallback handling when a supplied image fails to load.
- Retained configured course access durations and the explicit expired-access recovery screen.
- Used the real bundle detail/checkout flow and purchase-history empty state. Static example bundles and receipts are not presented as financial data; refund enquiries retain the team-review flow.
- Kept the new wellbeing assessment with the shared notification wrapper.
- Removed the superseded KPI page; both department and individual routes use `KpiBoardPage`.

Integration fixes:
- Renamed the learning live-session response to `LearnerCourseLiveSessionOut`, avoiding a collision with the corporate response schema. Regenerated frontend types from the combined API without starting a server.
- Applied the player's existing enrolment, subscription, prerequisite and paid-stage checks before exposing live join links. Added regressions for the join window, expired access and subscription enrolments without a current entitlement.
- Corrected the existing access backfill migration to read and write through `schema_editor.connection.alias`, so fresh database setup does not query the application's separate default database.
- Updated studio and package test fixtures for the existing publication-price requirements and the new usable package enrolments, preserving the documented legacy-enrolment access precedence.
- Formatted the changed Python modules; no application dependencies changed.

Validation completed: Django system/model migration checks without database access, both API contract tests, frontend TypeScript/production build, frontend lint, and the full backend Ruff lint/format checks.

The final local database regression run passed all 78 selected commerce, subscription, package, conversion, studio, HCM and live-session-access tests. The six initially failing fixture/expectation cases also passed their focused rerun before the complete final run.

The only new migration file from the upstream branches is `hcm.0009_wellbeingsurvey_answers`. A read-only query confirmed that it is already recorded on the shared development database. No migration or data change was applied there during this integration. Database regressions use a temporary local PostgreSQL 18 database with RLS enforced for `lms_app`, and third-party integrations disabled. The slower Neon E2E run was interrupted and is not counted as a successful test run.

## B2C-01 Discovery fixes (2026-11-27)

Follow-up to the read-only B2C-01 Home & Course Discovery audit. No reset, no reseed, no destructive SQL.

- Backend: new `GET /api/v1/catalog/stats` (auth=None) returns the real marketplace headline figures derived from the live public catalogue — learners, courses, instructors, rating_avg, rating_count. Added `CatalogStatsOut` schema; two aggregate queries. Public catalog lookups (course_detail, related, preview) now raise the standard `ServiceError("not_found", …, status=404)` envelope (not Django's `{"detail": …}`), and `_require(obj, message)` is the single gate. `GET /api/v1/commerce/tokens/packages` now exposes a `full_minor` "was" price per bundle (sum of the courses' quoted list prices) so the home Offers can show a real saving.
- Seed (additive, idempotent): `core/management/commands/seed_discovery_demo.py`. Publishes hidden reviews via `engagement.moderate_review`, which lets the existing DB counter trigger light up `rating_avg` / `rating_count`; marks the two least-popular public courses free; spreads a real price ladder (£14.99–£49.99) across the paid catalogue; adds a few "advanced" levels and deterministic `picsum.photos/seed/<slug>/800/450` covers on every other course; creates three active `CashPackage` bundles (`discovery-starter-pack`, `discovery-career-boost`, `discovery-pro-track`) through the same validation the admin console uses, each priced below the sum of its courses. Fixed slugs make re-runs idempotent (no duplicates). Nothing is deleted or hidden; the command only ever adds rows or sets fields on existing demo records. Runs under `tenant_context(user_id=admin.id, staff=True)`.
- Frontend: `HomePage.tsx` no longer hard-codes the headline stats, bundle prices or offers. It reads `useCatalogStats()` for the 4 real tiles (Live catalogue data, dynamic as-of date, Skeleton while loading) and `useCashPackages()` for the Offers strip (real `amount_minor` + `full_minor` → computed % saved, CTA routes to `/packages`, the real bundle checkout flow). Featured course cards show "New" when `rating_count === 0` and use `CourseThumb` with an `onError` fallback (brokens fall back to the generated cover). Working search/filters/sorting/pagination/categories path is untouched.
- Runtime observations from the audit:
  - "UUID-404 on /courses/fire-safety-awareness" was `/commerce/instalments/offer/{course_id}` 404-ing for courses without an instalment plan (payment-internal, signed-in only). Not a catalog bug; no change.
  - Duplicate CSRF and course-detail requests are dev-only React StrictMode double-invoke in `providers.tsx`. Production fires once. StrictMode was NOT disabled.
  - Discovery API latency is network-bound (local → Neon RTT), not code-shaped; no code change.
  - Header/nav breakpoints: desktop at `lg` (≥1024px), hamburger below — no intermediate gap.
- Verification: `python manage.py test apps.catalog.tests.test_discovery_seed core.tests.test_api_contract apps.catalog.tests --keepdb --noinput` → exit 0. `ruff check` clean for every touched file. `/api/v1/catalog/stats` is covered by the new contract test (unique schema, typed 200).
- Seed command (to be run by the user against a database they are allowed to write to — local Postgres or the Neon dev branch with approval; **not** production):
  ```
  python manage.py seed_discovery_demo
  ```
  Safe to re-run. Idempotent. No destructive SQL.


## Nieer branch integration (2026-11-28)

Merged `enhance_Nieer` at `397d3babc632c93a418c9833b5fb24f68f416f47` into the reviewed `main` baseline `b98fc53e05fecb2d53b6a74810e1a9cea285abaa`, which already contains Habiba (`ebaca13`) and Diaa (`1ee1f63`). The later nine Diaa commits ending at `904f46f` are outside this merge.

The incoming branch adds corporate bundles, pending employee seats and requests, live booking and terms, renewal notices, private intake requests and approval, recorded/live catalogue filters, and a short catalogue cache. Its actor switcher remains gated by both development settings and DEBUG; it is not mounted in production.

Conflict resolutions preserve the existing responsive layouts and shared header, real personal bundle prices and catalogue statistics, promotion reservations, subscription locking, and the default-disabled content-unlock gate. Company members receive the incoming corporate purchase flows and company bundle section. Regenerated the frontend API types from the combined schema without starting a server.

The query-budget regression now warms request settings consistently and invalidates catalogue results before measurement, so cached responses cannot conceal per-row queries. The studio builder loads its course together with the working version, eliminating a redundant query while retaining the existing query ceiling.

Offline Django system/model migration checks, both API contract tests, frontend lint and production build, and full backend Ruff lint/format checks passed. No application dependency changes were needed.

A read-only check found all nine incoming migrations already recorded on the shared development database: corporate 0021-0027 and engagement 0010-0011. No shared development migration or seed was run during this integration. This check does not establish the production migration state. Database regressions run against a temporary local PostgreSQL 18 database with RLS enforced for lms_app and external integrations disabled.

The final selected database regression suite passed all 148 commerce, studio, HCM, live-access, corporate and query-budget tests. The focused query-budget rerun also passed after its cache measurement and studio lookup fixes. The temporary local test container and data volume are removed after verification; the existing Redis service remains available.


## Reusable deployment command (2026-11-29)

Added `tools/deploy/learnhub.py`, isolated deployment tests and its operating guide.
The fixed server entry point is `/root/deploy-learnhub.sh`; it fetches the latest
main commit and requires successful backend/frontend/secrets checks for that exact
commit. It prepares builds before stopping services, installs changed dependencies
separately, preserves existing scheduler/environment/assets/dependencies and rolls
back failed publication checks. Pending migrations stop deployment for review;
there is no automatic migration, seed or database-test execution.

The updater and its independent Python environment were installed on the existing
LearnHub server. All nine isolated deployment tests passed on Linux, including
publication/rollback and concurrent environment-change protection. The latest main
readiness run passed CI verification, the read-only database check, dependency
validation, production configuration, frontend lint and the production build. This
work prepared the entry point without publishing a new application release. The
verified server layout and repeatable command are recorded in `docs/DEPLOY.md`.

Current scenario policy retains the existing shared development database and Stripe
test mode, uses production Django settings and disables outbound mail with console
mode as explicitly requested. No other site or global web-server configuration was
changed.


## Deployment executed (2026-11-29)

Executed the fixed deployment command at Khaled's request. The server now runs main
commit `18831979f141de3d3ea331f89f6d18d38ad1a981`. The private rollback release is
`/var/backups/learnhub/20261129T094344Z-be505d84`. All three LearnHub services started
with production settings and console mail; the initial weak session key was rotated.
No migration or seed was run. Stripe remains in test mode.

Independent external HTTP verification passed for the home, login, learner and
business routes, health and readiness, and all referenced JavaScript/CSS assets.
HTTP redirects to HTTPS. Development actor switching and API docs return 404.
Learner purchase/playback and company purchase/seat-allocation scenarios remain the
next interactive checks; these have not yet been exercised on the deployed site.


## Shared deployment source and team guide (2026-11-29)

Published the reusable updater source, its shell entry point, isolated tests and
team guide under `tools/deploy/`. The deployment runbook now names the verified
server paths and the same SSH command for every main deployment. Repository access
and server SSH access remain separate; no credentials or environment backups are
included. The backend CI job now checks updater lint/format, runs all nine isolated
tests on Linux, and checks the shell entry point syntax.


## Category archive (2026-12-01)

Course management > Categories now has an Archive action per category and a
separate Category archive page at `/console/categories/archive`. Archiving removes
the home card and the category from course category choices without changing its
courses, publication status or learner access. Restore retains the previous
visibility and appends the category to its current sibling group. Subcategories
must be archived before their parent and restored after it.

The archive offers deletion only when no courses (including removed courses) or
remaining subcategories reference the category. It requires a typed confirmation,
records a deletion timestamp and retains the database row for history. All archive,
restore and delete writes require platform staff and produce audit records.

Migration `catalog.0012_category_archived_at_category_deleted_at` adds two nullable
timestamps only; it does not archive, remove or rewrite any existing categories.
The generated API schema includes the archive metadata and typed mutation routes.
All 23 focused category, console-course and API-contract tests passed against
isolated local PostgreSQL. Frontend lint and production type-check/build passed
with existing repository warnings.

## Apprentice content integration (2026-12-01)

LMS is a read-only source. Source PRs 886/887/891/893 are merged and deployed as
1245b3c6 (workflow 46719005374, login-api:32 healthy 3/3). No source models, tables,
migrations, student accounts or learner writes. The actual deployed HTTPS contract,
scope rejection and PDF range bytes pass. Independent read-only SQL uses its own
JSON adapter context so Django's global text loaders cannot break content export.

Evidrise owns seven mirror/rights/history tables. Additive catalog 0014 and learning
0007/0008 migrations are applied to its verified separate database; learner tables
FORCE RLS. Deployed import from the VPS: four hidden materials, two content versions,
7 requests/1,058,499 bytes; repeat 2 requests/1,138 bytes and zero new versions/content.
Scheduled read sync is enabled. No new users, real grants, sales or publications.

Console LMS content manages preview, display fields, explicit catalogue mappings,
approval/hide/archive/restore and existing-learner grant/revoke. Rights pin a local
content version. All progress and native quiz attempts/results stay local. Full
ordinary enrolments can bind one approved Recorded delivery. Staff sync is audited;
static sync precedes dynamic detail routes so staff guards run on every method.

The real Recorded curriculum has 18 chapters/90 activities, 18 quizzes/180 single-choice
questions. Local synthetic learner acceptance passes real PDF rendering, YouTube,
native grading, all 90 activity DTOs/completions and all 18 quizzes at 100%. All 18 primary
PDFs return actual PDF bytes. Desktop/mobile/dark browser checks pass with no app
exceptions, 5xx or overflow. Test records are local only, without certificates/OTJ.

Player hardening selects one media resource at a time, shows it before long text,
deduplicates source summaries and preserves notes up to 20,000 characters. Public pinned YouTube needs no
LMS request; private grants are briefly cached/coalesced with rights rechecked before
and after access. Unrelated snapshots are deferred on library/admin-list reads.

Validation: 30 source tests, 47 focused destination regressions, query-growth and release
migration-state checks PASS; frontend types/lint/build PASS with existing bundle/GSAP
warnings. The full 683 tests are NOT GREEN: 10 failures, 73 errors, 1 skip versus the recorded
652-test baseline with 8 failures, 73 errors and 1 skip. No new errors; three added non-staff sync subtests
failed due route ordering, were fixed and pass in the focused all-console guard.
One older pricing failure did not recur; remaining failures/errors match baseline.
Both catalogue query assertions use 11 queries against an old budget of 8. Do not claim
the full suite passes. Evidence, source/runtime identifiers and scope are recorded
in docs/lms-integration/validation-20261201.json.

Legacy/evidence/tutor review, partial/token/subscription purchases, mirrored-content
certificate completion and full commercial rollout, Live/Mix and automated Programme/category placement
remain incomplete. Readiness blocks unsupported content. Source service credential
expires 8 December 2026 at 19:03 Cairo and needs operational renewal; learner rights have no
new default expiry. Local branches and stopped Bunny work remain preserved/excluded.


Bound enrolments now return their authorised LmsAccess ID from the existing typed
player API. The old course URL redirects to the pinned local material before any
legacy lecture is fetched. Bound enrolments cannot fetch/complete legacy lectures,
so that route cannot award an unrelated old-course completion. Revoked local rights
return 403 without a legacy fallback; another learner receives 404. HTTP checks,
constant-query growth and the desktop/mobile browser redirect pass. Existing
unbound enrolments retain their player. No migration or source change is required.
Certificate/OTJ issuance for mirrored curricula remains excluded pending its own
completion policy and acceptance, without changing independent staff grants.

Production receipt: PR 33 is merged, main CI 46729063674 succeeds, and release
874df58e is deployed. Post-deployment read-only checks pass: healthy services, RLS,
all migrations, four hidden materials/two versions, no real grants or learner attempts,
and scheduled sync without errors. See docs/lms-integration/PRODUCTION-20261201.json.


Final readiness review also rejects private/unrecognised native quiz images until
question/pair asset grants exist. Attempt creation and safe question output repeat
that gate for older approved snapshots. Known public quiz images still render;
non-HTTPS or credential-bearing media references fail readiness. The actual pilot
remains ready and all 29 final mirror/native tests pass. No source or schema change.


A final timed-out native attempt is committed before a refused retake is raised.
Previously the attempt-limit error could roll back the saved timeout result.
Both allowed-retake and exhausted-limit regressions pass, along with all 30 final
mirror/native tests and lint/format. No source, schema or API-contract changes.


Live production check caught a scheduled ECS handover: login-api scales to zero
at night while night-api serves the same target groups. The latter lacked the five
export references and returned export_disabled/503. Only those existing pinned
references were added to night-api:11. Its image, roles, business settings, routing,
desired counts and scaling policies were preserved. The night rollout and full HTTPS
contract/media boundaries pass. Automatic beat sync recovered its expired checkpoint
with 3 requests/3,448 bytes and no duplicate content; the error cleared. Future source
CI already restarts current service task definitions, preserving both variants.

The verified app release is PR35/457f4017, main CI46732397525. Production services,
separate DB/RLS, all migrations, four hidden materials/two versions and no real grants
or attempts pass. Publication additionally permits only supported Recorded materials;
Live/Mix/Review remain blocked until their workflows exist, including for complete
static content. Focused publication positive/negative and archive/edit checks pass.
See docs/lms-integration/SOURCE-NIGHT-20261201.json and PRODUCTION-20261201.json.


## 2026-12-02 — Authoritative LMS catalogue and learner flow

Supersedes the pilot mirror architecture at the user's explicit request. The deployed source v2 read-only adapter discovers all 399 source records (272 active, 36 legacy) and serves outlines/activities/media on demand. Evidrise stores descriptors and marketing/mappings/prices/local learner history, with no second persisted curriculum. Source PRs897/899 and41 source contract tests passed; deployed HTTPS validated PDF206, access boundaries and248-byte unchanged discovery. No source business database or learner writes.

Initial editable catalogue/programme/category associations use explicit source identity and reference matches; actual missing products/programmes start hidden. Staff can edit/unlink, choose price and home placement, preview source activities, publish/hide and keep student rights. A local commercial release contains no lessons. Orders reserve source identity and access terms before payment, and fulfilment creates one local source right; remapping during payment does not substitute content. Background refresh is coalesced. Offline marketing editing and unused-pilot retirement protect learner/order history.

Validation:91 focused integration/commerce/subscription/API/RLS/query tests passed, plus3 source-authoring/legacy guards. Real browser acceptance used synthetic actors only in verified local Postgres: admin edit/price/publication, featured home, free checkout, My learning, real source PDF,10-question native quiz100%, cross-student404, desktop/mobile/dark. Mobile content sizing and a home-page skeleton nesting error were corrected. TypeScript/lint/production build passed. Earlier full-suite baseline failures remain documented; this is not a whole-suite green claim.

Additive migrations: catalog0015_lms_catalogue_mapping; commerce0014_lms_order_binding; learning0009_lms_entitlement_scope. Production application/deployment receipts are recorded separately after the pinned green release. Live/Mix, evidence/review, partial purchase and certificate/OTJ acceptance remain explicit unfinished kit work, blocked by readiness. Stopped Bunny changes and all private tooling/profiles/env files are excluded.


### LMS delivery references — 2 December2026

Source delivery/recording GET adapters are merged/deployed in PRs902/903 (eef99f6), CI/CD46771896067 success;49 source tests and actual HTTPS/S3 range206/occurrence404 pass. No source models, migrations, learner or calendar writes.

The destination delivery release adds scoped Live/Mix/Recorded schedules, existing source recordings, short-lived renewable playback, local bounded watch coverage, paid group/date/mode snapshots and audited same-group date review. Source Windows timezone aliases preserve DST/local-date boundaries. Recorded never exposes live joining and replay never fabricates attendance. Existing native drafts are protected against a second source curriculum. Additive learning0010 stores one recording-duration integer. Real local recording browser acceptance passes playback heartbeat, other-student404, desktop/mobile/dark and no overflow/exceptions/API5xx. Final focused test and deployment receipts are linked in the integration handoff; whole-suite baseline failures and remaining formal evidence/review/OTJ/partial-sale workflows remain explicit.


### Authoritative LMS current boundary:2 December2026

See [current integration roadmap](lms-integration/ROADMAP.md). Delivery PR38, monthly work39, reflection40, attendance41 and Required-time/destination certificates42 are deployed, through learning0013. Older pilot and pending statements above are dated history. Explicit Source-ID token/stage purchases now pass the actual Source browser journey; final regression and destination-only rollout are pending. Source remains read-only and no second curriculum is persisted. Official Source student OTJ/qualification awards are not fabricated. Existing native fixed-instalment provider collection is not claimed complete.

PR43/main 3be7ba4c240c27024749e5ccdfbff273dcde1b75 is deployed. Explicit Source-ID token/stage rights, preserved histories/full cash-token upgrades, refunds/expiry/subscriptions and all protected reads have93 focused tests plus actual Source browser acceptance. catalog0016/commerce0015/learning0014 are applied; backup and unchanged previous data signatures verified.11 learner FORCE RLS tables, all services active and production/local/source checks PASS. See docs/lms-integration/SCOPED-SALES-PRODUCTION-20261202.json. No Source writes or production synthetic records.


### Direct test workspace entry:2 December2026

At the owner's explicit request, the test installation can skip private-link activation with LEARNHUB_WORKSPACE_PREVIEW_PUBLIC=1. Existing nine allowlisted roles still use normal sessions, CSRF, role permissions and RLS. Direct console/studio/business/personal links select an appropriate demo role and the Workspace menu remains available. Private mode and ordinary login can be restored with their existing environment toggles. No Source changes, database migration or course/publication/payment mutation. The paused full-page LMS editor is excluded from this release. Deployed in PR45/main b081b23a2057f9fb00c250704848402e2e39b96f.16 focused workspace tests,7 frontend logic checks,14 deployer tests (2 platform skips), clean exact-release checks and production/local API/browser acceptance PASS. All nine roles are available without an activation key; a fresh browser opens the admin link directly and can switch to a non-staff learner. See docs/lms-integration/WORKSPACE-DIRECT-PRODUCTION-20261202.json.


### Course interior UI from Lovable - 4 December 2026

Local implementation of the supplied Lovable reference for learner course interiors and
admin course-content review. Shared activity icons, metadata, responsive outline/drawer,
progress, reading cards, audio controls, quiz presentation and previous/next navigation
use the existing UI components and theme. Weeks are labelled Sections without changing
source IDs, API payloads or stored curriculum. Native learner interiors use the same
activity styling and a left-hand outline. Admin preview, settings, resources and editing
are separate accessible tabs; failed/loading editors can be cancelled.

Course catalogue pages (including Live/Recorded/Mix), My Learning listings, pricing/display
settings and pre-existing workspace changes are preserved. Reflection, assignments,
delivery, access/payment locks, learner records, draft/version and publication checks
keep their existing backend integrations. No dependency, schema, migration or deployment.

Validation: production build/typecheck, lint, whitespace checks and seven isolated
reflection tests pass. Browser UI checks pass at 1920/1440/1280/768/390px, including
light/dark, drawers, notes/completion and quiz request payloads, locked access, admin
search/tabs/editor guard and unchanged publication restrictions. Native interior desktop,
tablet, phone and dark checks pass. Browser course data uses test-only doubles; no
admin course writes were made. Actual local admin outlines were also inspected, but the
full source-backed reflection browser fixture could not start: source_unavailable.
Screenshots and receipts: tmp/lms-integration-ui-20261204/ (ignored).

Updated local preview: http://localhost:5191 (existing isolated backend on 8018).
Automatic approval review rejected restarting the old 5173 development server with
blocked by policy; that existing process remains untouched.


### Scoped teaching-team import and release candidate - 4 December 2026

The candidate keeps the latest main as its base and ports only the instructors/co-instructors
portion of enhance_Nieer 5fb831ac: nine curated faculty records, twelve coach portraits,
their import commands, public APIs/cards/pages, home section and navigation. Other branch
changes to live delivery, payments, coaching purchases, HCM and shared routing/cache logic
are excluded. Existing InstructorProfile rows and private Azure signing are reused; no
migration or dependency change. Re-imports preserve local names, portraits, profile text,
LinkedIn links and approval decisions. Imports create no usable passwords or login email.

The same candidate includes the reviewed course-interior UI above; course listings and
their Live/Recorded/Mix behaviour remain on main. Thirteen faculty/API-contract tests,
fourteen updater tests (two platform skips), build/typecheck/lint, and local public API
browser checks at desktop/tablet/phone plus dark mode pass. Production preflight found
all three services active, private storage configured and all nine original faculty
photos returning image/200. Sixteen protected data signatures were recorded before
publication. Candidate/merged-main CI and actual deployment acceptance are recorded
separately after publication; they are not claimed by this candidate note.


### Admin course workspace and cover performance - 4 December 2026

The candidate corrects pristine-editor dirty tracking and matches the supplied Lovable
audio layout with waveform seeking, skip controls, speed buttons and volume. Ready
recordings appear inline, and office previews avoid a redundant media-grant request.
Course setup now includes level, language, outcomes and access duration. Teaching team
links approved profiles to lead/assistant/coach roles and explicit content-editing
permission; draft saves do not grant permissions or update public details. Publication
retains the existing transactional version/readiness/access guards and restores only
managed teaching-link permissions. Learners can see published teaching roles. The
owner will enter actual course data, prices, instructors and availability.

Catalogue covers use full-aspect smaller renditions, conditional immutable responses
and a warm server cache. Source-cover fallbacks use one bounded five-second request
and short-lived redirect/failure caches so unavailable thumbnails do not hold workers
through three long retries. Review reads load their related records together.

Validation: 94 focused backend tests plus one cover retry-budget test, frontend
build/typecheck/lint, Django and migration checks pass. Browser fixtures verify dirty
tracking/reversion, real audio controls, direct recordings, one document-preview
request, team draft payloads and preparation at desktop/tablet/phone (down to 320px)
and dark mode. Course fixture writes are intercepted; no production course data was
edited or published. Exact CI and deployment acceptance are recorded after rollout.

### Calmer learner and admin course interiors - 4 December 2026

Course interiors now keep the current activity, its position and its next action
prominent. Neutral activity icons and metadata, larger reading text with shorter
lines, fewer decorative backgrounds and optional notes/file tools reduce competing
information. Focus mode hides the course outline; admin focus also hides the global
sidebar and restores it on exit. Mobile course/activity management uses labelled
selectors. Publishing stays in Review & publish; structural and listing tools are
available on demand. Ready recordings remain inline.

Source quizzes show one question at a time, preserve the existing answer draft,
timer and submission contract, and provide a review step before explicit submission.
Assignments and reflections keep their existing steps and validation, showing the
current step and an optional jump selector. Routine learner note/draft saves report
inline instead of interrupting the work. Native learner supporting panels are
collapsed, with discussion/announcement deep links opening their relevant panel.
Owner-entered data, catalogue Live/Recorded/Mix pages, access, grading, permissions,
progress, pricing and publication guards are retained; no backend or schema changes.

Validation: production build/typecheck and lint pass. Browser fixtures exercise
learner notes/completion, multi-question navigation/review/submission, locked content,
admin pristine/dirty/reverted editing, media controls, inline recording, office
preview, team draft payloads, mobile selectors, reversible focus, reflection and
assignment step/save payloads, native learner and phone/tablet/desktop/dark layouts.
Production-bundle browser acceptance and exact PR/main CI precede deployment.
Live read-only acceptance and protected-state comparison are recorded after rollout.

Design references: W3C cognitive guidance on [clear page structure](https://www.w3.org/WAI/WCAG2/supplemental/patterns/o2p03-page-structure/)
and [helping users focus](https://www.w3.org/WAI/WCAG2/supplemental/objectives/o5-user-focus/).
This is a UI accessibility improvement, not a claim of a user study or certification.

### Staff-owned instructor profiles and independent placements - 4 December 2026

The default Instructors console now manages the existing instructor identities,
photos, biographies, expertise and public placement. Existing account, invitation,
permission and financial tools remain available in Accounts & permissions. Profiles
can be created without sending invitations; incomplete profiles can stay private.
Home and public-directory placement are independent of course assignment. Legacy
faculty placement remains effective until explicitly changed; no reimport/backfill
or identity recreation is needed. Photos use the validated, bounded image store.

Staff-only, audited, versioned profile writes preserve social metadata and account
approval decisions. Course visibility updates preserve existing editing rights,
revenue shares and ordering; new display assignments do not grant editing access.
Public course cards and detail prefer explicitly linked local instructors over a
Source presenter fallback, with a biography and public-profile link. Public profiles
require a public placement or a visible assignment to a publicly available course;
private-course-only assignments do not expose a teacher. Hidden photo previews are
private/no-store. Coaching cards use the same canonical profile portrait.

Validation: 54 targeted profile/faculty/LMS review and legacy instructor editing/
invitation checks plus a public contact-link safety check; production build/typecheck,
lint, Ruff and no model migrations.
A browser flow against the built frontend and real isolated local API covers image
upload/replacement, create/edit, readiness, unsaved protection, separate home/directory
choices and course assignment, and the shared public profile/course biography and
portrait at 1440/768/390/320px plus dark mode. No production course/profile edits were
made. Exact PR/main checks, live read-only acceptance and protected-state comparison
are recorded after rollout.

Known baseline: the old Studio submission expectation in
core.tests.test_console_people.ConsolePeopleTest.test_instructors_permissions_enforced_and_suspension
fails identically at base 7ecf883 and this change (KeyError: status at version submit).
No Studio submission/publication rules are changed by this work.

### Optional course prices and distinct coach roles - 5 December 2026

The LMS course Pricing tab accepts a manual course amount and primary currency.
Fixed prices in other enabled currencies, country-specific prices, and a limited
percentage offer are optional and default off. Offers can end by date, total
discounted purchases, or both; the first limit reached restores ordinary pricing.
Dates are entered in the browser timezone and stored with UTC offsets. Country
prices apply only in the matching country/currency and respect the regional master
switch. Global Pricing manages enabled currencies and exchange rates.

Draft saves never change checkout prices. Publication uses a course-owned tier and
the existing FX, regional, campaign and checkout engines. Shared tiers, other
courses and unrelated/expanded global promotions are preserved. Existing exact
currency overrides, stable converted prices and inherited regional rules are
reviewed explicitly. Removing an override restores FX pricing. Purchase-limited
offers reserve capacity for pending checkouts, preserve prior redemptions during
edits/publication, and release reservations on expiry. Configuration fingerprints
detect competing price edits while ordinary purchases do not stale the draft.
Existing purchases, access, token prices and activity/stage logic remain intact.

The teaching team has separate Add coach and Add assistant instructor controls;
new entries receive the selected role and no content editing permission. Existing
roles require an explicit edit. Public navigation says Coaches on the existing URL.

Validation: 49 isolated PostgreSQL review/pricing/promotions/checkout tests pass,
including zero/two/three-decimal currencies, regional precedence and master switch,
timed/count-only offers, atomic reservation capacity, stale configuration and legacy
reviews/teaching roles and pre-upgrade draft compatibility. Existing saved reviews
remain usable when only the fingerprint format changed. Build/typecheck, lint, Ruff and Django checks pass; no model
migrations or dependencies changed. A built-frontend browser flow uses the real
isolated local API for save/reload, exact amounts, Cairo/UTC dates and distinct team
roles at 1440/768/390/320px and dark mode with no browser errors. Rollout applies
no production prices, offers, settings, publication or purchases. Exact CI and
runtime files, read-only live UI and 26 protected data signatures follow deployment.

### Study-time token allocation and manual course stages - 5 December 2026

LMS Pricing now previews an administrator-entered token budget distributed by
study time, with an exact integer total and a one-token minimum per visible
activity. Reviewed minutes take priority over source durations; reading/quiz/type
fallbacks are labelled estimates and remain editable. Preview is staff-only,
read-only and version/source guarded. Only explicit Apply changes the in-memory
draft; Save/Publish retain the existing atomic offer and entitlement logic. Cancel
drops tentative estimates, and closed/large sections avoid rendering every editor.

Content stages select individual activities across any sections, with editing,
ordering, search and selected-content review. Separate token sales are optional;
an unpriced stage stays inactive. A positive price is required before enabling
sales. Published stage ordering is stable. Stage instalments are available inside
the LMS workspace and can import published, complete, non-overlapping stages into
the existing fixed monthly ledger. The administrator reviews price, dates and
release/payment mappings, then saves a new immutable plan version. Existing learner
plans and purchased stage rights remain unchanged. Hidden/removed source activities
are excluded consistently from new instalment mappings. Automatic payment collection
remains unconnected; this change configures stages and plans without charging.

Publication checks use the saved draft's presentation/teaching requirements and
provide a direct Choose a coach action. A required Coach cannot be replaced by an
assistant instructor; optional coaching does not block publication. Profile roles
and real assignment coaching-availability requirements are preserved.

Validation: 59 isolated PostgreSQL/math tests pass for exact allocation, estimates,
read-only/stale/permission guards, cross-section stages, unpriced inactive stages,
teaching readiness, instalment versions and existing token/scoped purchase rights.
Build/typecheck, lint, Ruff, Django checks and no migrations pass. The production
frontend bundle with the real isolated local API covers preview/cancel/recalculate,
apply/save, create/edit/reorder, required Coach resolution and local publication,
then imports stages and saves a disabled instalment plan without a provider call.
Desktop/tablet/390/320px and dark mode pass with no browser errors. No production
course, price, teaching, financial or learner data is changed by rollout. Exact CI,
runtime file checks, live read-only acceptance and 32 protected signatures follow.

## LMS source defaults and optional coaching ? local implementation, 5 December 2026

Available LMS-authored title, cover, lecturer, descriptions, outcomes, delivery group
and explicit sale price now seed an unpublished review draft. A unique approved
profile matching the source lecturer/coach is linked in the draft only; ambiguous
or absent profiles require review. Missing authored information is not invented,
and programme qualification level is kept separate from experience level.
Existing saved drafts and published presentation are preserved. Staff can review
source suggestions and select individual fields to replace. Importing a coach
preserves current assistant instructors, including unsaved selections.

Teaching team separates course coaching inclusion, coach visibility and editing
permission. Pricing supports an optional positive coaching charge in the primary
currency, with a base + coaching = total preview. The single published course
price includes this amount exactly once; turning coaching off clears the charge.
Explicit currency/country overrides remain final inclusive totals, and token prices
remain separately configured. Draft saves do not create prices or teaching links.

Source LMS_v2 has an additive, read-only catalogue extension for the module/group
coach and selected authored description/outcome fields. It excludes staff contacts,
private notes and learner data. No schema migration or source business write is
required. This source extension is local and still requires publication approval
under E:/LMS_v2/AGENTS.md, section 2, before live coach/details can arrive.

Validation: LearnHub isolated PostgreSQL suite 74 PASS; the final defaults suite
8 PASS (including one new source-price/unlinked-coach case); final compact,
staff-only defaults endpoint regression 1 PASS. Source hermetic export suites
24 PASS. Build/typecheck, lint (existing warnings), Ruff, diff checks and no-pending-
migration check PASS. Built frontend with the real isolated local API passed
source defaults, assistant preservation, selective import/cancel, reload, hidden
coach, optional surcharge, local publish and removal of surcharge at 1440, 768,
390 and 320px plus dark mode; no browser errors. A bounded Source SQL read verified
module/group coach fallback with read-only transactions and no Source app startup.
Teams checks NOT REQUIRED (no Teams file/meeting behavior changed); live Teams NOT
RUN. No production course, pricing, learner or teaching data was changed.

Local LearnHub changes were copied into E:/learn_hub with per-file baseline checks,
backups and the Git index/unrelated work preserved. No commit/push/merge/deploy for
this implementation has been performed. Validation receipts and screenshots are
in tmp/lms-default-drafts-20261205; runtime credentials/fixtures stay untracked.


## Course settings and optional Coach purchase ? local implementation, 5 December 2026

Course setup supports days, calendar months and calendar years, plus Lifetime.
The chosen unit/count is saved in the reviewed setup; the existing access_days
field remains compatible with native editors. New Source cash receipts pin the
period and derive expiry at payment; existing enrollment expiry is not rewritten.
Token full-course grants, package fulfillment and Source instalment access use
the calendar helper while retaining existing purchased expiry instants/scopes.

Category and Programme selectors create shared records in inline dialogs, then
select the new ID for the current draft. Programmes start as drafts and retain
normal publication rules; Standalone course remains available. All programme
selector pages are read, including beyond the first 100 records. Shared category
and programme services normalize names and lock each canonical name within the
write transaction; duplicate create/rename requests are rejected. Catalogue/Home
cache invalidation is retained. Course-mapping search starts with the course title;
search edits do not change the title or selected mapping.

Coach is the support role alongside the main instructor. Legacy co_instructor
values remain accepted and are normalized when reviewed; public labels say Coach.
Source defaults prefer a unique approved profile matching staff email, otherwise a
unique normalized full name. The read-only LMS export adds the module tutor email
and source-assigned Coach's published work contact/coaching booking link. Admins
review the booking link and choose public visibility/editing permission separately.
A booking link is required before publishing an explicitly coached course.

Cash shoppers choose Course only or Course + Coach. Server pricing, promotions,
explicit currency/country totals, cart persistence and both embedded/hosted
checkout agree. A paid receipt pins the selected coaching entitlement. My Learning
releases booking links only to the receipt owner with active course access. Existing
learners can buy a separate coaching upgrade at the configured extra charge (or
add it free when no extra charge is configured). The upgrade reuses signed-payment
fulfillment and refund handling, never re-enrolls, extends expiry or resets progress;
refunding an upgrade removes coaching without revoking course access. Pending
upgrade checkouts are resumed to avoid duplicate charges. Booking opens the existing
college/Microsoft booking page; no meeting or Graph synchronization is created here.
Token/instalment content purchases explain that coaching can be added separately.

Validation: broad 111-case regression run passed 109, with two older coached-course
fixtures then updated to supply the booking link now required by this feature.
Final acceptance 18 PASS covers settings, duplicate concurrency, expiry/history,
prices/currencies/promotions, payment verification, repeated settlement, upgrades
and refunds. Final source-identity 7 PASS; hermetic Source export 25 PASS.
Additional stale cash-tier/promotion guards 2 PASS prevent a native price change
from silently making paid coaching free; affected sales require review instead.
Build/typecheck, lint (existing warnings), Ruff and scoped migration check PASS.
Built browser/real isolated API acceptance passes at 1440/768/390/320px and dark:
inline create/duplicate error/save/reload, search isolation, source coaching contact,
local reviewed publish, both purchase choices, separate upgrade and gated booking.
Payments were simulated at the provider boundary; no real charge, refund, booking,
Teams/Graph operation or production business-data change occurred. Teams suites
NOT REQUIRED (no trigger-list file edited); live Teams NOT RUN.

One nullable CartItem field is in commerce.0016_cart_coaching_choice, applied only
in the verified local workspace_review database. The current root branch also has
pre-existing catalog migration drift for Bunny models: catalog/models.py is unchanged
from HEAD and no unrelated Bunny migration was generated or included. The global
migration check therefore remains outstanding for that existing branch difference;
verify the reviewed main release state before deployment. Local .env and Git index
are preserved. Nothing from this implementation was committed, pushed, merged or
deployed. Source publication still follows LMS_v2/AGENTS.md section 2.
Evidence: tmp/course-access-coach-20261205/validation.json and ui-result.json;
runtime cookies/fixtures stay untracked. Earlier source-default implementation and
its validation remain in the previous section and task directory.

## Combined release preparation ? 5 December 2026

Source defaults, course access periods, inline category/programme creation and optional Coach packages/upgrade are collected from the validated local work on a clean main baseline. The tokens-first proposal and research are included for review and teammate handoff; the new pricing model is not implemented in this release. Unrelated Bunny collection WIP and another active Source LMS calendar-week session are excluded pending completion. Final release checks and deployment receipt follow.

## Combined Learning Hub release validation ? 5 December 2026

PR #62 combines the completed course setup/defaults and optional Coach purchase
work with the researched tokens-first proposal and teammate handoff. Final new
feature tests: 20 PASS. Shared regressions: 206 executed, 183 PASS and 23 errors
reproduced identically on unchanged main (20 native fixture/publication errors,
three missing fakeredis test prerequisites); no new errors among these cases. A
separate native publication failure also reproduces on unchanged main. No passing
full-suite claim is made. Build/typecheck, lint, Ruff, formatting and global
migration check PASS. Updater checks: 12 PASS, two platform skips; home recovery:
7 PASS. Isolated built-UI flows at 1440/768/390/320px and dark PASS, no real payment
or booking. Production database target/full backup/restore manifest verified for
the sole nullable CartItem.include_coaching migration. Source LMS changes and
tokens-first implementation remain outside this release. Validation artifact:
docs/lms-integration/COURSE-SETUP-RELEASE-VALIDATION-20261205.json. Final main,
deployment, runtime hashes and protected-data results are recorded in PR #62 and
the private/local deployment receipt.
