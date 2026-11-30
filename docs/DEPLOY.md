# Deploying LearnHub

Verified server layout on 29 November 2026:

| Item | Value |
|---|---|
| Site | https://learnhub.abcsolutions.ai |
| Application checkout | `/var/www/lms-demo` |
| Frontend web root | `/var/www/lms-demo/frontend/dist` |
| Django service | `lmsdemo-gunicorn` (127.0.0.1:8036) |
| Background services | `lmsdemo-celery`, `lmsdemo-celerybeat` |
| Reverse proxy | OpenLiteSpeed |
| Source | `aiteamKBC/learn_hub`, main |

The separate `/var/www/learnhub_demo` checkout serves another site and is outside
this deployment's scope.

## The same command for every deployment

Push or merge the intended changes to main, wait for GitHub Actions to pass, then
run this command from PowerShell:

```powershell
ssh root@72.62.133.105 "bash /root/deploy-learnhub.sh"
```

The updater fetches main and builds that exact commit. No commit number or script
name needs changing between deployments. Its source and detailed behaviour are in
[tools/deploy/README.md](../tools/deploy/README.md).

Preparation checks CI, the database target, the application role and pending
migrations, then validates production settings and builds assets before stopping
any service. Changed dependencies are prepared separately. Publication preserves
existing environment values and secrets, scheduler state and any `.htaccess`, and
backs up the previous revision, assets and dependency directories. Failed health,
HTTPS, frontend or service checks trigger rollback.

CI still does not deploy automatically: deployment begins only when the command
above is run. Unrelated server edits, a changed target, failed or incomplete CI,
and missing migrations stop the updater before publication.

## Current scenario environment

The inspected server uses the same shared development database as the local
LearnHub setup, despite the old deployment notes describing a separate production
branch. The updater keeps that database target and verifies it using read-only SQL.
It uses production Django settings with DEBUG disabled and the public HTTPS domain.

Stripe remains in test mode. Khaled requested that email sending be disabled during
the learner/company scenarios, so deployments set `MAIL_MODE=console`. Existing
Bunny and other server secrets stay server-side. These settings do not turn the
shared database into an isolated E2E database: automated database tests must still
use local PostgreSQL or the dedicated E2E branch.

The updater does not run migrations or seeds. Missing migrations need a separate
review and any approved application through the owner connection, without `--fake`.
The same deployment command can then be retried. A database, payment-mode or mail
policy change must be made explicitly rather than inferred from a new application
commit.

## Verification and recovery

A successful deployment prints `DEPLOYED <commit>`, the site URL and the private
backup directory. The updater checks:

- HTTPS health and readiness return 200.
- HTTP API requests redirect to HTTPS.
- Login and the newly built frontend load.
- Development actor switching and API docs return 404.
- All three LearnHub services run with production settings and console mail.

Private release directories and logs live under `/var/backups/learnhub/`.
`last-success.json` records the last successful commit and its release directory.
Backups are retained and include the previous environment; keep them private.
No deployment step changes another site or the global LiteSpeed configuration.
