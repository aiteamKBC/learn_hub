## Applied missing course artwork — 3 December 2026

- Four unavailable Source covers replaced with ImageGen Evidrise artwork: PMP, PMO, Project Planning and Control, and Managing Successful Programmes. Scope is the 51 courses returned here; the other 47 working covers were preserved.
- Originals and exact prompts: `output/evidrise-missing-covers-20261203/`. Source modules use the existing stable curriculum module-cover upload route, with private Source objects and fresh authorised media grants.
- Updated the four Source cover fields and refreshed only their production/local catalogue image references. All other Source module fields, unrelated course images, commercial settings and local edits were checked and preserved. Private before-state backups remain outside the checkout.
- PASS: four real Source cover grants and served image checksums; four production and four local cover responses; new artwork decoded in the actual production/local admin catalogue (14 checks). No Source authenticated Module Builder screen inspection, purchase or learner-progress test.
- Artwork and data are applied live. No application code commit, push, deployment, `.env`, permission or Teams changes in this task. The previous catalogue UI/lazy-loading implementation remains local.
- Teams baseline / expanded checks: NOT REQUIRED. Live Teams: NOT RUN. Evidence: `docs/lms-integration/EVIDRISE-COVERS-20261203.json`.

# Continue the authoritative LMS integration

## Validated local catalogue and loading update, 3 December 2026 — NOT DEPLOYED

The owner requested Module Builder style cards, original/slanted covers, coloured
labels, Upcoming discovery without Bunny, ended+Bunny Recorded filtering, and
selection-driven course/week/activity loading. A complete repository-independent
[Lovable prompt](LOVABLE-MY-LEARNING-PROMPT.txt) is ready for the owner's parallel
learner design work. The full learner redesign awaits that export.

The focused candidate is ready at `http://127.0.0.1:5187/console/courses?tab=lms-content`
with the isolated backend at8018. It has not been committed, pushed or deployed;
the current live release remains PR48/main2e27d3c7. Do not imply these new UI/API
changes are on the Hostinger site. Keep the current branch and unrelated WIP.

Source dates use Europe/London. Any future teaching/module start is Upcoming,
even without sessions, activities or Bunny. Started courses still require the
verified Bunny proof for discovery. Past end+Bunny is Recorded; an active start/end
window+Bunny is Live & recorded. Classification does not bypass publication or
sale readiness. The actual isolated catalogue returned51 references,27 Upcoming.

Four Source cover blobs returned404. Their exact originals were recovered from
the Source's public20261113 cover manifest, with matching SHA256 and valid WebP
decoding. Twenty other original cover grants returned usable image headers.
The four static recoveries apply only while module identity and canonical Source
URI match; a new Source image leaves the exception automatically, and custom
local images remain intact. Source files, permissions and database were not changed.

Learner GET `/learning/lms/{access_id}?summary=true` returns week counts without
activity arrays. The existing default full-outline response remains compatible.
The new paged `/weeks/{week_id}` read uses existing ownership/sold-selection/removal
rules and does not touch progress. The UI expands one week, loads only the selected
activity/resource, cancels obsolete reads, and avoids activity refetches when
changing resources. The admin preview puts media before collapsed notes, keeping
the original table/image formatting.

Validation:110 feature/shared-consumer tests passed, then11 overlapping final
date/catalogue cases passed after the final timing refinement. TypeScript/Vite,
focused oxlint and schema-drift checks passed; three existing frontend lint
warnings remain. Six browser acceptance groups passed, including real local
catalogue/compact Source metadata and four original images, plus controlled API
responses for pagination/cancellation/locked-content tests. No real purchase,
progress submission or live Teams action was exercised. Teams checks were not
required. An existing pending-payment fixture's missing Source read mock was
reproduced on the pre-edit service and repaired without weakening its assertions.

[Local evidence](CATALOGUE-LAZY-LOCAL-20261203.json) includes exact candidate hashes
and validation limits. The private allowlist/baselines/scripts are in
`tmp/lms-catalogue-20261203/`, excluded from Git. Use that explicit candidate;
never publish all modified/untracked files. Production data was read only.

## SharePoint video repair, 3 December 2026

The owner explicitly requested copying the affected SharePoint videos to Bunny.
Three distinct MP4s in Managing Successful Programmes and Risk Management are now
ready in the existing main-library collections and bound on live LearnHub through
three scoped protected asset replacements. Original asset IDs and all other
activity fields/OTJ rules are retained. Exact Graph identities, source versions,
sizes and both file edges were verified; same-named files were kept separate.
No Source file, curriculum, database or Microsoft permission was changed.

Actual HTTPS admin learner previews passed for all three signed Bunny resources:
beginning playback, a decoded end frame, matching file duration, and playback-driven
timer start/pause. No Microsoft playback requests, browser exceptions, application
5xx or learner-state writes. Thirteen protected learner/payment/pricing/tutor
datasets matched the pre-change hashes after browser acceptance. Visibility and
publication remained unchanged. Periodic Bunny inventory timestamps advanced
independently and were recorded, without resetting them.

