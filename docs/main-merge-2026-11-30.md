# Main-preferred merge — 2026-11-30

The user requested all incoming `main` changes after reviewing the conflicts and
tradeoffs. Incoming merge head: `5a6c3b0176e18846075cc2d25c08fa8e81f45bba`.
First parent: `72c575f` on `enhance_diaa`.

All 44 automatically merged incoming changes were retained. The eight conflicted
files were resolved in favour of incoming conflict blocks. Existing non-conflicting
branch changes remain; this is a merge, not a reset of the branch to main.

Compatibility repairs retain the incoming features:

- Restored main's corporate offering helpers used by its catalogue filtering code.
- Retained required console availability/eligibility response fields alongside
  incoming recording-source thumbnails, so existing API consumers still work.
- Matched the console tab icon condition to main's `company` tab.
- Connected the incoming learner certificate illustration to its logo import and
  real signed-in recipient name.
- Regenerated OpenAPI types offline for the combined API, and retained all file/PDF
  exceptions in the API contract test.

Verification:

- Frontend TypeScript: PASS.
- Ruff check for resolved Python files: PASS.
- Conflict marker scan and diff whitespace check: PASS.
- Previous B2C component contracts: 9/10 PASS. The configured-template preview test
  fails because main restores the static certificate illustration.
- Previous B2C backend regressions: 11 tests run, 5 error reports (including two
  subtest errors). These reference the removed `_personal_delivery` and `_border`
  helpers. This suite is NOT passing and has not been weakened or deleted.
- Merge checkout/API-contract tests: 7/7 PASS after retaining the PDF exception.

Known impact: main's catalogue again derives delivery from corporate offerings and
reviewed recording sources; it no longer preserves the prior B2C-only filter fix.
The learner certificate preview is again an illustration rather than the configured
PDF. Main's PDF layout and Reports chart wording/formatting are retained. The earlier
B2C completion report describes the pre-merge commit and is not full acceptance of
this merged state.

No live API, database write, migration, recording import, seed, payment, browser
acceptance or full test suite was run. `catalog.0010_recordingsource` is included but
not applied or checked against the shared database. Incoming catalogue queries need
that table at runtime. Deployment/runtime acceptance remains pending.
