"""Build and publish the latest green main, preserving this site's rollback state."""

# Commands use argument lists with fixed executables, validated Git revisions and
# controlled release paths; no shell text is built. Executables use the server's
# administrator PATH.
# ruff: noqa: S603, S607

import hashlib
import json
import os
import secrets
import shutil
import signal
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

try:
    import fcntl
except ImportError:  # Allows isolated unit tests on Windows; deployment requires Linux.
    fcntl = None

import psycopg
from dotenv import dotenv_values, set_key

ROOT = Path("/var/www/lms-demo")
BACKUPS = Path("/var/backups/learnhub")
TARGET = None
DOMAIN = "learnhub.abcsolutions.ai"
PYTHON = ROOT / "backend/venv/bin/python"
UNITS = ["lmsdemo-celerybeat", "lmsdemo-celery", "lmsdemo-gunicorn"]
DB_FINGERPRINT = "02593114a3f63a95bf1053bb2dd09cae20b7cb8c7b22863d3f28d46062b27245"
SCHEDULE = "backend/celerybeat-schedule"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def clean_source():
    changed = git("diff", "HEAD", "--name-only").splitlines()
    require(
        all(name == SCHEDULE for name in changed),
        "Unrelated tracked changes exist; stop without overwriting them",
    )
    require(
        not git("diff", "--cached", "--name-only"),
        "Staged changes exist; stop without overwriting them",
    )
    require(git("branch", "--show-current") == "main", "Server checkout must remain on main")


def database_preflight(values):
    app = urlsplit(values["DATABASE_URL"])
    owner = urlsplit(values["DATABASE_URL_OWNER"])

    def normal(url):
        return (url.hostname or "").replace("-pooler", "") + url.path

    require(
        hashlib.sha256(normal(app).encode()).hexdigest() == DB_FINGERPRINT,
        "Database target changed; deployment stopped",
    )
    require(
        normal(app) == normal(owner),
        "Application and owner URLs target different databases",
    )
    require(
        app.username == "lms_app" and owner.username == "lms_owner",
        "Unexpected database roles",
    )
    require(
        values.get("STRIPE_SECRET_KEY", "").startswith("sk_test_"),
        "Expected Stripe test mode",
    )
    files = git("ls-tree", "-r", "--name-only", TARGET, "--", "backend/apps").splitlines()
    expected = {
        (Path(f).parts[2], Path(f).stem)
        for f in files
        if "/migrations/" in f and Path(f).name[:1].isdigit() and f.endswith(".py")
    }
    with psycopg.connect(values["DATABASE_URL"], connect_timeout=15) as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        role = conn.execute(
            "SELECT current_user,rolsuper,rolbypassrls FROM pg_roles WHERE rolname=current_user"
        ).fetchone()
        require(
            role == ("lms_app", False, False),
            "Application role bypasses expected isolation",
        )
        applied = set(conn.execute("SELECT app,name FROM django_migrations").fetchall())
    require(not expected - applied, "Pending migrations exist; review them before deploying")


def check_ci(target):
    request = urllib.request.Request(
        "https://api.github.com/repos/aiteamKBC/learn_hub/commits/" + target + "/check-runs?per_page=100",
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "LearnHub-Deploy",
        },
    )
    with urllib.request.urlopen(request, timeout=20) as response:  # noqa: S310 - fixed GitHub HTTPS URL
        runs = json.load(response)["check_runs"]
    latest = {}
    for run in sorted(runs, key=lambda item: item["id"], reverse=True):
        if run.get("app", {}).get("slug") == "github-actions" and run["head_sha"] == target:
            latest.setdefault(run["name"], run)
    required = ["backend", "frontend", "secrets"]
    require(
        all(
            name in latest
            and latest[name]["status"] == "completed"
            and latest[name]["conclusion"] == "success"
            for name in required
        ),
        "Main CI is missing, running or failed; wait for green backend/frontend/secrets and retry this same command",
    )
    print("github-ci: OK (" + target[:7] + ")", flush=True)


def restore_runtime_files(release, name):
    tracked = git("ls-files", "--", "backend/celerybeat-schedule*").splitlines()
    if tracked:
        logged(
            [
                "git",
                "-C",
                ROOT,
                "restore",
                "--source=HEAD",
                "--worktree",
                "--",
                *tracked,
            ],
            name,
            release,
        )