This is an asset/data repair, with no new application release: live code remains
PR48/main `2e27d3c739253c43fd7be279a7295593170314ff`. Teams checks were not
required. The copies are pinned protected exceptions, not a new curriculum mirror
or automatic Microsoft-to-Bunny import service. Other SharePoint hyperlinks in
reading text, including MP3 references, were inventoried only and were not part of
the three video-material replacements. Do not claim all external links migrated.
Private source identities and operation journals are excluded from Git under
`tmp/sharepoint-bunny-20261203/` and backed up on the destination server.
See [repair evidence](SHAREPOINT-BUNNY-20261203.json).

## Deployed admin authoring update, 3 December 2026

The authoring update is merged as PR48 and deployed to Hostinger at `2e27d3c739253c43fd7be279a7295593170314ff`. Exact candidate and merged-main backend/frontend/secrets CI passed, followed by the existing updater and eight actual HTTPS browser acceptance groups. All 24 application hashes and three services were verified. Fourteen protected learner/payment/pricing/local-content datasets remained unchanged. No migration or Source mutation. Live admin: `https://learnhub.abcsolutions.ai/console/courses?tab=lms-content`; isolated local review remains at port 5187/8018.

- Per-type learner text fields, duration/completion controls, protected-field comparisons and individual restore; assignment topic edits retain Source topic identities and requirements.
- Add local weeks, reading/video/audio/presentation/quiz activities; rename/reorder weeks, reorder or move activities. Source additions continue to arrive. Local activity IDs remain subject to purchased selections.
- Add/remove questions and options, set correct choices/points, and select uploaded quiz images. Edited assessments use the existing native grader; past attempts keep their original snapshots. Images still used by a quiz cannot be detached.
- Add/replace private LearnHub resources (PDF, DOCX, PPTX, PNG/JPG, MP4, MP3/WAV, up to 50 MB). Original LMS resources stay linked to Source. No automatic curriculum/media mirror or Source upload.
- Actual Source assignment topics, KSBs and reflection requirements appear in the learner demo, with the existing pure submission checks. Demo attachments and coaching are not treated as verified learner evidence. No saved submissions, progress or charges.
- Freeze protects text/assessment definitions, not immutable Source file bytes. Re-saving a frozen activity preserves a separate base so local edits can be reset.

Validation: 102 shared feature/consumer tests passed; 32 final authoring/review regressions passed after the final changes, including the additional readiness regression. Production frontend build (including TypeScript) and lint pass. Actual local browser checks cover creating a private week/quiz, options, 100% demo grade, reopening/comparison, Source assignment requirements/checks, and mobile layout. Private cloud storage tests use a controlled adapter; no new live cloud upload was performed. No migration or Source Teams change. Evidence: [ADMIN-AUTHORING-20261203.json](ADMIN-AUTHORING-20261203.json).

The older deployment and kit records below are historical; the PR48 release above is the latest verified destination deployment.



Latest observed Source release: PR934 /942a984c, CI/CD46950900358 completed
successfully, including monitoring. Actual HTTPS acceptance passed all28 repaired
legacy grants and both complete PDF originals. LearnHub's final preview selection
refresh fix and clear freeze label are included in the updated PR47 candidate.
Its exact new CI/Linux checks and Hostinger update remain required.

## Latest verified deployment, 2 December 2026

The requested Bunny/admin/media/preview repairs are deployed and observed.
LearnHub PR47/main/live:1d764bcfb20a9a4c5337fa1952ad4e1c121c368d on the existing
Hostinger site. Source PR934/main/live:942a984c362b728f83fbe7aa236a2b8ff70506e0,
CI/CD46950900358 passed all checks, rollout and monitoring. Source HTTPS acceptance
verified all28 legacy grants and both complete original PDF grants. No curriculum,
student or material file mutation/clone; reader code only.

88 destination regressions,68 hermetic shared Source tests,13 actual production
browser checks, demo/late-Bunny-SDK and Source-selection-refresh checks pass.
All40 deployed code hashes,3 active services, RLS and unchanged protected data were
verified after browser acceptance. No real learner attempt, progress/token write,
price change or course publication was made.24 Bunny-qualified courses are in the
admin catalogue; publishing and actual pricing remain the administrator's choice.

The existing `bash /root/deploy-learnhub.sh` completed with zero migrations and
backup `/var/backups/learnhub/20261202T195530Z-f0d0b6f1`. Do not rerun old one-shot
setup or superseded merge helpers. Normal local branches/indices and unrelated WIP
were preserved. The private5187/8018 preview contains these changes; normal5173/8000
launchers were not changed during this release.

See [production evidence](BUNNY-ADMIN-DEPLOYMENT-20261202.json) and [current roadmap](ROADMAP.md).
Older release boundaries below are historical and superseded by this section.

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
