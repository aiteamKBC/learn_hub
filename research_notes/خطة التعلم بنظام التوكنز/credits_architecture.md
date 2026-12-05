# Prepaid learning tokens: pricing, ledger, entitlements, and safe charging

Research checked against official primary documentation on 5 December 2026. This is a proposed architecture and test plan for approval, not an implementation or a recommendation to adopt one billing vendor. Stripe, Lago, and OpenMeter are billing/usage analogies; these documents do not establish that an identical LMS activity-pricing product exists. No application code, database, or deployment was changed for this research.

## 1. What should be authoritative, and how should money, tokens, and purchased access relate?

### Takeaway

Keep three concepts separate: the money paid to obtain tokens; an auditable token balance; and the learner's purchased access rights. Use the existing application's database transaction as the authority for opening an activity and spending tokens, with payment and metering providers as integrations rather than the source of instant access decisions.

### Cited Findings

- Stripe distinguishes prepaid/promotional billing credits from invoice credit balances and cash balances. Its documented Billing Credits apply to metered subscription lines reported through Meters, excluding standalone one-off invoices and licensed per-seat lines. This is not a turnkey instant LMS wallet. — [Stripe Billing credits](https://docs.stripe.com/billing/subscriptions/usage-based/billing-credits)
- Stripe's credit grants are backed by an immutable append-only ledger. Invoice voids and credit notes have different restoration behavior, demonstrating why restoring credits is a separate operation from refunding money. — [Stripe Billing credits](https://docs.stripe.com/billing/subscriptions/usage-based/billing-credits)
- Stripe processes meter events asynchronously; aggregate usage and upcoming invoices can lag events. Event identifiers and idempotency keys prevent duplicate reporting. — [Stripe record usage](https://docs.stripe.com/billing/subscriptions/usage-based/recording-usage-api)
- Stripe API v1 idempotency keys permit safe retries but may be removed after at least 24 hours; a subsequently reused, pruned key can create a new request. — [Stripe idempotent requests](https://docs.stripe.com/api/idempotent_requests)
- Lago separates configured credit value, purchased credit quantities, and free credit grants. Its documentation says purchased credits become available after payment confirmation. — [Lago prepaid credits](https://getlago.com/docs/guide/wallet-and-prepaid-credits/overview)
- Lago links a spend to the individual top-ups that funded it, and each top-up to its consumption. — [Lago wallet traceability](https://getlago.com/docs/guide/wallet-and-prepaid-credits/traceability)
- OpenMeter models metered, static, and boolean entitlements separately. Applications consume its access decision to enforce access. — [OpenMeter entitlements](https://openmeter.io/docs/billing/entitlements/entitlement)

### Inferences

The following are our recommendations, not claims about existing application behavior or vendor guarantees:

1. **Two price settings, not one:** global token-purchase rates/pack prices in each supported currency, and independent token prices for learning activities. For example, a token's GBP purchase value must not be mixed into the video-per-minute formula. Global conversion changes affect future top-ups; an existing balance of 10,000 tokens stays 10,000 tokens. Every receipt freezes currency, money amount, tokens, bonus tokens, and rate version.
2. **Precision:** store token units as integers; store money in currency minor units and conversion rates as decimal/rational values with explicit rounding. Avoid binary floating-point money. For a simple configurable rate `r` minor-money-units/token, a top-up quote is `money_minor = round_currency(token_quantity * r)`; the frozen quote is authoritative. Fixed packs can avoid awkward fractional token quantities. Do not conflate a displayed approximate cash equivalent with a new cash debit.
3. **Ledger:** record funding, spend, allocation, reversal, and adjustment as immutable linked entries. Record actor, organization/personal funding context, source transaction, quote, pricing version, and business reason. Never edit history to make the balance match a desired number. Rebuild balances from the ledger and reconcile materialized balances.
4. **Funding lots:** distinguish paid tokens, promotional/demo tokens, and company allocations, with origin and any approved expiry. Choose and display a deterministic spending order. Default to no automatic expiry until the business approves expiry terms. A refund returns the appropriate funded amount through linked reversals; promotional tokens do not become refundable cash.
5. **Top-up finality:** an unconfirmed/failed payment grants no spendable purchased tokens. Use a permanent unique provider-payment/event reference so duplicate webhooks cannot fund twice. Provider idempotency alone is insufficient for permanent ownership and top-up uniqueness.
6. **Ownership is separate from wallet balance:** after purchasing an activity, section, full course, or Coach offer, reopening what is owned costs zero within the purchased access period, even if the wallet is now empty. Store durable rights rather than infer ownership from a current balance or browser progress.
7. **Access period:** retain each purchase's agreed lifetime or fixed access duration. Changes to the admin's days/months/years setting apply prospectively. Record a calendar-month/year policy, start time, and computed expiry; do not silently reinterpret a month as 30 days for historical purchases.
8. **B2B:** retain company ownership of its funding. Allocating tokens to a seat is a transfer/reservation, not new token creation. Keep personal and organization spending contexts distinct. Reclaim only unspent allocations on removal, preserve historical spends, and never turn an employer-funded purchase into personal refundable tokens or an unrelated personal upgrade allowance. Another researcher covers seat UX and policies.
9. **Integration boundary:** payment providers can collect money for top-ups; usage meters can receive reports and analytics. Neither a delayed aggregate nor a frontend counter should authorize a hard wallet debit. Use a durable outbox for downstream notifications after the authoritative application transaction.

### Gaps

- We have not inspected this application's schema or provider configuration in this research assignment; the repository audit must establish what can be reused.
- Token expiry, refund eligibility after content use, tax presentation, and company departure policies require explicit commercial terms. Do not invent them during implementation.
- The sources above concern SaaS billing, not studies proving educational effectiveness or a market-standard per-page LMS price.

## 2. How should activity, section, full-course, and Coach prices work without double charges?

### Takeaway

Price a stable logical learning activity from known source metadata, publish a reviewed version, and debit once for that activity's access. Sum unowned activities for a section; allow a clearly discounted whole-course offer with credit for eligible net prior content spending.

### Cited Findings

- Stripe recommends creating a new price when its amount changes; archiving a price does not automatically terminate existing subscriptions. This provides a useful versioning analogy, not an LMS policy by itself. — [Stripe manage prices](https://docs.stripe.com/products-prices/manage-prices)
- Retry idempotency is different from permanent business ownership: API v1 keys can expire, and execution conflicts may require retries. — [Stripe idempotent requests](https://docs.stripe.com/api/idempotent_requests)
- Stripe usage events are asynchronous and require duplicate protection. This supports separating reporting events from an atomic purchase/access transaction. — [Stripe record usage](https://docs.stripe.com/billing/subscriptions/usage-based/recording-usage-api)

### Inferences

**Deterministic formula proposed for approval:**

`activity_tokens = ceil(measured_quantity / configured_unit_block) * tokens_per_block`

For a fixed-per-activity type, use `quantity = 1`, `unit_block = 1`. Round once per logical billable activity, then sum activity prices. An intentionally free activity has an explicit reviewed zero price; missing metadata is not a zero price. All numbers below are illustrative, not proposed live configuration.

| LMS type | Stable quantity used to quote access | Conditions |
| --- | --- | --- |
| Video / audio | Source duration in seconds; configurable block, e.g. 60 seconds | A 61-second asset is two blocks under a 60-second ceiling rule. Replays, playback speed, buffering, and pauses do not change the price. |
| PDF | Actual source page count | Price once for access to that activity, not once per page viewed. |
| PowerPoint | Actual source slide count | A generated PDF/image preview is a derivative of the same activity and is not charged again. |
| Reading / HTML | Fixed item price or stable source word-count blocks | Responsive screen pages and scroll position must not affect price. |
| Quiz | Fixed quiz price or configured questions presented | For a randomized quiz, use the presented sample size, not the entire question bank. Reattempt policy must be explicit; recommended first version includes reattempts under the same entitlement. |
| Reflection / assignment | Fixed activity price | Do not charge according to the learner's typed words. Human review can be an explicit distinct offer. |
| Live session | Reviewed fixed price or scheduled-duration blocks | Attached replay/recording reuses the session entitlement. A separately sold recording must be explicitly marked as a different product before sale. |
| Coach | Separate explicit token-priced add-on/offer | Define what is included: a number of appointments or a term of coaching access. Opening an included external Teams booking link must not create another charge. |

**Unknown or inconsistent metadata:** keep the course draft or mark its price as needing review; obtain duration/count in an import/background preparation job or enter an audited manual override. Do not silently guess, fall back to free, count derivatives, or scan/download whole source files on every component click. Preserve the source type mapping so new LMS types require deliberate pricing rules.

**Publishing and versions:** publish a snapshot containing activity identities, source measurements, rule version, token totals, discount, Coach offer, and access terms. Preserve purchased rights across source refreshes or price changes. Recommended default: pin a course pricing agreement when the learner begins PAYG for the agreed course/access period; show the pinned schedule. Any alternative that reprices unstarted activities must show a new quote and require acceptance before spending. Updating a file or price revision alone must never generate a fresh billable identity for an already owned activity.

**Once-at-start behavior:**

1. Browsing the catalogue, expanding a section, previewing a course, and administration do not debit tokens. Show the activity's price and an explicit Start action or a clearly enabled PAYG choice. Navigation alone is a poor charging trigger.
2. Server validates access, the accepted quote, the source activity, and available launch metadata. If the source cannot be prepared, do not debit. Avoid large content payloads in this authorization path.
3. One database transaction checks existing course/section/activity rights, locks or atomically reserves the appropriate wallet, verifies sufficient balance, and creates both a ledger debit and entitlement. A permanent unique constraint is scoped to learner + logical activity + access entitlement period, with funding context recorded. It must prevent charging again when a user switches personal/company wallets for content already owned in the same access context.
4. Concurrent starts, two devices, double clicks, and lost responses return the existing operation/right. Insufficient balance creates neither a debit nor access. An activity included in a purchased course/section returns access without another debit.
5. Do not claim that telemetry proves actual video rendering. Recommended first version commits at explicit authorized launch after successful server preparation; a confirmed server-side delivery failure receives a linked compensating reversal, with retries safe. A strict first-byte guarantee needs a reservation/commit/expiry protocol with delivery-system support. A browser network interruption after a successful launch is not by itself proof of a failed purchase; reopening owned content remains free.

**Sections and upgrades:**

- First version: section checkout charges the sum of its **unowned** activity prices. Existing ownership is a set union; overlapping sections cannot bill the same activity again. Avoid a new layer of custom section discounts until overlap/refund allocation rules are specified.
- Whole-course raw sum `S = 100,000 tokens`; optional 20% full-course discount gives `C = 80,000 tokens`. This corrects the arithmetic in the spoken example without treating those values as actual prices.
- Let `P` be eligible prior **net content-token debits** for the same learner, course/delivery, price agreement, and permissible funding context; exclude reversed/refunded charges, unrelated courses, Coach, and the list value of gifted/discounted ownership. Proposed full-course upgrade: `due = min(remaining_unowned_PAYG_total, max(0, C - P))`.
- Example: a learner already paid 20,000 toward this course; upgrade is 60,000 and total is 80,000. If prior eligible spend is 90,000, upgrade is zero; this is not an automatic 10,000-token cashback. Display that rule before use. The remaining-PAYG cap protects a learner whose owned gifts or unusual discounts make finishing individually cheaper.
- Store allocations of actual net receipts to the owned items so later refunds cannot create bundle-credit arbitrage. When a full-course upgrade has consumed earlier activity-spend credit, a refund cannot independently restore that earlier spend while leaving the entire upgraded course untouched; process it as a linked adjustment of the composite purchase/rights. Manual discounts and overlapping stage offers need this allocation policy before enabling them.
- Coach remains optional, with visibility controlled by admin and profile/booking data defaulted from LMS. Offer course content alone or content + Coach; an existing learner can buy the Coach offer later for its quoted tokens. Track Coach entitlement separately, and show its booking only when entitled. Do not expose a hidden premium link in an unentitled API response. One paid entitlement does not imply an unlimited number of appointments unless the offer explicitly says so.

### Gaps

- The business must approve block sizes, per-type token rates, discounts, and Coach inclusion units; research cannot determine educational value or a correct commercial price.
- Whether newly added activities belong to earlier full-course purchases needs an explicit curriculum-version policy. Preserve existing content access while additions are reviewed.
- LMS source IDs, available duration/page/question metadata, delivery error signals, and actual Coach booking fields need repository/source validation. Do not promise first-byte charging or appointment quotas without that evidence.

## 3. What tests and release gates demonstrate that this works before a learner pays real money?

### Takeaway

Use small phases with numerical invariants and full learner flows. Test real token debits with isolated demo funding or provider sandbox top-ups; setting every course price to zero would skip the behavior we need to validate.

### Cited Findings

- Stripe sandboxes simulate payments without moving money, including successful payments, declines, authentication, disputes, and refunds. — [Stripe testing](https://docs.stripe.com/testing)
- Lago exposes funding-to-spend and spend-to-funding transaction links, a useful model for checking reconciliation rather than checking only the final visible balance. — [Lago wallet traceability](https://getlago.com/docs/guide/wallet-and-prepaid-credits/traceability)

### Inferences

Recommended dependency order and non-negotiable gates (the root plan can combine these with repository-specific phases):

Integration context supplied by the coordinator's local audit (not independently verified by this researcher): `/console/token-pricing` already has Token value / Packs / Course pricing / Top-up limits / Bonus campaigns / Audit tabs; current course conversion is cash-tier-first, and native unlock UI is behind a disabled feature flag. Therefore the proposed work is an explicit migration/extension of existing settings and flows, not an assertion that the complete token-native design already works and not a reason to create a duplicate pricing page. Audit and preserve existing balances, purchase history, and paid rights before replacing course price derivation; do not merely switch on the flag and declare the migration complete.

1. **Pricing contract and source audit.** Agree the two independent rate tables, formula, stable activity identities, section/full upgrade policy, access terms, Coach units, and migration mapping. Build a source-measurement preview for one representative course. Gate: every billable type either has verified metadata/reviewed override or is visibly blocked; PPT derivatives and live replays dedupe; quizzes use the intended sample size.
2. **Ledger and funding.** Personal/org wallets, funding lots, idempotent test top-ups, explicit demo grants, allocation transfers, receipts, and reversals. Gate: repeating a webhook funds once; failed payments fund zero; balances reconcile to entries; currency/rounding is exact; a reversal refers to its original operation; allocation transfers conserve company tokens. Payment sandbox failure tests and internal load/concurrency tests are distinct.
3. **Draft pricing and publication.** Global rule table calculates course/section totals; admin reviews and publishes a version; overrides have a reason; pricing schedules and accepted quotes persist. Gate: counts at block boundaries (0, 1, exactly a block, one over), negative/invalid/missing quantities, rounding and discount totals, preview no-debit, and version changes leave old quotes/ownership reproducible.
4. **Learner PAYG.** Visible quote → explicit Start → atomic spend plus right → content/progress. Gate: simultaneous clicks/devices produce one debit; two different activities cannot overdraw a small shared balance; denied source preparation costs zero; committed operation with lost response retries as the same purchase; reopened/rewatched content and owned content at wallet zero cost zero; unauthorized context cannot spend another user's or company's credits.
5. **Section, full course, and Coach.** Gate: only remaining activities charged; partial → section → course preserves the expected total; upgrades use actual net spend; gifted/discounted/refunded content cannot inflate upgrade credit; changing funding contexts cannot create personal cash/credits; composite refunds remain consistent. Coach buying later works, an included Coach is not sold twice, and opening/retrying the Teams booking does not debit again.
6. **B2B seats and acceptance pilot.** Gate: company funding and allocations reconcile; invite/seat assignment cannot be claimed twice; employee limits work; removal reclaims only unspent tokens; org/personal balances and rights follow the approved policy. Then run the entire demo journey: admin sets token purchase values → sets per-type rules → imports/reviews source course draft → checks course total/discount/Coach → publishes test offer → learner receives demo/test-funded tokens → buys or uses PAYG → observes wallet, owned activities and progress → buys a section/full upgrade → adds Coach → books → company admin allocates another seat and employee learns.

For each phase retain a short evidence record: scenario, expected/actual tokens and access rights, transaction references, test results, and any failed cases. Do not move to the dependent phase with unresolved failures. Initial demo accounts and demo funding must be isolated and unmistakable; preserve nonzero content prices so spending and ownership are actually exercised. Migration must retain historic paid access and exclude unreviewed legacy activity charges from being charged again. Enable real top-ups only after the end-to-end acceptance result is reviewed and a separate release decision is made.

### Gaps

- This note prescribes tests; it does not claim any of them have run or passed.
- Final rollout needs repository-specific migration, reconciliation, rollback, and operational alert details after the plan is approved. A deployment cannot be inferred from prior unrelated deployment authorization when the current request is plan-first.
