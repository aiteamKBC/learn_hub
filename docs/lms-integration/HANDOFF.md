# Continue the authoritative LMS integration

Read [ROADMAP](ROADMAP.md), [content agreement](AUTHORITATIVE-CONTENT.md) and the latest linked release receipts. The user authorised implementation/configuration/deployment. Do not repeat permission questions or reinstate the old four-material/full-snapshot pilot. Content stays Source-authoritative; local presentation, commercial rights and learner work stay in the destination.

## Current release boundary

Source PR905/main/deployed `fc73002aa6fd54f22748eac0eb91d6c85f236136`, CI/CD46788741777 and monitor46790967696 passed. Source61 hermetic tests and actual HTTPS/media/work/reflection read acceptance passed. Preserve its mutable-image freshness/calendar gates, all six day/night export refs, scaling, routes and business settings. No Source changes are needed for scoped sales.

Destination deployed PR43/main `3be7ba4c240c27024749e5ccdfbff273dcde1b75`, through catalog0016, commerce0015 and learning0014,11 learner FORCE RLS tables. Reviewed learning/commerce/catalog backup, unchanged previous data signatures, three active services and production/local/source/storage checks PASS. [Production receipt](SCOPED-SALES-PRODUCTION-20261202.json), [schema receipt](SCOPED-SALES-SCHEMA-20261202.json). All planned Source-integration slices are implemented/deployed; existing unrelated native payment-provider work remains separate.

Actual Source browser acceptance: create10-token reading offer -> learner buys -> staff revises sold offer to20-token quiz -> old rights/notes retained -> same-history30-token full upgrade; exact60-token debit, unpaid/other-user404, desktop/mobile/dark, no overflow/exceptions/5xx. Native ledger callbacks are synthetic isolated checks, not real funds.93 focused tests, frontend types/lint/build and clean exact-tree checks pass. Historic whole-suite failures remain recorded below.

## Isolation and workspace

Normal8000/5173 are pinned to the private clean PR43 archive, reading the shared project database. Isolated development8018/5187 uses workspace_review at127.0.0.1:55440 and console mail. Verify PID/command before any restart. Never create synthetic learners/wallet credits or invoke fake settlement on shared Neon/production. Source SQL is independent psycopg READ ONLY, never Source Django startup with live DB credentials.

Never switch/reset/clean/stash branches or create worktrees. Destination branch remains khaled-ashraf-changes at7f19fccadcde475cba45a4209f0c86e302af5bfb. Source coauthors can advance its working HEAD. GitHub Git Trees publishes only reviewed exact deltas from current remote main. Exclude stopped Bunny models/collections/milestone and all env/tmp/output/log/profile files. Compose catalog/models.py from the clean local base plus BOTH lms_models and lms_offer_models imports. Generated catalog0016 must contain only LmsTokenOffer, no Bunny models.

Run checks through tools/run_check.py; do not run concurrent tests on the same isolated test database. Historic whole-suite baseline:683 tests,10 failures,73 errors,1 skip. Focused release passes do not replace that result. Use the new source-specific token purchase routes; generic native lecture token unlocks and real fixed-instalment provider collection are pre-existing unfinished native features.

Server /var/www/lms-demo, services lmsdemo-gunicorn/celery/celerybeat, proxy OpenLiteSpeed. Deploy exact merged green main with bash /root/deploy-learnhub.sh after additive owner schema/verified backup. Runtime stays lms_app. Source bearer expires8 December2026 at19:03 Cairo; any later rotation must align both Source day/night refs and destination while preserving AWSCURRENT/business settings, then refresh the credential-bound discovery cursor with a full sync.

Normal backend launcher46820 and frontend26532 were started from the private clean-scoped-release-verified-v2 archive after the shared destination schema application. Verify actual listener PID/command before restarting; the backend launcher can spawn a separate Python process.


Direct test workspace entry is deployed in PR45/main b081b23a2057f9fb00c250704848402e2e39b96f. The owner explicitly requested removing private activation while testing. LEARNHUB_WORKSPACE_PREVIEW_PUBLIC=1 is active on the test server and locally, with preview enabled, console mail and test Stripe. Anonymous role selection is intentionally available for the nine existing fixed demo identities; protected APIs still require their real sessions/roles/CSRF/RLS. Fresh direct console links and admin -> personal learner -> admin switching pass actual production browser acceptance. Disable public entry to restore private activation, or disable preview to restore normal production login. See WORKSPACE-DIRECT-PRODUCTION-20261202.json.

The full-page LMS editor request was explicitly stopped before this release. Its local catalog/lms_review*.py and lms_management.py plus the lms_sources/lms_offers refactor are untested WIP and were excluded from PR45. Do not publish them incidentally. Normal8000/5173 now run the clean-workspace-direct-release archive (backend launcher44452, frontend50140; verify actual listener PIDs). The local branch remains unchanged.


## Resumed admin review ? current local work

The user resumed the previously stopped full-page editor and requested a calm, readable
admin first, using Source types/data rather than its authoring UI. The earlier WIP warning
above describes PR45 only. The new implementation, exact release boundary, verification
and remaining Source HTTP acceptance are recorded in [ADMIN-REVIEW-20261202](ADMIN-REVIEW-20261202.md).
No new deployment has occurred. Preview is 5187/8018 with isolated workspace_review.
Normal5173 and production remain on PR45. Never publish all modified/untracked files;
use the explicit admin allowlist and review the new Source aggregate/cover endpoints.