def logged(command, name, release, cwd=None, env=None):
    with (release / (name + ".log")).open("w") as output:
        result = subprocess.run(
            [str(x) for x in command],
            check=False,
            cwd=cwd,
            env=env,
            stdout=output,
            stderr=subprocess.STDOUT,
        )
    require(
        result.returncode == 0,
        name + " failed; private log: " + str(release / (name + ".log")),
    )
    print(name + ": OK", flush=True)


def prepare():
    global TARGET
    clean_source()
    original = git("rev-parse", "HEAD")
    origin = git("remote", "get-url", "origin")
    parsed = urlsplit(origin)
    require(
        parsed.scheme == "https"
        and parsed.hostname == "github.com"
        and parsed.path.rstrip("/").removesuffix(".git") == "/aiteamKBC/learn_hub",
        "Unexpected source repository",
    )
    require(
        shutil.disk_usage(ROOT).free > 2 * 1024**3,
        "Less than 2 GiB disk space available",
    )
    release = BACKUPS / (datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(4))
    release.mkdir(parents=True, exist_ok=False)
    logged(
        ["git", "-C", ROOT, "fetch", "origin", "main"],
        "fetch",
        release,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    )
    TARGET = git("rev-parse", "refs/remotes/origin/main")
    check_ci(TARGET)
    subprocess.run(
        ["git", "-C", str(ROOT), "merge-base", "--is-ancestor", original, TARGET],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(ROOT), "merge-base", "--is-ancestor", TARGET, "origin/main"],
        check=True,
    )
    backend_changed = bool(git("diff", "--name-only", original, TARGET, "--", "backend/requirements*.txt"))
    frontend_changed = bool(
        git(
            "diff",
            "--name-only",
            original,
            TARGET,
            "--",
            "frontend/package.json",
            "frontend/package-lock.json",
        )
    )
    values = dotenv_values(ROOT / "backend/.env", interpolate=False)
    database_preflight(values)
    source = release / "source"
    source.mkdir()
    archive = release / "source.tar"
    logged(
        ["git", "-C", ROOT, "archive", "--format=tar", "--output", archive, TARGET],
        "archive",
        release,
    )
    with tarfile.open(archive) as package:
        package.extractall(source, filter="data")
    runtime = PYTHON
    replacement_venv = backend_changed
    if replacement_venv:
        runtime = release / "runtime-venv/bin/python"
        logged(
            [sys.executable, "-m", "venv", release / "runtime-venv"],
            "create-runtime",
            release,
        )
        logged(
            [
                runtime,
                "-m",
                "pip",
                "install",
                "--disable-pip-version-check",
                "-r",
                "requirements.txt",
            ],
            "backend-dependencies",
            release,
            cwd=source / "backend",
        )
    logged([runtime, "-m", "pip", "check"], "dependency-check", release)
    candidate = release / "candidate.env"
    shutil.copyfile(ROOT / "backend/.env", candidate)
    os.chmod(candidate, 0o600)
    updates = {
        "DJANGO_SETTINGS_MODULE": "config.settings.prod",
        "DJANGO_DEBUG": "0",
        "DJANGO_ALLOWED_HOSTS": DOMAIN + ",localhost,127.0.0.1",
        "FRONTEND_URL": "https://" + DOMAIN,
        "CORS_ALLOWED_ORIGINS": "https://" + DOMAIN,
        "CSRF_TRUSTED_ORIGINS": "https://" + DOMAIN,
        "DJANGO_SSL_REDIRECT": "1",
        "MAIL_MODE": "console",
    }
    key = values.get("DJANGO_SECRET_KEY") or ""
    rotated = len(key) < 50 or len(set(key)) < 5
    if rotated:
        updates["DJANGO_SECRET_KEY"] = secrets.token_urlsafe(64)
    for key, value in updates.items():
        set_key(str(candidate), key, value, quote_mode="always")
    env = {
        **os.environ,
        **{k: v for k, v in dotenv_values(candidate, interpolate=False).items() if v is not None},
    }
    env["PYTHONPATH"] = str(source / "backend")
    logged(
        [runtime, source / "backend/manage.py", "collectstatic", "--noinput"],
        "collectstatic",
        release,
        cwd=source / "backend",
        env=env,
    )
    logged(
        [
            runtime,
            source / "tools/run_check.py",
            "deploy-production-check",
            "--",
            runtime,
            "manage.py",
            "check",
            "--deploy",
            "--fail-level",
            "WARNING",
            "--cwd",
            "backend",
        ],
        "production-check",
        release,
        cwd=source,
        env=env,
    )
    modules = ROOT / "frontend/node_modules"
    replacement_modules = frontend_changed or not modules.is_dir()
    if replacement_modules:
        logged(
            ["npm", "ci", "--no-audit", "--no-fund"],
            "frontend-dependencies",
            release,
            cwd=source / "frontend",
        )
    else:
        (source / "frontend/node_modules").symlink_to(modules, target_is_directory=True)
    logged(
        [
            runtime,
            source / "tools/run_check.py",
            "deploy-frontend-lint",
            "--",
            "npm",
            "run",
            "lint",
            "--cwd",
            "frontend",
        ],
        "frontend-lint",
        release,
        cwd=source,
    )
    logged(
        [
            runtime,
            source / "tools/run_check.py",
            "deploy-frontend-build",
            "--",
            "npm",
            "run",
            "build",
            "--cwd",
            "frontend",
        ],
        "frontend-build",
        release,
        cwd=source,
        env={**os.environ, "NODE_OPTIONS": "--max-old-space-size=1536"},
    )
    for path in [source / "frontend/dist", source / "backend/staticfiles"]:
        for directory, _dirs, files in os.walk(path):
            os.chmod(directory, 0o755)  # noqa: S103 - public assets must be readable by LiteSpeed
            for file in files:
                os.chmod(Path(directory) / file, 0o644)
    metadata = {
        "target": TARGET,
        "original": original,
        "env_hash": digest(ROOT / "backend/.env"),
        "candidate_hash": digest(candidate),
        "index_hash": digest(source / "frontend/dist/index.html"),
        "secret_key_rotation_required": rotated,
        "mail_mode": "console",
        "migrations_pending": 0,
        "replacement_venv": replacement_venv,
        "replacement_node_modules": replacement_modules,
    }
    (release / "prepared.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(
        json.dumps(
            {
                "prepared_release": str(release),
                **{
                    k: metadata[k]
                    for k in [
                        "target",
                        "original",
                        "secret_key_rotation_required",
                        "mail_mode",
                        "migrations_pending",
                    ]
                },
            }
        ),
        flush=True,
    )
    return release


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def status(path, https=True):
    url = ("https://" if https else "http://") + DOMAIN + path
    request = urllib.request.Request(url, headers={"Cache-Control": "no-cache"})  # noqa: S310 - fixed site HTTP(S) URL
    try:
        with urllib.request.build_opener(NoRedirect()).open(  # noqa: S310 - fixed site HTTP(S) checks
            request, timeout=12
        ) as response:
            return response.status, response.read(1024 * 1024)
    except urllib.error.HTTPError as error:
        return error.code, b""


