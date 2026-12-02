# Continue the authoritative LMS integration

Read [ROADMAP](ROADMAP.md), [AUTHORITATIVE-CONTENT](AUTHORITATIVE-CONTENT.md), current Kits01–06 and the linked acceptance receipts. Kit00 and older dated production/night receipts are historical; they must not reinstate full curriculum copies or the four-material scope.

The user explicitly authorised implementation, configuration and server deployment. Continue without repeating those questions. LMS is read-only. Local marketing/rights/student results belong to the destination. No source student account, table or curriculum copy.

## Releases

Source main/deployed: 06b5c93d53f36873eeb87198894cb44dd373f6bd, PR904, CI/CD46778898411 success. This includes the previous delivery PRs902/903. The mutable staging image, exact-green-main freshness guard and calendar release gates remain in use. Both day/night services carry the same six export refs; intentional daytime zero desired counts at night are not failures. No scaling/routing/business setting changes are needed.

Destination deployed foundation: b2adc0929e1c3ab8be1869a5e825c49d9291b687, PR37, green CI. All399 references and metadata-only descriptors are active;272 initial course/category mappings and236 programme links. Listings were hidden at activation, with no real grants/attempts. Source credentials enabled locally and server-side. Source bearer expires8 December2026 at19:03 Cairo; renew its pinned references on both source day/night and destination together, keeping AWSCURRENT/business settings intact. After credential rotation, sync_lms_source --full refreshes the credential-bound cursor safely.

Destination delivery release contains learning0010 (one AddField), scoped playback and same-group reschedule review. Check the delivery release record and server health before deciding whether a deployment is pending. Apply only the reviewed additive migration to the verified project database, using owner; runtime remains lms_app. Server: /var/www/lms-demo, services lmsdemo-gunicorn/celery/celerybeat. Deploy merged green main with bash /root/deploy-learnhub.sh, preserving current environment.

## Verification and limits

Source55 tests and deployed HTTPS/media boundaries pass. Foundation browser and delivery browser acceptance use actual source resources with synthetic accounts ONLY in local workspace_review Postgres. Another learner404, Recorded cannot join live, no fabricated attendance or source learner writes. Review screenshots privately; signed links and account cookies stay outside Git.

Run checks through tools/run_check.py with quiet logs. Focused integration/API/RLS/query tests and frontend lint/types/build cover the release. Previous whole-suite baseline is not green:683 tests,10 failures,73 errors,1 skip, versus652 baseline tests,8 failures, the same73 errors,1 skip. Three newly found routing subtests were fixed and independently passed. Do not hide baseline failures or rerun expensive unchanged checks without cause.

Formal monthly assignment definitions are deployed in Source PR904: reflection, actual programme KSBs, authored topics/resources and the pinned monthly policy engine. Destination student work, private uploads, local coaching, staff review and history have passed actual browser acceptance but are pending the destination work release and learning0011. See WORK-RELEASE-20261202.md. Remaining outside this release: generic non-assignment evidence/review, verified attendance, official OTJ/certification and explicit partial-stage/lecture/token mappings. Do not accidentally include all local content_export files in another source patch.

## Shared workspace

Never switch/reset/clean/stash branches or create worktrees. Source teammates may advance the local HEAD; preserve their work. GitHub API publishes only the reviewed file delta from current remote main. Exclude BunnySource*/bunny_collections.py and its stopped milestone, environment files, tmp/output/logs/profiles. models.py is composed from the clean base plus LMS imports so stopped Bunny model changes are not released. Do not run concurrent DB tests on the same test database.

Normal frontend5173/backend8000 use the shared project database; no synthetic E2E there. Isolated frontend5187/backend8018 use workspace_review127.0.0.1:55440, mail console and source-only network opt-in. Verify PID/command before restarting a local server. No Source Django startup with live DB credentials; independent psycopg READ ONLY only.


## Verified delivery deployment

Destination PR38 is merged and deployed: `8340dc42c4658fb12f0be1510840c176adbe6dab`, with green backend/frontend/secrets CI. learning0010 is applied; the affected table backup was verified and existing data signatures were unchanged. All three services are active. Production, localhost5173 and127.0.0.1:5173 return200 for root/health/readiness and401 for unauthorised learner/staff APIs. Server-to-source delivery reads38 real sessions. There are399 references,272 active mappings,236 programme links,272 category links, zero full curriculum copies and zero source learner rights in production.22 unedited hidden delivery types were refreshed; manually edited/public mappings were preserved. See [deployment receipt](DELIVERY-PRODUCTION-20261202.json).67 focused tests, clean release checks and both final browser journeys pass. No production synthetic learner/payment/attempt was created.
