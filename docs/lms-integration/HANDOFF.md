# Continue the authoritative LMS integration

Read [ROADMAP](ROADMAP.md), [content agreement](AUTHORITATIVE-CONTENT.md) and the latest linked release receipts. The user authorised implementation/configuration/deployment. Do not repeat permission questions or reinstate the old four-material/full-snapshot pilot. Content stays Source-authoritative; local presentation, commercial rights and learner work stay in the destination.

## Current release boundary

Source PR905/main/deployed `fc73002aa6fd54f22748eac0eb91d6c85f236136`, CI/CD46788741777 and monitor46790967696 passed. Source61 hermetic tests and actual HTTPS/media/work/reflection read acceptance passed. Preserve its mutable-image freshness/calendar gates, all six day/night export refs, scaling, routes and business settings. No Source changes are needed for scoped sales.

Destination deployed PR42/main `7b0f4a67754d3dd335355c35ffa77c78f166deaa`, through learning0013,10 learner FORCE RLS tables. All three services and production/local/source/storage acceptance pass. Previous releases: foundation PR37, delivery38, monthly work39, reflection40, attendance41, achievement42. Their receipts are historical evidence, not pending tasks.

Kit07 explicit Source activity/token/stage purchases are implemented locally. Actual browser selection ->10token reading ->revised20token quiz ->30token full upgrade retains one history and notes; other-user/unpaid404, mobile/dark and no overflow/exceptions/5xx pass. Synthetic local stage callbacks validate exact IDs and eventual full access; no funds were collected. catalog0016, commerce0015, learning0014 are applied ONLY to isolated Postgres. Final regression/clean exact-tree review and production rollout remain pending. Do not load this schema-dependent code into shared Neon before owner application.

## Isolation and workspace

Normal8000/5173 are pinned to the private clean PR42 archive, reading the shared project database. Isolated development8018/5187 uses workspace_review at127.0.0.1:55440 and console mail. Verify PID/command before any restart. Never create synthetic learners/wallet credits or invoke fake settlement on shared Neon/production. Source SQL is independent psycopg READ ONLY, never Source Django startup with live DB credentials.

Never switch/reset/clean/stash branches or create worktrees. Destination branch remains khaled-ashraf-changes at7f19fccadcde475cba45a4209f0c86e302af5bfb. Source coauthors can advance its working HEAD. GitHub Git Trees publishes only reviewed exact deltas from current remote main. Exclude stopped Bunny models/collections/milestone and all env/tmp/output/log/profile files. Compose catalog/models.py from the clean local base plus BOTH lms_models and lms_offer_models imports. Generated catalog0016 must contain only LmsTokenOffer, no Bunny models.

Run checks through tools/run_check.py; do not run concurrent tests on the same isolated test database. Historic whole-suite baseline:683 tests,10 failures,73 errors,1 skip. Focused release passes do not replace that result. Use the new source-specific token purchase routes; generic native lecture token unlocks and real fixed-instalment provider collection are pre-existing unfinished native features.

Server /var/www/lms-demo, services lmsdemo-gunicorn/celery/celerybeat, proxy OpenLiteSpeed. Deploy exact merged green main with bash /root/deploy-learnhub.sh after additive owner schema/verified backup. Runtime stays lms_app. Source bearer expires8 December2026 at19:03 Cairo; any later rotation must align both Source day/night refs and destination while preserving AWSCURRENT/business settings, then refresh the credential-bound discovery cursor with a full sync.