def verify_workspace_access(values):
    """A private preview may exist, but an anonymous visitor must stay locked."""
    if values.get("LEARNHUB_WORKSPACE_PREVIEW") != "1":
        require(
            status("/api/v1/dev/actors")[0] == 404,
            "Development actor switcher must be unavailable",
        )
        return
    if values.get("LEARNHUB_WORKSPACE_PREVIEW_PUBLIC") == "1":
        require(values.get("MAIL_MODE") == "console", "Direct workspace entry requires console mail")
        require(
            values.get("STRIPE_SECRET_KEY", "").startswith("sk_test_"),
            "Direct workspace entry requires test payments",
        )
        code, body = status("/api/v1/dev/actors")
        try:
            actors = json.loads(body)
        except (ValueError, UnicodeDecodeError):
            actors = None
        require(
            code == 200 and isinstance(actors, list) and len(actors) == 9,
            "Direct workspace picker must expose exactly the fixed demo roles",
        )
        code, body = status("/api/v1/dev/status")
        require(
            code == 200
            and json.loads(body) == {"enabled": True, "unlocked": True, "actor": None, "direct_entry": True},
            "Direct workspace entry must be enabled in test mode",
        )
        require(
            status("/api/v1/identity/me")[0] == 401,
            "An anonymous browser must still select a real workspace session",
        )
        require(
            status("/api/v1/console/lms-sources")[0] == 401,
            "Direct workspace entry must preserve API authentication",
        )
        return
    require(
        status("/api/v1/dev/actors")[0] == 403,
        "Private workspace accounts must be inaccessible anonymously",
    )
    code, body = status("/api/v1/dev/status")
    try:
        state = json.loads(body)
    except (ValueError, UnicodeDecodeError):
        state = None
    require(
        code == 200 and state == {"enabled": True, "unlocked": False, "actor": None},
        "Private workspace preview must be enabled and locked anonymously",
    )


