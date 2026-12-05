# External market patterns for a tokens-first LMS: consumers, company seats, budgets and understandable UX

## Key question 1: Which real products support the underlying commercial patterns?

### Takeaway

Research checked against official pages on 5 December 2026. Existing products support useful pieces of the design. None of the evidence below proves that a vendor implements our exact combination of LMS activity pricing, one-time unlocks, section bundles, discounted courses, coaching and company allocations. Their commercial rules are examples, not defaults for this project.

### Cited Findings

- Lovable sells a workspace credit pool shared by invited members, with a single subscription/invoice and configurable member limits. Its pricing page explicitly says membership is unlimited and pricing is based on credits rather than seats. — [Lovable pricing](https://lovable.dev/pricing)
- Readdy publishes a feature-based credit tariff: generation/editing, integration setup and media operations have stated credit charges; Auto Fix is free. This demonstrates an understandable action-to-credit schedule, not learning-content valuation. — [Readdy Credit Consumption Rules](https://docs.readdy.ai/account/credit)
- Readdy also separates editor/viewer capacity from credit-related plan benefits. Some tiers currently advertise unlimited credits, so it should not be described as universally using finite credit packs. — [Readdy pricing](https://readdy.ai/pricing)
- Coursera for Teams offers licenses, learning paths and progress tracking. Its page describes adding licenses and a limited license-transfer allowance. This is evidence for seat administration rather than tokens per learning activity. — [Coursera for Teams](https://www.coursera.org/business/teams/)

### Inferences

- Adopt the clarity of a published credit tariff and the administrative separation between membership, roles and spending. Build our learning-specific rights and calculations explicitly.
- The user’s requested B2B model combines two independent quantities: seat capacity determines who may participate; tokens fund what they unlock. A seat must not silently imply an unlimited-content license unless the contract expressly includes one.
- Do not copy transient vendor prices, expiry rules or transfer quotas into this LMS.

### Gaps

- No primary source reviewed establishes one standard industry conversion between learning pages/minutes and money. The director must approve our tariff, margin and package rules.

## Key question 2: How should company treasury, seats and allocated tokens relate?

### Takeaway

Use a conserved company balance with explicit per-seat allocations for the first release. Show unallocated and allocated funds separately, and never treat the same tokens as simultaneously spendable from both places.

### Cited Findings

- Lovable distinguishes workspace limits, project limits and member limits; member/group limits apply to specified usage scopes. A limit is not necessarily a separately funded wallet. Buying more credits does not itself reset a member spending cap. Its documentation also acknowledges that usage may slightly exceed a limit because usage is recorded before limit evaluation. — [Lovable usage limits and alerts](https://docs.lovable.dev/features/usage-limits-and-alerts)

### Inferences

- Recommended accounting: purchased tokens enter the company treasury. Assigning 8,000 tokens transfers 8,000 from its unallocated balance into that learner’s company-funded allocation. Spending 3,000 debits that allocation once; do not debit the unallocated treasury again.
- An equivalent implementation can reserve a member allowance inside one company wallet. Choose one representation and enforce the same conservation invariant. Do not implement both as independent spendable balances.
- Illustrative arithmetic only: company purchases 100,000; ten seats receive 8,000 each. Unallocated = 20,000; allocated remaining = 80,000. After one learner consumes 3,000: unallocated = 20,000; allocated remaining = 77,000; consumed = 3,000. Total remaining = 97,000.
- The invariant is: total purchases/grants plus adjustments = remaining unallocated + remaining allocated + consumed + expired, with refunds and reversals represented explicitly. Allocating is a transfer, not a new purchase or consumption event.
- Personal and company wallets remain separate. Show the active funding source and never fall back silently to personal tokens when a company budget runs out.
- A company admin may set a funded allocation and an optional lower spending cap. Label these differently. A pooled model can be added later, but hard per-seat allocations are easier to reconcile and explain in version one.
- Enforce strict atomic balance checks for our LMS. Do not copy the documented vendor overshoot behavior.

### Gaps

- Approval needed: whether a company buys paid seat capacity separately or a contract package containing seats plus tokens; whether administrators who never study consume a seat; whether shared pools are needed in the first release.

## Key question 3: How do invitations, offboarding and reassignment work without losing history?

### Takeaway

Seats are reusable capacity; user identity, learning history and consumed tokens are not reusable balances. Reserve resources for invitations, and return only unused resources when an invitation or membership ends.

### Cited Findings

- Pluralsight supports email invitations and later license assignment; licenses/add-ons must be available before assignment, and an add-on requires an eligible base license. — [Assigning and revoking team-plan licenses](https://help.pluralsight.com/hc/en-us/articles/24419818017172-Assigning-and-revoking-team-plan-licenses)
- Its team-plan guidance treats learner accounts as personal, permits revoking a departing learner’s license, and ties reassignment limits to the agreement. Admin/manager-only users do not require a learning license merely to administer a team. — [Before purchasing a Skills team plan](https://help.pluralsight.com/hc/en-us/articles/31968638007700-What-to-know-before-purchasing-a-Skills-team-plan)
- Pluralsight reserves a license for a pending invitation. Cancelling the invitation returns the license and invalidates the invitation link; expired invitations follow a documented cancel/reinvite process. — [Managing learners](https://help.pluralsight.com/hc/en-us/articles/24352117969684-Managing-learners)
- Its analytics documentation distinguishes data recorded during plan membership, removed learners, team moves and manager visibility. This shows the need to define history and access separately from license assignment. — [Analytics for added and removed learners](https://help.pluralsight.com/hc/en-us/articles/24350322092564-Analytics-data-for-added-and-removed-learners)

### Inferences

- Suggested states: available seat → invitation reserved → accepted/active → suspended or revoked → available. An invitation may reserve token allocation, but cannot consume activity tokens before verified acceptance by its intended account.
- Make invitations idempotent, prevent duplicate active invitations for the same normalized email in one company, expire links safely, and define when a pending reservation is released. Accepting twice cannot allocate twice.
- Offboarding returns only unspent company allocation. In the example above, reclaim 5,000 from the learner who spent 3,000. Keep the 3,000 consumption and audit history.
- Never rename/recycle an employee’s account for a new employee. Do not transfer quiz answers, certificates, personal purchases or progress with a seat.
- Revoke company-funded future access according to the organization’s purchased-access contract, independently of the person’s private purchases. Preserve the historical records required for reporting under an explicit retention policy.
- Scope every organization operation to both organization and authorized role. A manager sees only permitted teams. A learner in two organizations sees separate funding contexts; no cross-company budget use is possible.

### Gaps

- The director must approve reassignment rules, invitation reservation time, purchased-access behavior after offboarding and the reporting/retention policy. The vendors’ contractual or privacy rules are not legal guidance for this project.

## Key question 4: How should consumers understand tokens, activity unlocks and bundles?

### Takeaway

One deliberate learning action should produce one clear purchase and an enduring unlock for the purchased access period. Present course/section totals and optional package discounts without charging for the same rights twice.

### Cited Findings

- Lovable exposes different credit sources, remaining balances and expiry information. Its docs distinguish purchased top-ups from recurring and promotional grants, with different expiration rules and earliest-expiring consumption. These are examples of transparent wallet accounting, not recommended LMS expiry terms. — [Lovable credits and usage](https://docs.lovable.dev/introduction/credits-and-usage)

### Inferences

- Before an activity purchase show: activity name, price in tokens, paying wallet, remaining balance and the access received. Use an explicit “Start activity — X tokens” action. Opening a course page, preloading media, autoplay or hovering cannot trigger payment.
- After successful purchase show “Available to you” rather than another payment action. Reloads, replays, repeated quiz attempts and changing devices do not cause another charge for the same purchased right.
- Base media pricing on intrinsic verified duration and document pricing on validated page/slide metadata. Do not charge for repeatedly watching the same minute or reopening the same page under this proposed one-time-unlock model.
- Section checkout sums the currently unowned priced items. Full-course checkout shows the ordinary sum, discount and actual payable tokens. Keep section and stage names distinct where the existing application distinguishes them.
- Illustrative arithmetic only: individual activities total 100,000 tokens; a 20% full-course discount makes the package 80,000. If 30,000 of eligible activities were already purchased and that upgrade-credit policy is approved, the later bundle upgrade costs 50,000. Define the policy when prior spending exceeds the package price; do not create negative prices or automatic cash refunds.
- Stable activity identifiers, entitlement checks and price-version snapshots prevent duplicate charges across activity/section/course overlap. Cosmetic source edits do not silently create a second paid activity.
- Display the exact token price as the purchase unit. A currency estimate can help people understand value, but label it approximate where packs, bonuses or exchange rates mean effective acquisition costs vary. Actual token-pack checkout shows the exact payable money and tokens received.
- Coaching should be an explicitly identified extra entitlement: course only, course plus coaching, or a later coaching upgrade. Once purchased, expose the authorized coach booking action. A hidden UI button alone is not authorization.

### Gaps

- Approve partial-purchase credit against later bundles, future-content/version rights, coaching duration/booking count and price. The learner’s original access term must remain attached to the purchase independently of later default changes.

## Key question 5: What screens make this understandable to learners and managers?

### Takeaway

Reduce decisions per screen and keep balances, purchased rights and learning progress visually separate. The following is proposed product design, not a claim about a vendor implementation.

### Cited Findings

- The official examples above expose a mix of balance/limit management, role-based membership and seat administration. They establish useful patterns but do not establish one optimal UX for older learners or people with ADHD.

### Inferences

- Global admin: one “Token pricing” area with separate simple views for money-to-token packs, activity-type tariff, effective price versions, and audit history. Separate draft tariff editing from activation.
- Course editor: read source metadata, show missing/unverified quantities, calculated activity and section totals, full-course discount, coaching add-on, access term, then review/publish. Never guess a missing PDF page count or video duration as zero.
- Course page: two main choices: “Buy full course” and “Pay as you learn”. Each includes a short explanation. Coaching is an explicit additional choice if enabled. Avoid exposing all activity tariff formulas in the primary learner flow; provide a details disclosure.
- My Learning: show the next learning action, what is already unlocked and what costs tokens. Wallet: remaining tokens and a readable transaction list. Keep purchase confirmation focused on one action and one amount.
- Company admin: seats purchased/active/invited/available; unallocated tokens; allocated remaining; consumed totals; per-email budget; invitation status; low-balance alerts; reassign-unused action; separate financial export and learning-progress report.
- A learner hitting a company cap sees a clear request-more-tokens route. Other learners retain access to their own allocations. Increasing the treasury does not silently enlarge a member cap.

### Gaps

- These screens need usability checks with representative users. Do not claim accessibility or ADHD suitability from a visual inspection alone.

## Key question 6: Which business rules must be approved before setting real prices?

### Takeaway

The proposal should include recommended defaults so approval is manageable; pricing and expiry are business choices, not values to infer from other products.

### Cited Findings

- The sources above differ on membership pricing, credit scope, license transfer and credit expiry. There is no single vendor rule that resolves these decisions for our LMS.

### Inferences

- Approve a canonical currency and token denomination; whether other currencies use an exchange-rate snapshot or fixed regional pack prices; and whether packs include bonus credits.
- Approve quantity measurement and rounding. For example, seconds converted at a per-minute rate versus rounding up whole minutes produce different course totals. Use deterministic integer or fixed-precision arithmetic, not floating-point balances.
- Recommended starting rule: one purchase per activity right, replay free during the purchased access period; no wallet expiry until a deliberate policy is approved. Separate paid, promotional, company and test credits so their policies can differ later.
- Approve token expiry/rollover, refund behavior and consumption order of purchased versus bonus credits. Wallet expiry and course-access expiry are different controls.
- Approve the package discount, stacking with offers, partial-consumption upgrade credits, and whether new activities added later are included in an existing full-course purchase.
- Approve coaching tariff, its booking entitlement and rules for unused or cancelled sessions. Do not assume a coach upgrade is a second course purchase.
- Approve company seat charging, manager-only roles, included tokens if any, funded allocation versus shared pool, reassignment limits and who may reclaim unused allocations.

### Gaps

- These choices need the director’s approval before real-money activation. They do not prevent drafting architecture and test scenarios now.

## Key question 7: What should the phase gates and test mode prove?

### Takeaway

First prove the full economic journey with isolated test tokens and sandbox transactions. A passing screen or a correct total alone does not prove the underlying accounting and entitlement logic.

### Cited Findings

- The reviewed external products inform commercial patterns; they cannot validate our implementation. The following gates are engineering recommendations for this project.

### Inferences

- Isolate test wallets, test grants, test orders and provider sandbox identifiers. Clearly label test tokens; never make live conversion zero or generate apparently paid production orders for the test journey.
- Pricing gate: independently calculate mixed video/audio/document/quiz examples, rounding boundaries, missing metadata, tariff-version changes, free items, source refreshes and unchanged purchased rights.
- Wallet gate: exact one-time credit after a confirmed top-up; retries and duplicate webhooks; atomic no-negative debit; simultaneous purchases; transfer conservation; refunds/reversals traced to their originals.
- Consumer gate: first unlock charges once; double-click/reload/two-device race never charges twice; replay free; failed entitlement creation compensates debit; activity/section/full-course overlap is credited exactly once; expired access follows the approved policy.
- B2B gate: invitation cancellation/expiry/acceptance; duplicate normalized emails; intended-account acceptance; multiple users spending concurrently; no cross-organization or personal-wallet leakage; cap versus funds distinction; unused-budget recovery; offboarding/reassignment does not reset consumed tokens or copy another person’s progress.
- Coaching gate: course-only buyer has no protected booking access; bundle or later upgrade grants it once; unauthorized API access is denied even if someone knows the booking endpoint; purchased coaching cannot be charged twice.
- User acceptance gate: administrator sets test conversion and tariff → imports one real LMS course as a draft → reviews metadata and totals → publishes to the test audience → learner receives test tokens → buys course or unlocks activity → learns/replays → sees correct balance and rights. Repeat as company admin with invited seats and allocations.
- A phase is complete only after its own checks pass and failures are fixed. The proposal and prices must be approved before implementation/payment activation; do not describe these proposed tests as already executed.

### Gaps

- Actual implementation status is being audited separately by the parent agent. This research made no application code, database, deployment or payment changes and ran no application tests.
