# Admin course management and platform overview

Implemented on `enhance_diaa`, 29 November 2026. No migrations, shared database writes,
payment calls, entitlement-engine changes, or company permission changes were performed.

## Course management

- Ownership tabs use `Course.ownership`: platform, instructor, and organization. The
  legacy API `company` tab aliases platform ownership. Company names come from the
  owning organization, not a course-title convention or its creator's name.
- KPIs describe the selected ownership scope, including retained deleted records.
  Search/category/status narrow the list, not those scope totals. Published,
  unpublished, draft, archived and deleted are separate; pending version review is
  explicitly overlapping. Pending counts distinct courses rather than versions.
- Public listing, configured commercial acquisition, subscription configuration and
  effective course eligibility are separate. Eligibility reuses `plan_covers`; it is
  not a promise that a particular learner has an active qualifying subscription.
- Course Details embeds the existing direct price form and canonical pricing write
  endpoint, including currency overrides and previews. A staff-only detail read
  supplies the exact course's prices without searching a paginated grid.
- Overview identifies assigned instructors, purchase duration and certificate template.
  Content identifies live versus working curriculum; Versions exposes change summaries
  and review dates. Performance uses canonical receipt/refund projections for lifetime
  financials and the Enrolments selector for historical enrolments. Period Reports and
  Enrolments links carry the course ID. Existing purchaser durations remain unchanged.
- Category search preserves sibling ordering; counts explicitly mean directly assigned
  non-deleted courses, including hidden/draft/archived courses. Parent totals do not
  silently include child totals.
- Status changes retain existing catalog services and safeguards. Per-course bulk
  actions are atomic, unavailable IDs are reported, and deleted records reject further
  lifecycle actions. Deletion remains soft and refuses existing learner rights.
- Instructor picker searches now always use the current backend, with cancellation
  and query-specific cache keys. No local cached-title search substitutes for a fresh
  result. The backend's instructor-ownership restriction, assignment exclusion and
  typo/Arabic normalization are preserved.

## Platform overview and financial reconciliation

- The default admin view is the platform overview; `?view=people` retains the existing
  People & Performance view. Workforce/HCM/PMS/Governance were not changed.
- Current learner, approved instructor, non-deleted course, non-revoked/non-superseded
  enrolment, active personal billing subscription and non-revoked certificate totals
  are explicitly independent of financial date filters. Certificates can be expired;
  subscription billing status is not an entitlement decision.
- Current attention queues link to approvals, instructor applications, moderation,
  refunds and pending payouts. Quick actions link to courses, students, enrolments
  and packages.
- Period metrics, revenue charts, product totals and CSV use Reports filters and its
  receipt projection. Export uses the displayed report cutoff. Categories and instructors
  come from real backend choices. Unsupported channel/customer-marketing filters were
  removed. Personal/company transaction scope is supported.
- Net collected subtracts successful refunds once. Gross list value and actual
  discounts describe orders only. Distinct paid-order purchasers are separate from
  paid orders. Charts and product breakdowns explicitly show collected revenue before
  refunds, matching their Reports/CSV counterparts.
- Sales overview now uses the same financial projection, preventing order-linked
  invoices from being counted twice and retaining stored FX/allocation semantics.
  It displays the projection's coverage notices.
- Synthetic visitors, events, coupon activity and conversion figures were removed.
  Funnel analytics explicitly reports unavailable.

## Validation

All Python checks use dummy database settings, disabled dotenv reads and blocked
socket connections; they neither provision a database nor contact shared services.

- `python tools/check_admin_management_offline.py`: 12 tests passed (ownership,
  state/eligibility boundaries, action delegation, live-content publish guard,
  learner-rights delete guard, bulk missing IDs, authorization and financial reconciliation).
- `python tools/check_reports_offline.py`: 10 tests passed (receipt allocations,
  refunds, distinct purchasers, filtering, date cutoffs and CSV precision/safety).
- `python tools/check_instructors_offline.py`: 61 tests passed, including current
  backend picker restrictions, ranking, assignment safeguards and payout protections.
- `npm.cmd run typecheck`: passed.
- Ruff on the changed Python files: passed.
- Oxlint on the changed frontend modules: no errors; six existing
  `react(set-state-in-effect)` warnings in Courses/Reports remain.
- API additions were generated offline; only affected declarations were copied into
  the checked-in contract to avoid unrelated schema reordering.

## Runtime and data-availability blockers

- No authenticated browser or database-backed integration run was performed. An isolated
  PostgreSQL/RLS test environment is still needed to verify real query plans, category
  ordering/visibility persistence, price previews/FX configuration, mutation transactions,
  tenant isolation and all learner-rights/history outcomes end to end. Offline tests
  validate application boundaries but cannot establish database policy/trigger behavior.
- The deployed backend must include the new management and course-price reads and
  updated response fields. Picker behavior was verified against current backend source
  and offline tests, not an authenticated deployed server.
- No authoritative tracked session funnel is connected. Conversion metrics remain
  unavailable until real events and attribution are provided.
- Historical non-GBP subscription/instalment receipts without frozen FX remain excluded
  from known GBP totals and retained in native-currency totals. Paid subscription invoices
  use issue dates because settlement dates/historical plan changes are not stored.
- Token grants without authoritative cash receipts and legacy packages without paid
  orders remain excluded; token spending is never additional revenue. Legacy packages
  without course allocations cannot be assigned to individual course performance.
- Refund timing uses the existing successful-refund/item timestamp projection. Historical
  records were not repaired or rewritten. Supported paid orders, allocated packages,
  subscription invoices and instalments are reconciled within that recorded-data boundary.
- Current operational totals are snapshots, not reconstructed historical states.

The pre-existing staged changes in `backend/core/test_runner.py` and
`tools/harness/pricing_ui_smoke.py` are excluded from this work's commit.

## Runtime compatibility fix

The local backend OpenAPI on port 8000 did not expose `purchasers`, while the
updated dashboard read `purchasers.value`. The dashboard now checks KPI values at
runtime, displays unavailable values without substituting zero or paid-order counts,
and keeps supported figures visible. Incomplete reports display a backend-update
notice and retry action; CSV export is disabled until the response is complete.
Four Node regression tests cover older responses, null/malformed values, real zero,
negative net revenue and complete responses. The local backend must be restarted or
updated to provide the new purchaser metric; no server or shared data was modified.
