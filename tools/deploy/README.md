# Reusable LearnHub deployment

After pushing or merging to `aiteamKBC/learn_hub` main and waiting for CI to succeed,
run this same command from PowerShell:

```powershell
ssh root@72.62.133.105 "bash /root/deploy-learnhub.sh"
```

Team members receive this guide, `learnhub.py`, `test_learnhub.py` and the
`deploy-learnhub.sh` entry point when they pull main. The server already has its
installed copies, so colleagues can run the command from their own computers
without copying local files. They need authorised SSH access to the server;
GitHub repository access alone does not grant SSH access. No login credentials
are stored in these source files.

The installed updater fetches main and pins that run to its exact commit. It checks
the latest GitHub Actions results for backend, frontend and secrets on that commit.
Every invocation creates a separate release and backup directory, so the command is
reusable and contains no commit number.

Preparation leaves the running application unchanged. It checks the existing
database using a read-only connection, validates production settings, collects static
files, lints and builds the frontend. Changed Python dependencies are installed in a
separate virtual environment; changed frontend dependencies use `npm ci` in the
release directory. Those dependency directories are published and rolled back with
the application. Unchanged dependencies are reused.

Publication updates only `/var/www/lms-demo` and the three `lmsdemo-*` services. It
preserves the original environment, Celery scheduler state, frontend `.htaccess`,
static files, dependency directories and prior Git revision. Failed post-publication
checks trigger rollback. No other site or global LiteSpeed configuration is changed.

Pending migrations, failed/incomplete CI, unrelated server edits, a changed database
target, live Stripe credentials, or insufficient disk space stop deployment. The
updater does not run migrations, seeds or database tests. Review any missing schema
changes separately, apply only approved changes through the owner connection, then
rerun the same deployment command.

Current scenario policy: production Django settings, the existing shared development
database, Stripe test mode, and `MAIL_MODE=console` as requested by Khaled. Email sending
stays disabled on deployments during these scenarios. Changing the database,
payment mode or mail policy requires an explicit configuration change; it is not
inferred from new application commits. A weak initial Django secret key is replaced
once; existing sessions may need to sign in again.

Installed server files:

- `/root/deploy-learnhub.sh`: stable entry point.
- `/root/learnhub-deploy/learnhub.py`: installed copy of this engine.
- `/root/learnhub-deploy-runtime`: independent Python environment for the updater.
- `/var/backups/learnhub/<timestamp>-<suffix>`: private release, logs and rollback files.

The application remains on main. The updater itself is installed separately and is
not automatically replaced by application commits. Backups are retained; there is
no automatic pruning. Do not publish or share environment backups or private logs.

Engine checks (no application, network or database calls):

```powershell
.\backend\.venv\Scripts\python.exe tools\run_check.py deploy-tests -- .\backend\.venv\Scripts\python.exe -m unittest discover -s tools/deploy -p test_learnhub.py
```

All 13 tests run on Linux. The two tests requiring Linux symlinks are skipped on
Windows. They cover exact-commit CI, unsuccessful reruns, missing checks, pending
migration refusal, unrelated edits, concurrent environment changes, publication,
rollback of files, dependencies and scheduler state, and locked private preview.

The backend GitHub Actions job runs the deployment tests and checks the shell entry
point's syntax on every main push and pull request.
