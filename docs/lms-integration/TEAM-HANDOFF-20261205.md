# Learning Hub handoff — 5 December 2026

The release baseline is `aiteamKBC/learn_hub` **main**. Fetch the remote at the start
of work: a local branch called main, a cached ZIP, or an old session is not proof
that the checkout is current. Validation evidence is recorded beside this handoff; final deployment evidence is
recorded in [PR #62](https://github.com/aiteamKBC/learn_hub/pull/62).

## Included work and scope

- Previously released course interiors, responsive layouts, instructors, cover
  loading, optional prices, token allocation previews and manual stages remain.
- Course setup adds calendar access periods, inline shared categories/programmes,
  title-prefilled catalogue search and reviewable defaults from available LMS data.
- Coach is the support role. Existing checkout supports course-only or coaching,
  later upgrades, receipt-owned booking links, and refunds that preserve learning.
- The [tokens-first plan](../../reports/خطة%20التعلم%20بنظام%20التوكنز.md)
  is a proposal for approval and phased implementation. Publishing the document
  does not implement or approve its new billing model.
- Source LMS is a separate repository/deployment. Another session's Weekly
  Learning/calendar-week work is outside this Learning Hub release. The pending
  read-only Source export enrichment for tutor/Coach contacts and descriptions is
  also not deployed by this release. Until separately released, only fields already
  exported by the live source can be suggested; missing facts are not fabricated.

Known baseline check: `test_publish_copy_republish_keeps_lecture_keys` in
`apps.catalog.tests.test_catalog.VersioningTest` also fails on unchanged main
`86a8474`: the submitted native organization course remains draft where the test
expects immediate publication. This release does not alter that native approval
workflow. Inspect the current intended approval policy before changing it. The
separate discovery-seed check passes on the clean baseline database. An interrupted
broad run and a shared-database reference-tier collision are not passing evidence;
release checks use a dedicated local test database, and the new tier fixture is
repeatable under `--keepdb`.

## Prompt for the next teammate

```text
You are working on Learning Hub: aiteamKBC/learn_hub.

1. Establish a current, clean baseline before implementation.
   Read the applicable AGENTS.md, README, this handoff, and the tokens-first plan
   in reports/خطة التعلم بنظام التوكنز.md. Read relevant research notes too, but
   verify their findings against current code. Historical session assumptions may
   describe older code. Inspect git status, remotes, worktrees, and local commits.
   Preserve all existing changes. Do not reset, clean, stash, overwrite, force-push,
   or merge a stale feature branch wholesale. Keep old work in its existing folder.

   In a verified clean checkout of this repository:
     git fetch origin
     git switch main
     git pull --ff-only origin main
     git rev-list --left-right --count main...origin/main
   Require 0 0 and a clean status. If main diverged, stop the checkout operation,
   preserve it and use a separate clean checkout from origin/main. Do not repair
   divergence by discarding work. Record the actual main SHA, then create a new
   focused branch from origin/main, for example:
     git switch -c feature/tokens-phase-1 origin/main
   Work on that branch. Main is the shared baseline and merge target.

2. Confirm plan approval and the phase to implement. Do not treat this handoff
   as automatic approval of every proposed business rule. Reuse working wallets,
   pricing screens, LMS drafts and purchase flows. Do not rebuild them blindly.
   Source LMS is a separate project; do not merge unrelated work from it.

3. Implement the approved tokens-first plan phase by phase:
   business rules/migration map; token value and wallet ledger; verified activity
   metrics and tariffs; versioned course/Section/bundle pricing; learner PAYG and
   Coach; company treasury, seats and email allocations; isolated end-to-end test.
   Separate money-to-token top-ups from activity-to-token tariffs. New token-only
   offers must not derive their token price from a cash tier. Keep old cash receipts,
   refunds, paid seats, access expiry and progress valid. A displayed estimate is
   not an authoritative billing metric. Missing metrics require review.

4. Charge an unowned activity once at deliberate Start, with a visible price,
   atomic debit plus entitlement, durable idempotency and correct user/company
   ownership. Replays/retries must not charge twice. Section and full-course upgrades
   must account for eligible owned content without duplicate or negative charges.
   Do not let an organization seat grant all paid content before spending tokens.
   Do not fall back to an employee's personal wallet when company funds run out.
   Coach remains optional at purchase or later, with server-priced entitlement
   and private booking links supplied by reviewed LMS data.

5. At each phase, run relevant arithmetic, database/API, authorization, concurrency,
   integration, UI, responsive and regression checks. Record exact commands,
   results and limitations. Fix required failures before the next dependent phase.
   Verify the actual test database and external-service mocks first: backend/.env
   in a teammate's checkout may point at live shared data. Never run mutating tests
   against it. Use isolated fixtures, test wallets and sandbox payments. Do not
   charge real people, send real mail, or create Teams meetings for tests.

6. Re-fetch main before review. Reconcile intervening changes deliberately and
   rerun affected tests after conflicts. Submit a focused PR with migration,
   compatibility, tests and rollback evidence. Merge through normal checks. Publish
   or deploy only with explicit owner authorization; verify main and deployed SHA.
   Do not claim a stale branch is up to date or a mocked test proves live behavior.
```

## First rehearsal after the approved implementation

In isolated test data: configure token value, configure activity tariffs, review
measured course quantities and a draft bundle discount, publish the test offer,
top up a test learner, start an activity twice, buy its Section, then upgrade to
the course. Verify the balance, receipts and owned content after each action.
Repeat with and without Coach and with a company seat budget. No real payments.

## Final release check results

See COURSE-SETUP-RELEASE-VALIDATION-20261205.json. New settings/defaults: 20/20
pass. Shared checks: 206 run, 183 pass, 23 errors matching unchanged main exactly
(case and exception). These include three missing fakeredis prerequisite errors and
20 native publication-fixture errors. A separate unchanged-main publication test
also fails. These results are not a fully green database suite; do not weaken the
publication rules or hide the failures to make the report green. Reconcile the
fixtures with the intended current workflow and provide the test dependency before
claiming those existing cases pass. Frontend build/typecheck, lint, Ruff, formatting,
no migration drift and the isolated built-UI acceptance pass. GitHub backend,
frontend and secrets checks are required before merge and deployment.
