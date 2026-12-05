# Existing system audit for a tokens-first LMS plan

Read-only source audit of the current `E:/learn_hub` working tree, 5 December 2026. This is evidence for a proposed plan requiring user approval. It is not an implementation, deployment audit, security certification, or test result. The working tree includes prior local changes; source code observed here may not be deployed. No application, database, provider API, environment file, or test suite was opened or executed.

## What exists already, and where are the pages?

**Takeaway:** Reuse the existing token console, personal wallet, and Source LMS offer/access services. The requested global activity-unit price table and company token budgets are still new capabilities.

### Cited findings

| Route | Existing source behavior | Evidence |
| --- | --- | --- |
| `/console/token-pricing` | Tabs: **Token value**, **Packs**, **Course pricing**, **Top-up limits**, **Bonus campaigns**, **Audit**. Default tab is Token value. | [TokenPricingPage.tsx:44](../../frontend/src/pages/console/b2c/TokenPricingPage.tsx#L44), [router.tsx:409](../../frontend/src/app/router.tsx#L409) |
| `/console/pricing` | Existing money/cash pricing administration, separate from token console. | [router.tsx:393](../../frontend/src/app/router.tsx#L393) |
| `/console/wallets` | Staff view/adjust personal user wallets and inspect ledger. | [router.tsx:410](../../frontend/src/app/router.tsx#L410), [wallet.py:1](../../backend/apps/platform/console/wallet.py#L1) |
| `/wallet`, `/wallet/buy`, `/wallet/result` | Learner token balance and funding flows. | [router.tsx:286](../../frontend/src/app/router.tsx#L286) |
| `/business/purchases-and-seats`, `/business/purchases`, `/business/seats` | Existing corporate purchases, seat inventory, assignment and employees; not a corporate credit wallet. | [routes.tsx:39](../../frontend/src/features/corporate/routes.tsx#L39) |
| `/business/people`, `/business/invites`, `/business/library`, `/business/billing` | Existing company membership, invitations, course library and billing surfaces. | [router.tsx:318](../../frontend/src/app/router.tsx#L318) |
| `/console/corporate/seat-requests` | Staff approval of company seat requests. | [routes.tsx:55](../../frontend/src/features/corporate/routes.tsx#L55) |

The token console API already exposes course/lecture/material token prices, distributions, packs, rates, top-up policies, bonus campaigns and audit: [token_pricing.py:359](../../backend/apps/platform/console/token_pricing.py#L359), [token_pricing.py:473](../../backend/apps/platform/console/token_pricing.py#L473), [token_pricing.py:649](../../backend/apps/platform/console/token_pricing.py#L649), [token_pricing.py:729](../../backend/apps/platform/console/token_pricing.py#L729).

### Inferences and gaps

- Extend **Token pricing** with a clearly named **Activity rules** tab, rather than introducing a second unrelated token price page. A rule needs type, billable unit, token amount per unit, rounding, effective version/date, manual override policy and audit reason.
- Searches did not identify a `TokenRule`/unit-price rules model or company/organization token wallet, grant, allocation or budget model. This is a source-search finding, not proof about unseen external systems or production data.
- Do not confuse **CourseTokenAllocation** with unit pricing: the former divides a predetermined budget among activities; it does not calculate the budget from a global tariff.

## Does the current price authority match the new business decision?

**Takeaway:** No. Existing cash-derived token pricing must be migrated deliberately; changing only the UI would leave checkout using a conflicting price.

### Cited findings

- `course_token_price()` currently prioritizes `cash_price_tier.gbp_minor × current TokenRate`, and reads stored `full_course_token_price` only without a cash tier: [conversion.py:85](../../backend/apps/commerce/conversion.py#L85).
- The pricing service describes stored full-course token price as a legacy override, requires an explicit override and audit reason, and rejects a manual full-course price below the sum of native lecture token prices: [pricing_service.py:74](../../backend/apps/commerce/pricing_service.py#L74), [pricing_service.py:112](../../backend/apps/commerce/pricing_service.py#L112).
- The console has a cash-equivalent “fair price”, a 20% cheaper suggestion and a hard ceiling at twice that cash price: [TokenPricingPage.tsx:108](../../frontend/src/pages/console/b2c/TokenPricingPage.tsx#L108), [TokenPricingPage.tsx:208](../../frontend/src/pages/console/b2c/TokenPricingPage.tsx#L208).
- `TokenRate` is already time-versioned and uses GBP minor units as its base: [models.py:664](../../backend/apps/commerce/models.py#L664). Token packs already refer to a money price tier: [models.py:641](../../backend/apps/commerce/models.py#L641).

### Inferences and gaps

The new model should have two distinct authorities:

1. **Money → purchased tokens:** monetary pack/top-up price, exchange rate and tax/payment handling; the purchased grant pins its funding economics.
2. **Tokens → learning access:** versioned activity tariffs and derived section/course offers. These token prices should not change automatically when the GBP/USD exchange or money-per-token price changes.

A published activity-price snapshot should include the rule version, metric version/fingerprint, unit count, rounded token price, and resulting access. Course/section discounts need a supported policy, replacing the current floor where applicable. Existing cash receipts, token grants/spends, entitlements, refunds and instructor earnings must remain historically valid; do not rewrite purchases when changing future pricing.

## Are document/media metrics ready for per-unit billing?

**Takeaway:** Some useful metrics exist, but there is no verified complete billable-metrics contract for every LMS item. Estimation currently helps distribute tokens; it is not an accurate page/minute meter.

### Cited findings

| Content | Observed local metrics | What cannot be assumed |
| --- | --- | --- |
| Native video/media | `MediaAsset.duration_sec`; media integration fills duration from provider video `length`; Bunny collection sync also stores duration. | Every Source LMS video/audio automatically has measured duration. [media.py:52](../../backend/apps/catalog/media.py#L52), [bunny_collections.py:112](../../backend/apps/catalog/bunny_collections.py#L112) |
| Source video/audio | Review reads `settings.durationSeconds` or `durationMinutes`, then returns `duration_seconds`. | The source always supplies these fields or that they are provider-measured. [lms_review.py:62](../../backend/apps/catalog/lms_review.py#L62), [lms_review.py:321](../../backend/apps/catalog/lms_review.py#L321) |
| Quiz | `quiz_summary.question_count`; allocator can estimate two study minutes per question. | Question count is an agreed billable unit rather than just study-time estimation. [lms_token_allocation.py:39](../../backend/apps/catalog/lms_token_allocation.py#L39) |
| Reading/article | Word-count study estimate from `readingContent`, 180 words/minute. | It measures PDF pages or actual study time. [lms_token_allocation.py:35](../../backend/apps/catalog/lms_token_allocation.py#L35) |
| PDF, PPT/PPTX, Word | Linked document assets can be fetched and converted/cached for PDF preview. `prepare()` returns preview URL and expiry. | Persisted, reliable `page_count`/`slide_count`, billing provenance, OCR metrics, or original PPT slide count. [lms_documents.py:229](../../backend/apps/catalog/lms_documents.py#L229), [lms_documents.py:247](../../backend/apps/catalog/lms_documents.py#L247) |
| Live sessions, recording placeholders, assignment, reflection, external link, download | Known Source activity kinds and fallback study-time suggestions. | A fixed fallback is a measured duration, or every download has the same file type. [lms_token_allocation.py:10](../../backend/apps/catalog/lms_token_allocation.py#L10) |

`study_time()` marks reviewed, duration, reading, questions or estimate bases. Defaults include video 20m, podcast 15m, powerpoint 15m, live/recording/assignment 60m and reflection 15m. These are explicitly suggestions. `allocate()` accepts **total tokens first**, excludes hidden/removed items, gives each visible activity at least one token, and uses deterministic remainder allocation so shares exactly sum to that total: [lms_token_allocation.py:27](../../backend/apps/catalog/lms_token_allocation.py#L27), [lms_token_allocation.py:46](../../backend/apps/catalog/lms_token_allocation.py#L46).

### Inferences and gaps

- Build a durable extraction/measurement layer before charging by page/minute. Store source component/asset identity, file revision/fingerprint, original format, metric value/unit, extraction method/version, status, timestamp, and explicit staff override with reason.
- PDF is often an asset format inside reading/download/powerpoint, not necessarily its own Source component type. Define one billing classification per activity and avoid charging parent type plus attached PDF twice.
- Count original PPT slides separately from PDF preview pages; PDF conversion/print settings can change the page count. OCR text is not a substitute for physical page count.
- Unknown duration/page count should produce **Needs review** and prevent automatic pricing/publication unless staff explicitly approves an estimate or fixed-price fallback. Never silently treat missing metrics as zero/free.
- Agree whether a started 61-second video costs two started minutes or 61/60 proportional units rounded only after multiplication; whether cover/blank pages count; whether live sessions charge per booking or duration; whether quiz charges per attempt or grants reusable access. These are pricing decisions, not extraction facts.
- Provider API availability has not been tested here. Only fields actually read/stored in this local source are evidence.

## Does the wallet support correct debiting and access today?

**Takeaway:** Personal prepaid wallet and immutable-purchase foundations exist. Explicit Source LMS offer purchases are wired; universal automatic pay-as-you-go on activity start is not.

### Cited findings

- Grants belong to `user`, record original and remaining tokens, historical GBP unit cost and optional expiry; spends/ledger are also user-owned, with no organization funding scope: [models.py:815](../../backend/apps/commerce/models.py#L815), [models.py:861](../../backend/apps/commerce/models.py#L861), [models.py:892](../../backend/apps/commerce/models.py#L892).
- Wallet spend is transactional, locks eligible grants, consumes expiring grants first, checks funds before mutation, writes spend/ledger, and records weighted historical unit cost/instructor earning: [wallet.py:135](../../backend/apps/commerce/wallet.py#L135).
- `ContentEntitlement` is personal by design. It has a uniqueness constraint on active `(user, scope, target_id, source)`, optional expiry and revocation; the existing company entitlement table is distinct: [platform/models.py:79](../../backend/apps/platform/models.py#L79), [platform/models.py:136](../../backend/apps/platform/models.py#L136).
- Source offer purchase locks the offer, validates expected version, published source identity/current component IDs, checks prior access, debits then creates a receipt/access binding in one transaction: [lms_token_sales.py:86](../../backend/apps/learning/lms_token_sales.py#L86).
- Source full-course unlock checks displayed expected price and approved source, then binds the same learning history: [lms_token_sales.py:52](../../backend/apps/learning/lms_token_sales.py#L52).
- Source shop has explicit token-purchase confirmation and navigates to the resulting learning access: [LmsOffers.tsx:20](../../frontend/src/pages/shop/LmsOffers.tsx#L20). Native `UnlockButton` has `TOKEN_SPENDING_READY = false`, so that UI says spending is coming soon despite server unlock capabilities: [UnlockButton.tsx:32](../../frontend/src/features/b2c/UnlockButton.tsx#L32).
- Locked Source activities link to access offers rather than debit automatically on selection: [LmsLearningPage.tsx:207](../../frontend/src/pages/learn/LmsLearningPage.tsx#L207).
- Changes to already-sold Source offer selection create a new offer and preserve the previous purchased selection: [lms_offers.py:80](../../backend/apps/catalog/lms_offers.py#L80).

### Inferences and gaps

- Do not claim the whole current product meters activity starts or is already tokens-only. Native and Source LMS are different purchase pathways and must converge on one price/access contract.
- Exact-once needs an atomic `start/unlock` operation keyed by learner, funding scope, access target and purchase/idempotency key. Repeated clicks, tabs, retries and client timeouts must return existing rights without a second debit. Wallet row locks protect balance; they do not alone prove target-level idempotence.
- Charge at an explicit start/confirm action or an explicitly enabled auto-unlock preference, never on listing, prefetch, hover or ordinary GET. Access/content validation must precede the transaction. Define whether a transient content-load failure is retried against the same entitlement or refunded; do not make every page reload a new charge.
- Current Source offer check avoids charging when **all** selected IDs are already owned. It does not deduct previously paid activity prices from a **partially overlapping** bundle: [lms_token_sales.py:124](../../backend/apps/learning/lms_token_sales.py#L124). Introduce explicit upgrade credit/remaining-price policy before advertising no double payment between PAYG, section and whole course.
- Historical pricing/rights must be pinned. Existing sold offer scope and receipt versioning are useful foundations. Publishing newly added activities should not silently add/remove paid scope without a defined upgrade policy.
- Credit-lot expiry and content-access expiry are different concepts. Existing wallet permits optional grant expiry; existing entitlements pin purchased access. Preserve the duration bought by current learners.

## How much B2B can be reused?

**Takeaway:** Company paid seats, email-based assignment, invitations and lifecycle controls exist. Company treasury tokens and per-seat budgets do not appear implemented. New credit-funded seats must not accidentally receive existing full paid-course access.

### Cited findings

- Allocation locks paid seat stock, counts pending email holds, validates active company membership, creates a seat allocation, then calls `enrol(source='organization')` and `apply_paid_access()`: [services.py:21](../../backend/apps/corporate/services.py#L21), [services.py:58](../../backend/apps/corporate/services.py#L58).
- Existing corporate programme logic distinguishes paid-in-full and instalment access; full paid access has no end date, while paid instalments cover their purchased periods. Legacy full purchases retain existing access: [programme.py:1](../../backend/apps/corporate/programme.py#L1), [programme.py:157](../../backend/apps/corporate/programme.py#L157).
- Release and reassignment already exist with allocation history: [services.py:97](../../backend/apps/corporate/services.py#L97), [services.py:140](../../backend/apps/corporate/services.py#L140).
- Pending distribution accepts employee email rows, validates/normalizes duplicates, reserves stock, supports approval and invitation/member fulfillment: [pending.py:1](../../backend/apps/corporate/pending.py#L1), [pending.py:60](../../backend/apps/corporate/pending.py#L60), [pending.py:93](../../backend/apps/corporate/pending.py#L93), [pending.py:301](../../backend/apps/corporate/pending.py#L301).
- Company members are intentionally denied personal checkout by `personal_only`: [commerce/services.py:66](../../backend/apps/commerce/services.py#L66). Token unlock/funding APIs use that guard: [token_api.py:160](../../backend/apps/commerce/token_api.py#L160), [token_api.py:215](../../backend/apps/commerce/token_api.py#L215).
- Corporate live-training “allowance” is existing seat entitlement, not a company credit budget: [corporate/live.py:115](../../backend/apps/corporate/live.py#L115), [live_checkout.py:65](../../backend/apps/corporate/live_checkout.py#L65). Subscription duration attribution is used for instructor revenue, not company token allocation: [platform/models.py:185](../../backend/apps/platform/models.py#L185).

### Inferences and gaps

- Add an explicit **organization-funded token access mode**. Do not implement this by removing `personal_only` or pouring company credits into each personal wallet.
- Recommended first company mode: company treasury with separately reserved per-seat/email allocations. Assignment reserves a token budget; actual activity unlock consumes it. Company available + reserved + consumed must reconcile. Managers can reclaim only the unspent reservation, with an audit event.
- Email assignment must resolve through verified membership; an arbitrary email string must not be enough to spend company funds. Invitation cancellation/expiry, duplicates, case/whitespace, people leaving, seat reassignment and budget replacement need transactional handling.
- Paid-course seats and token-budget seats need explicit access/funding types. Reusing today's unconditional organization enrollment could bypass all activity charges. Grandfather existing paid seats, course cash purchases, stage instalments, subscriptions and paid Source rights.
- Personal and company rights may coexist, but the active payer must be visible. Never debit a personal balance automatically because company allowance is exhausted. Company reporting requires company-scoped ledger and RLS/authorization coverage.

## How does the existing Coach work change?

**Takeaway:** The new tokens-only decision supersedes the local cash-first course/Coach upgrade UX, but does not cancel old paid receipts or booking rights.

### Cited findings

- Existing Coach offer snapshot, linked booking details, public offer pricing and purchased entitlement handling are in [catalog/course_coaching.py:12](../../backend/apps/catalog/course_coaching.py#L12), [course_coaching.py:66](../../backend/apps/catalog/course_coaching.py#L66), [course_coaching.py:175](../../backend/apps/catalog/course_coaching.py#L175).
- Current upgrade explicitly creates/reuses a signed-payment money order, uses `extra_minor`, and preserves course enrollment/progress: [commerce/course_coaching.py:1](../../backend/apps/commerce/course_coaching.py#L1), [course_coaching.py:15](../../backend/apps/commerce/course_coaching.py#L15), [course_coaching.py:57](../../backend/apps/commerce/course_coaching.py#L57).
- Learner coaching offer/status/checkout APIs are already separate: [coaching_api.py:49](../../backend/apps/commerce/coaching_api.py#L49), [coaching_api.py:80](../../backend/apps/commerce/coaching_api.py#L80).

### Inferences and gaps

Adapt the extra price to a token offer/receipt, with included/free/paid states and “course only” versus “course + Coach”. Reuse LMS-linked Coach identity and booking snapshot. Release booking access only after the Coach entitlement is included or paid; allow later token upgrade against the same course learning history. Define whether Coach price grants one appointment, a set of appointments or a period of availability. Preserve already-paid cash upgrades and refund semantics. Do not interpret clicking a Teams booking link as verified attendance/consumption unless a supported booking integration exists.

## Which tests can be reused, and what gates are missing?

**Takeaway:** The repository contains useful source tests. They were not run during this audit, so their current pass status and production behavior are unknown.

### Cited findings

| Existing suite | Useful coverage in source |
| --- | --- |
| [test_wallet.py:55](../../backend/apps/commerce/tests/test_wallet.py#L55) | Grants/ledger/balance, idempotent grant, FEFO, insufficient balance, weighted historic cost, expiry, staff adjustment. |
| [test_conversion.py:71](../../backend/apps/commerce/tests/test_conversion.py#L71) | Monetary/token conversion and rounding. Includes 1 minor unit at 0.4 tokens yielding zero, so a nonzero payment is not automatically a nonzero token grant. |
| [test_token_pricing.py:61](../../backend/apps/commerce/tests/test_token_pricing.py#L61) | Permissions, audit, versioned rates, weighted distribution, existing entitlement preservation. Current full-course floor expectations must be deliberately updated for discounts. |
| [test_lms_token_sales.py:53](../../backend/apps/learning/tests/test_lms_token_sales.py#L53) | Debit once, scope/price checks, stale offers, paid selection replacement, expiry, same-history full upgrade, revocation, subscription behavior and cash refund coexistence. |
| [test_lms_scoped_sales.py:159](../../backend/apps/learning/tests/test_lms_scoped_sales.py#L159) | Paid stage IDs, full rights after all covered stages, expiry/revocation and changed plan. |
| [test_lms_token_stages.py:1](../../backend/apps/catalog/tests/test_lms_token_stages.py#L1) | Exact allocation totals, minimums, draft signatures, estimates and manual stage mapping. |
| [test_seat_ledger.py:1](../../backend/apps/corporate/tests/test_seat_ledger.py#L1), [test_seat_by_email.py:1](../../backend/apps/corporate/tests/test_seat_by_email.py#L1), [test_rls_isolation.py:1](../../backend/apps/corporate/tests/test_rls_isolation.py#L1) | Corporate capacity, lifecycle/email assignment and organization isolation. Extend these for funded allocations. |
| [test_course_options.py:90](../../backend/apps/catalog/tests/test_course_options.py#L90) | Local Coach price/booking gate, upgrade/refund history, calendar access duration snapshots and prior cash-tier hazards. |

### New regression gates required before advancing each phase

1. Integer/decimal arithmetic, lower/upper limits and rounding; no floating-point money. Include zero-, two- and three-decimal currencies before calling funding multicurrency-ready. Inspect non-GBP top-up minor-unit conversion assumptions in [token_api.py:319](../../backend/apps/commerce/token_api.py#L319).
2. Deterministic measured metrics; missing/corrupt/changed asset, PDF vs PPT classification, source import identity, hidden/removed items, manual override audits, no zero-price defaults from missing metadata.
3. Immutable quote/price-rule/content version snapshots; stale price fails before debit; price/rate edits leave purchased access and economic records untouched.
4. Concurrent same-activity requests and different activities competing for final tokens; retry after commit/timeout; insufficient tokens; canceled action; replay; no debit from prefetch. Existing sequential “no double spend” wallet tests are not a substitute for concurrency/idempotency tests.
5. Partial/overlapping offers, section/full upgrades, discounts and refund reversals reconcile exactly; already-owned access is never charged again under the approved policy.
6. Corporate paid-seat grandfathering versus new token seats, per-email holds, invite/member verification, reassignment/reclaim of unspent tokens, company/personal separation, cross-company permissions/RLS and spending caps.
7. Coach included/paid/later upgrade, booking link hidden before entitlement, duplicate upgrades, old cash refunds/receipts and preserved progress.
8. Learner and admin end-to-end at desktop/mobile widths, readable balance/price/confirmation states, insufficient balance recovery, load failure/retry, accessibility/focus/keyboard and Arabic/English display. Show one clear next action and avoid adding tariff complexity to learning screens.

## Suggested implementation boundaries after the user approves

**Takeaway:** Deliver in gated phases. No subsequent phase begins until its required tests and acceptance scenarios pass; no actual money is necessary for initial acceptance.

| Phase | Scope and exit evidence |
| --- | --- |
| 0 — Approve policy and migration | Agree units/rounding, PAYG trigger, content/credit expiry, full/section discount, upgrade credit, Coach purchase unit and corporate reclaim/access policy. Inventory existing paid rights without altering them. |
| 1 — Authoritative tokens and funding | Reuse rate/packs/wallet console; separate future content token prices from cash tiers. Add versioned economics and ledger reconciliation gates; preserve old receipts. No UI promise of tokens-only before server authority agrees. |
| 2 — Activity rules and trusted metrics | Add Activity rules tab and reviewed metrics contract. Prove PDF pages, original PPT slides, actual video/audio duration and supported fallback handling. Compute activity tokens bottom-up. |
| 3 — Course/section drafts and publication | Reuse LMS review/versioned offer pipeline. Draft → review → publish derived activity/section/course prices, optional discounts, staff override audit and pinned sale scope. Explicitly resolve overlap and partial-to-full upgrades. |
| 4 — Individual learner purchasing | Unify Source/native behavior: PAYG start, buy section, buy course, wallet receipt and accessible learning. Prove once-only debit and no-charge replay, including concurrency/retries. |
| 5 — Company treasury, seats and email budgets | Reuse company seats/invites but introduce explicit credit-funded access mode, company ledger and per-seat budget reservations. Grandfather paid seats. Prove authorization, budget reconciliation, reclaim and employee lifecycle. |
| 6 — Coach entitlement in tokens | Reuse Coach/LMS booking data and later upgrade flow; convert future quote/receipt to tokens and retain old cash rights/refunds. |
| 7 — User acceptance without money | In an isolated nonproduction setup: admin chooses token value → activity rules → source course draft → publishes test offer → grants clearly labeled test tokens → learner tests activity, section and full purchase + Coach → company tests email/seat budgets. Capture before/after balances, receipts/access and progress. Payment-provider test checkout is separate; never use real payment keys or production grants for these acceptance tests. |

Hypothetical demonstration only: if activity totals are **100,000 tokens**, a 10% full-course discount is **90,000**, and a 20% discount is **80,000**. Do not copy the spoken 900,000/800,000 example into configuration as a discount or choose business rates without approval.

The parent plan can reference these existing routes now; implementation and deployment readiness remain to be established in the approved phases.
