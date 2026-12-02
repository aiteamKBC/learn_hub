# Continue the authoritative LMS integration


Latest observed Source release: PR934 /942a984c, CI/CD46950900358 completed
successfully, including monitoring. Actual HTTPS acceptance passed all28 repaired
legacy grants and both complete PDF originals. LearnHub's final preview selection
refresh fix and clear freeze label are included in the updated PR47 candidate.
Its exact new CI/Linux checks and Hostinger update remain required.

## Latest task status, 2 December 2026

The latest repairs are verified locally:88 LearnHub feature/shared tests,68
Source reader/shared hermetic tests,13 admin browser checks,5 learner demo checks,
and2 actual audio/Bunny playback timer checks. Both damaged PDFs have exact
complete originals with every page verified (10 and26 pages). All28 legacy file
grants resolve through the changed Source helper. No Source database, curriculum,
student or storage file was changed.

The user explicitly ordered all repairs before publishing. Source PR934 contains
only4 read/export reader/test files on the existing integration branch; no Teams
files. LearnHub PR47 is being updated with the complete repaired candidate. Normal
working branches and indices stay untouched; preserve unrelated WIP. The old0aa
checks are green but cannot approve new code. Require the new exact checks.

Production LearnHub is still last verified atbf938956. Deploy Source checked main
through its existing CI/CD, verify actual new grants, then the checked LearnHub
main using `bash /root/deploy-learnhub.sh`. Never bypass freshness/calendar,
main/check, data-fingerprint or rollback gates. Hostinger prerequisites (LibreOffice,
four selected Bunny references and24 qualified courses) are already prepared at
`/var/backups/learnhub/bunny-pr47-preflight-20261202`; do not rerun one-shot setup.
Rerun the new candidate's private Linux preflight; olda792 evidence is historical.

Local preview is5187/8018 on isolatedworkspace_review; normal5173/8000 untouched.
No production course prices/publications, learner attempts or purchases were made.
No extra agents were authorised. See the current media and deployment receipts.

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


## Admin update deployed ? 2 December 2026

User explicitly authorised DEPLOY IT, clarified this is an update of the existing
Hostinger LearnHub site, and requested its existing single-command updater. Destination
PR46/main/deployed bf938956ba8446ab7414f9db635ec02c2c500e36 was applied with
`bash /root/deploy-learnhub.sh` on 72.62.133.105. No new installation, migration or
configuration change. Before/after/post-refresh/post-browser protected row signatures
and the environment hash match; all three existing services are active.

The separate Source read interface is PR928/main 0951c9a20ace8debe88043b02b3890f6ff45cd25;
its existing CI/CD46897501349 completed successfully, including schema/calendar guards,
healthy services and post-deployment monitoring. No Source hosting/settings/scaling were
changed manually. Actual HTTPS acceptance returned 399 references, 236 native present
modules with aggregate learner totals, 54 with verifiable teaching dates, and the current
original cover image. 36 legacy references retain unavailable Source learner counts.

Production browser acceptance passed source hierarchy/title/teaching filters, real learner
totals, original covers, full-page weeks/content, stateless native quiz grading, pricing/
display, desktop/mobile/dark, no overflow or exceptions/5xx. Production acceptance did not
publish courses, purchase, join sessions or write attempts/progress. Local save/publish/hide
was already verified in isolated Postgres. External video/provider rendering is verified;
this does not prove playback of every Source resource.

[Production receipt](ADMIN-REVIEW-PRODUCTION-20261202.json) supersedes the local-only
status in the earlier review record. Normal localhost5173 remains on the pinned PR45
archive; the new local review remains available on5187. No local branch/HEAD changed.
User will review admin before requesting the learner journey. Do not auto-publish listings.
