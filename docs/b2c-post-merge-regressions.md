# B2C post-merge regression fixes

Branch: `enhance_diaa`. Baseline: `ae8bdd9`. Date: 2026-11-30.

The merged layouts, branding, artwork and navigation remain. No Employer, Admin,
Workforce or Governance feature was redesigned. Shared API additions are read-only
metadata or the owned-enrolment certificate preview; existing writes and access
checks remain authoritative.

| Page | Fix | Remaining limits / blockers |
|---|---|---|
| Personal catalogue | Recorded filters and card badges use the personal `CoursePrice` availability used by B2C pricing, including free courses. Corporate recorded switches and corporate live offerings cannot affect personal results. A new cache namespace prevents old catalogue results surviving the code change. | There is no purchasable B2C live-offering model. Live/Both tabs truthfully return no personal inventory; corporate live purchases remain unchanged. |
| Course Details | Restored published review bodies, author/date/rating, instructor replies, cursor pagination, retry states and report controls within the merged review card. Subscription inclusion uses `plan_covers`; viewer subscription access additionally requires an unexpired active/trialling unlimited personal plan. Delivery, language, configured purchase duration and real learning outcomes replace assumptions. Certificates follow completion policy, including courses without CPD hours. | Token spending remains blocked by K02. Existing scope/expiry and the player access resolver remain authoritative. Subscription access is explicitly distinguished from cash purchase duration. |
| Subscription | Removed invented CA$ preview prices and example offers. The empty card now states that no published plan is available. Real prices retain their currency exponent; cross-currency annual saving comparisons are suppressed. Company accounts cannot select new purchases. | No plans/prices means no offer. Past-due status remains billing information, not a promise of learning access. Existing legacy billing remains available in personal billing history. |
| Plans | Personal offers come from the unlimited-personal-plan endpoint, not arbitrary legacy/team plans. Removed promises of working token unlocks, lifetime package access and unconditional certificate validity. Preserved company purchase cards and added a link to historical personal billing/learning. | K02 content unlocks and F02 bonus campaigns remain unavailable. No new entitlement or financial policy was introduced. |
| Token wallet | All usage cards now describe blocked course/lecture/material unlocks, unchanged historical access, and unavailable bonus campaigns. | Buying tokens still credits a balance only. K02/F02 require separate approved work; no unlock flag or campaign activation was enabled. |
| Player | Restored real course description/outcomes and subtitle. Added completion, lesson count, total duration and unfinished-lesson time. Seeking is not treated as proof of completed learning. Restored theme, course details, My learning, certificates and earned-PDF shortcuts within the new header. | Time is the configured duration of unfinished lessons, not a claim about verified watch time or an invented reading-time estimate. No browser/playback or progress writes were performed in this task. |
| Certificates | Replaced the invented credential with the actual PDF renderer and current course/default template. A visible `PREVIEW - NOT ISSUED` mark is rendered into the PDF; previews contain no issuance date, verification code or QR link. Owned active enrolment/access is checked. Previewing cannot issue a certificate. Earned certificates retain normal PDFs and verification. Expired/revoked enrolments are not proposed as pending certificate journeys. | The existing completion service issues certificates even without CPD or a custom template (default rendering applies). The page uses the existing 24-course list; its journey statistics describe loaded courses, not an independently verified global eligibility count. Browser PDF embedding and private image delivery have not been exercised; the preview also has an explicit open-PDF link. |
| Login / registration | Actor Switcher retained. Automatic login now requires `VITE_DEV_AUTO_SIGN_IN=true`; default is off. Account menu/logout remain available in development. | Existing sessions require logout before testing guest forms. Changing the Vite setting requires a restart. |

## Company-account restriction: unchanged business policy

`personal_only` still rejects new personal checkout whenever the user has any
non-removed company membership. It is an account-wide condition, not merely the
selected workspace or email domain: an employee, owner, instructor/company member
or other mixed-role account remains blocked after switching to Personal. A new
company membership can therefore prevent an existing personal learner from making
additional personal purchases. Course, package, subscription, token and instalment
purchase guards were not relaxed.

Historical paid orders, token grants, personal enrolments, subscription records,
progress and certificates are not rewritten or revoked. Course Details now shows
existing enrolment/eligible subscription/access-resolver entry points before the
purchase restriction. Joining a company is not itself a new access-expiry rule.
Existing personal billing is still available at `/account/billing`; eligible current
unlimited subscriptions can be managed at `/subscription`. Legacy plan rows are not
relabelled as unlimited-content eligibility. Renewals, expiry and access continue to
follow the existing backend rules. Whether mixed-role users should be permitted new
personal purchases, or should receive a separate account/migration path, requires
explicit business approval. This change does not make that decision.

## Safeguards and verification

No shared database writes, migrations, seeds, real payments, live API checks or
lengthy suites were run. Tests use a dummy database backend, disable `.env` loading,
and reject socket connections. Component tests transpile the real TSX with installed
Rolldown and substitute hooks/UI primitives; they are offline contract tests, not
browser acceptance or visual QA.

- 11 focused backend regressions passed: catalogue independence, canonical plan eligibility,
  subscription expiry, real plan currency precision, empty prices, owned previews,
  non-issuance and unchanged issued-certificate rendering.
- 10 focused component contracts passed: review content/pagination/reporting/retry, company
  historical access versus new purchases, course facts, empty subscription state,
  K02/F02 messaging, real player content/statistics/shortcuts, unissued previews,
  and explicit development login opt-in.
- Existing offline merge-checkout/API-contract checks (7) and package-pricing checks (33) passed and protect
  company restrictions, pending reservations and existing pricing contracts.
- TypeScript, scoped frontend lint, scoped Ruff lint/format and `git diff --check`.
  Frontend lint retains the Actor Switcher's mixed-export warnings and the player's
  existing route-tab effect warning; no lint errors.
- OpenAPI was generated with database/network disabled. Only generated definitions
  for changed B2C contracts and the new preview path were copied into `schema.d.ts`,
  preserving unrelated team schema order and declarations.

No checkout, package quote, wallet debit, content unlock, entitlement resolver,
progress/completion write, commission, refund, payout or payment-webhook logic was
changed. Live database/concurrency, browser rendering, payment and end-to-end
acceptance remain unexecuted under this task's constraints.
