# Admin Instructor Management — 2026-11-29

Branch: `enhance_diaa`.

## Implemented

- All instructors now defaults to approved/teaching-suspended profiles. Account suspension is displayed separately, active KPIs require an active shared account, and pending/rejected applications live in Applications. Student counts deduplicate learner identities across courses and personal/company enrollments; they are all-time counts, including historical enrollment statuses, on nondeleted assigned courses.
- Applications and Invitations have server-side search, status filters, empty/error/loading states and filtered CSV exports. Removed silent 200/100-row truncation from those lists and 5,000-row truncation from instructor export. Outstanding invitations include expired rows; accepted/cancelled history is selectable.
- Existing Overview, Courses, Permissions, Earnings and Payouts tabs remain. Overview separates account/teaching status and base/effective commission. Permissions edit configured values while showing effective policy, preserving inherited course limits. Payouts use the canonical balance/reconciliation safeguards and identify the latest-30 history limit with links to full payout management.
- Course assignment uses a server-side marketplace search (50 matches per query) and persistent multiple selection (up to 50). The catalog assignment service validates all selected courses, locks profiles/courses in a stable order and saves atomically. Existing assignments cannot be overwritten by an add operation; edits require an existing assignment. The last course instructor cannot be removed. Assignment audits record before/after edit, visibility and revenue-weight values.
- Revenue allocation remains the existing normalized weight calculation: all-zero weights split equally, otherwise each weight is divided by the total. No existing weight or commission was migrated. The preview uses canonical payouts rate selection, allocation and amount calculation, displaying allocated revenue, effective instructor commission and platform remainder for an undiscounted GBP list-price marketplace sale. It does not claim to predict coupon, subscription, token or discounted sale outcomes.
- Commission changes, application approval/rejection, resend/cancellation and teaching suspension have explicit confirmations. The instructor screen no longer exposes global account deletion. Teaching suspension updates only the instructor profile; learning, company roles, certificates, courses and historical financial rows remain intact.
- Studio marketplace editing requires an active, approved instructor. Inbox, grading and course discovery exclude inactive/unapproved teaching links while retaining separately authorized company access. Publishing now honors the existing publish-without-review permission in the canonical catalog service; company review is unchanged. Coupon, course-limit and DRM guards remain server-side. Certificate template editing/selection now also enforces the certificate permission.
- Invitation creation validates/normalizes email and serializes by normalized email using a transaction-scoped PostgreSQL advisory lock, including when no invitation row exists. Duplicate outstanding invitations return a conflict and require explicit resend/cancel. Resend/cancel/accept recheck locked state. Acceptance verifies stored expiry, revision, matching active identity and teaching status, consumes only the named invitation, preserves existing commission and reuses the signed-in account. Resend invalidates earlier tokens. First-send legacy row-backed links remain valid; rowless links and previously resent legacy links require resend. Acceptance and teaching-state changes are audited.

## Verification

`tools/check_instructors_offline.py` disables dotenv loading, uses Django's dummy database backend and blocks socket connections. Its focused tests cover allocation rounding/caps, effective rates, invitation lifecycle/duplicate prevention/identity reuse, safe assignment rejection, teaching suspension isolation, unique-student SQL against disposable in-memory SQLite, publication/certificate/DRM/coupon/course-limit permissions and existing commission guard regressions.

- Focused offline suite: 57 tests passed, including configured-permission inheritance and existing payout safety regressions.
- TypeScript, scoped Oxlint, scoped Ruff and production frontend build passed.
- OpenAPI was generated offline; only instructor-related generated declarations were merged into the checked-in schema to avoid unrelated existing schema drift.
- No schema change, migration execution, shared-database write, real email or payment was performed. Existing staged `backend/core/test_runner.py` and `tools/harness/pricing_ui_smoke.py` are excluded from this work.

## Remaining acceptance and limits

- PostgreSQL transaction rollback/concurrent invitation acceptance, advisory locking and RLS need integration verification on an explicitly authorized isolated database. Mock/unit tests and SQLite query checks do not establish those guarantees at runtime.
- Live browser, mobile/accessibility interaction and real multi-role sign-in acceptance were not exercised against a running backend. No live email delivery or payment provider test was attempted.
- Existing post-commit email delivery remains in use. This change does not add a durable email outbox/delivery-state schema; delivery failures require an explicit resend after checking the provider. Historical duplicate invitation rows are not cleaned up automatically.
- Application/invitation lists and exports return all matching rows rather than silently truncating. Cursor-paginated application/invitation UI and streamed exports may be needed for very large installations.
- Financial previews reflect current rules and assignments, not a locked future sale quote. Existing sale snapshots, ledger history, payout holds/reservations and execution services remain authoritative.


## Local picker follow-up

The reported non-filtering picker was traced to a stale local Django `runserver --noreload` process: live OpenAPI on ports 8000 and 5173 exposed no picker query parameters and no bulk assignment endpoint, despite the updated frontend. Restarted that verified development process using its existing options. The proxied live OpenAPI now exposes `q`, `user_id` and the bulk endpoint. No authenticated mutation was used to verify this.

The picker now hides old matches during the debounce interval, and damaged range/status punctuation was corrected. Added focused picker search/exclusion and whitespace-query regressions. Verification: 59 offline tests, TypeScript, scoped Ruff and Oxlint pass. Restart the backend after subsequent Python changes while running with `--noreload`; refresh/reopen the dialog to discard previously cached responses.


## Picker responsiveness follow-up

Local logs showed successive course-picker requests during typing and a separate instructor-detail request taking 5.4 seconds / 21 queries. The picker now warms its instructor-scoped first page when Courses is visible, cancels superseded fetches, and reuses fresh results for 30 seconds. A fresh unfiltered response with fewer than the server's 50-row limit is complete and can answer narrower searches locally. Full 50-row pages, absent/expired/invalidated snapshots continue to use server-side search, preserving access to courses beyond the first page. Debounce reduced to 150ms. Assignment mutations still invalidate instructor queries and the server remains authoritative on save.

Five Node offline regression tests cover complete/incomplete/expired/empty snapshots and server-equivalent query length. TypeScript and scoped Oxlint pass. This improves repeated typing and dialog opening; it does not claim to remove remote-database latency from the initial detail load. No shared database, schema, email or payment changes.


## Smart course search

Course titles now support unordered query words, prefixes/substrings, accent/punctuation normalization, Arabic diacritics/alif/yaa/taa-marbuta variants, and one insertion/deletion/substitution/adjacent swap for query tokens of four or more characters. Every query word must match; exact and phrase matches rank ahead of fuzzy matches. This is deterministic title matching, not semantic AI or translation.

The same fixture cases run in Python and TypeScript so fresh complete-result caching preserves server ranking. Server searches stream only authorized, unassigned marketplace course metadata and retain the best 50 matches; matching is not limited to the first page. No extensions or schema changes. Large catalogs may eventually need a separately approved search index: tolerant server searches scan eligible titles, while small complete catalogs retain the fast client cache path.

Verification: 61 offline Python tests, 17 Node search/cache tests, TypeScript, scoped Ruff and Oxlint pass. Existing no-real-email/payment/shared-database-write restrictions remain in place.