def verify_services():
    for unit in UNITS:
        require(
            subprocess.run(["systemctl", "is-active", "--quiet", unit], check=False).returncode == 0,
            unit + " inactive",
        )
        pid = subprocess.check_output(
            ["systemctl", "show", unit, "-p", "MainPID", "--value"], text=True
        ).strip()
        runtime = dict(
            item.split("=", 1)
            for item in Path("/proc/" + pid + "/environ").read_text().split("\0")
            if "=" in item
        )
        require(
            runtime.get("MAIL_MODE") == "console"
            and runtime.get("DJANGO_SETTINGS_MODULE") == "config.settings.prod",
            "Unexpected service environment",
        )


def apply(release):
    global TARGET
    release = release.resolve(strict=True)
    require(release.parent == BACKUPS.resolve(), "Unexpected release directory")
    metadata = json.loads((release / "prepared.json").read_text())
    TARGET = metadata["target"]
    require(
        len(TARGET) == 40 and all(c in "0123456789abcdef" for c in TARGET),
        "Invalid release commit",
    )
    check_ci(TARGET)
    subprocess.run(
        ["git", "-C", str(ROOT), "merge-base", "--is-ancestor", TARGET, "origin/main"],
        check=True,
    )
    require(not (release / "applied.json").exists(), "Release already applied")
    clean_source()
    require(
        git("rev-parse", "HEAD") == metadata["original"],
        "Server revision changed after preparation",
    )
    require(
        digest(ROOT / "backend/.env") == metadata["env_hash"],
        "Server environment changed after preparation",
    )
    require(
        digest(release / "candidate.env") == metadata["candidate_hash"],
        "Prepared environment changed",
    )
    source = release / "source"
    require(
        digest(source / "frontend/dist/index.html") == metadata["index_hash"],
        "Prepared frontend changed",
    )
    require(not (ROOT / ".git/MERGE_HEAD").exists(), "A merge is in progress")
    database_preflight(dotenv_values(release / "candidate.env", interpolate=False))
    old_env = release / "original.env"
    shutil.copyfile(ROOT / "backend/.env", old_env)
    os.chmod(old_env, 0o600)
    beat_backup = release / "beat-state"
    beat_backup.mkdir()
    swapped = []
    code_updated = False
    env_replaced = False

    def interrupted(number, frame):
        raise RuntimeError("Deployment interrupted; restoring previous release")

    for number in [signal.SIGINT, signal.SIGTERM, signal.SIGHUP]:
        signal.signal(number, interrupted)
    try:
        logged(["systemctl", "stop", *UNITS], "stop-services", release)
        for path in (ROOT / "backend").glob("celerybeat-schedule*"):
            if path.is_file():
                shutil.copy2(path, beat_backup / path.name)
        clean_source()
        require(
            git("rev-parse", "HEAD") == metadata["original"],
            "Server revision changed before publication",
        )
        require(
            digest(ROOT / "backend/.env") == metadata["env_hash"],
            "Server environment changed before publication",
        )
        restore_runtime_files(release, "prepare-runtime-file")
        logged(
            ["git", "-C", ROOT, "merge", "--ff-only", "--no-stat", TARGET],
            "update-code",
            release,
        )
        code_updated = True
        shutil.copyfile(release / "candidate.env", ROOT / "backend/.env")
        env_replaced = True
        os.chmod(ROOT / "backend/.env", 0o600)
        for path in beat_backup.iterdir():
            shutil.copy2(path, ROOT / "backend" / path.name)
        replacements = [
            ("backend/staticfiles", source / "backend/staticfiles"),
            ("frontend/dist", source / "frontend/dist"),
        ]
        if metadata.get("replacement_node_modules"):
            replacements.insert(0, ("frontend/node_modules", source / "frontend/node_modules"))
        if metadata.get("replacement_venv"):
            link = release / "runtime-link"
            link.symlink_to(release / "runtime-venv", target_is_directory=True)
            replacements.insert(0, ("backend/venv", link))
        for relative, staged in replacements:
            destination = ROOT / relative
            saved = release / (relative.replace("/", "-") + "-previous")
            if relative == "frontend/dist" and (destination / ".htaccess").exists():
                shutil.copy2(destination / ".htaccess", staged / ".htaccess")
            if destination.exists() or destination.is_symlink():
                destination.rename(saved)
            swapped.append((destination, saved))
            staged.rename(destination)
        logged(
            ["systemctl", "start", "lmsdemo-gunicorn", "lmsdemo-celery"],
            "start-services",
            release,
        )
        healthy = False
        for _ in range(10):
            try:
                healthy = status("/api/v1/health")[0] == 200 and status("/api/v1/ready")[0] == 200
            except (OSError, urllib.error.URLError):
                healthy = False
            if healthy:
                break
            time.sleep(2)
        require(healthy, "HTTPS health/readiness failed; rollback required")
        require(
            status("/api/v1/health", https=False)[0] in [301, 302, 307, 308],
            "HTTP must redirect to HTTPS",
        )
        verify_workspace_access(dotenv_values(release / "candidate.env", interpolate=False))
        require(status("/api/docs")[0] == 404, "Development API docs must be unavailable")
        require(status("/login")[0] == 200, "Login route failed")
        code, index = status("/")
        require(
            code == 200 and hashlib.sha256(index).hexdigest() == metadata["index_hash"],
            "Published frontend differs from prepared build",
        )
        logged(["systemctl", "start", "lmsdemo-celerybeat"], "start-scheduler", release)
        verify_services()
        (release / "applied.json").write_text(
            json.dumps({"commit": TARGET, "healthy": True, "mail_mode": "console"}, indent=2) + "\n"
        )
        (BACKUPS / "last-success.json").write_text(
            json.dumps({"commit": TARGET, "release": str(release)}) + "\n"
        )
        print(
            "DEPLOYED "
            + TARGET
            + "\nURL https://"
            + DOMAIN
            + "\nMAIL console (no emails sent)\nBACKUP "
            + str(release),
            flush=True,
        )
    except Exception:
        for number in [signal.SIGINT, signal.SIGTERM, signal.SIGHUP]:
            signal.signal(number, signal.SIG_IGN)
        subprocess.run(["systemctl", "stop", *UNITS], check=False)
        if code_updated and git("rev-parse", "HEAD") == TARGET:
            restore_runtime_files(release, "rollback-runtime-file")
            subprocess.run(
                ["git", "-C", str(ROOT), "reset", "--keep", metadata["original"]],
                check=True,
            )
        for destination, saved in reversed(swapped):
            if destination.exists() or destination.is_symlink():
                destination.rename(release / (destination.parent.name + "-" + destination.name + "-failed"))
            if saved.exists() or saved.is_symlink():
                saved.rename(destination)
        if env_replaced:
            shutil.copyfile(old_env, ROOT / "backend/.env")
            os.chmod(ROOT / "backend/.env", 0o600)
        for path in beat_backup.iterdir():
            shutil.copy2(path, ROOT / "backend" / path.name)
        subprocess.run(["systemctl", "start", *reversed(UNITS)], check=True)
        if (release / "applied.json").exists():
            (release / "applied.json").rename(release / "applied-before-rollback.json")
        (release / "rollback.json").write_text(json.dumps({"restored_commit": metadata["original"]}) + "\n")
        print(
            "Deployment rolled back to previous code, configuration and frontend.",
            flush=True,
        )
        raise


def main():
    require(sys.platform == "linux" and fcntl is not None, "Deployment requires Linux")
    require(os.geteuid() == 0, "Run as root")
    os.umask(0o077)
    with open("/run/lock/learnhub-deploy.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            if sys.argv[1:] == ["--prepare"]:
                prepare()
            elif sys.argv[1:] in [[], ["--run"]]:
                apply(prepare())
            elif len(sys.argv) == 3 and sys.argv[1] == "--apply":
                apply(Path(sys.argv[2]))
            else:
                raise RuntimeError("Use --run, --prepare or --apply RELEASE_DIRECTORY")
        except (
            RuntimeError,
            OSError,
            ValueError,
            KeyError,
            subprocess.SubprocessError,
            psycopg.Error,
        ) as error:
            print("STOPPED: " + str(error), file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
