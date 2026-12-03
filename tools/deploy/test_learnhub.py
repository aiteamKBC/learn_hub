"""Offline deployment guards and real filesystem rollback; never contact a site or DB."""

import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

spec = importlib.util.spec_from_file_location("deploy_engine", Path(__file__).with_name("learnhub.py"))
engine = importlib.util.module_from_spec(spec)
spec.loader.exec_module(engine)


class DeploymentGuards(unittest.TestCase):
    def runs(self, changed=None):
        runs = [
            {
                "id": i,
                "name": name,
                "head_sha": "b" * 40,
                "status": "completed",
                "conclusion": "success",
                "app": {"slug": "github-actions"},
            }
            for i, name in enumerate(["backend", "frontend", "secrets"], 1)
        ]
        return runs + (changed or [])

    def ci(self, runs):
        response = MagicMock()
        response.__enter__.return_value = io.StringIO(json.dumps({"check_runs": runs}))
        return patch.object(engine.urllib.request, "urlopen", return_value=response)

    def test_exact_commit_all_required_checks(self):
        with self.ci(self.runs()):
            engine.check_ci("b" * 40)
        for missing in ["backend", "frontend", "secrets"]:
            with (
                self.subTest(missing=missing),
                self.ci([r for r in self.runs() if r["name"] != missing]),
                self.assertRaisesRegex(RuntimeError, "Main CI"),
            ):
                engine.check_ci("b" * 40)

    def test_failed_or_pending_rerun_blocks_older_success(self):
        for status, conclusion in [("in_progress", None), ("completed", "failure")]:
            newest = dict(self.runs()[0], id=99, status=status, conclusion=conclusion)
            with (
                self.subTest(status=status),
                self.ci(self.runs([newest])),
                self.assertRaisesRegex(RuntimeError, "Main CI"),
            ):
                engine.check_ci("b" * 40)

    def test_checks_on_another_commit_do_not_authorize_publication(self):
        with self.ci(self.runs()), self.assertRaisesRegex(RuntimeError, "Main CI"):
            engine.check_ci("c" * 40)

    def test_unrelated_server_edits_are_preserved(self):
        with (
            patch.object(engine, "git", return_value="backend/apps/catalog/services.py"),
            self.assertRaisesRegex(RuntimeError, "Unrelated tracked changes"),
        ):
            engine.clean_source()

    def test_pending_migrations_are_read_only_and_block_deploy(self):
        values = {
            "DATABASE_URL": "postgresql://lms_app:unused@local-pooler.invalid/demo",
            "DATABASE_URL_OWNER": "postgresql://lms_owner:unused@local.invalid/demo",
            "STRIPE_SECRET_KEY": "sk_test_unused",
        }
        import hashlib

        fingerprint = hashlib.sha256(b"local.invalid/demo").hexdigest()
        conn = MagicMock()
        conn.__enter__.return_value = conn
        conn.execute.return_value.fetchone.return_value = ("lms_app", False, False)
        conn.execute.return_value.fetchall.return_value = []
        with (
            patch.object(engine, "DB_FINGERPRINT", fingerprint),
            patch.object(
                engine,
                "git",
                return_value="backend/apps/catalog/migrations/0042_new.py",
            ),
            patch.object(engine.psycopg, "connect", return_value=conn),
            self.assertRaisesRegex(RuntimeError, "Pending migrations"),
        ):
            engine.database_preflight(values)
        sql = [call.args[0] for call in conn.execute.call_args_list]
        self.assertEqual(sql[0], "SET TRANSACTION READ ONLY")
        self.assertTrue(all(query.startswith(("SELECT ", "SET TRANSACTION READ ONLY")) for query in sql))

    def test_disabled_preview_requires_absent_actor_route(self):
        with patch.object(engine, "status", return_value=(404, b"")) as request:
            engine.verify_workspace_access({})
        request.assert_called_once_with("/api/v1/dev/actors")
        for code in [200, 403, 500]:
            with (
                self.subTest(code=code),
                patch.object(engine, "status", return_value=(code, b"")),
                self.assertRaisesRegex(RuntimeError, "must be unavailable"),
            ):
                engine.verify_workspace_access({"LEARNHUB_WORKSPACE_PREVIEW": "0"})

    def test_private_preview_requires_denied_accounts_and_locked_status(self):
        body = json.dumps({"enabled": True, "unlocked": False, "actor": None}).encode()
        with patch.object(engine, "status", side_effect=[(403, b""), (200, body)]):
            engine.verify_workspace_access({"LEARNHUB_WORKSPACE_PREVIEW": "1"})

    def test_private_preview_rejects_exposed_or_unavailable_accounts(self):
        for code in [200, 404, 429, 500]:
            with (
                self.subTest(code=code),
                patch.object(engine, "status", return_value=(code, b"")),
                self.assertRaisesRegex(RuntimeError, "inaccessible anonymously"),
            ):
                engine.verify_workspace_access({"LEARNHUB_WORKSPACE_PREVIEW": "1"})

    def test_private_preview_rejects_unlocked_disabled_or_invalid_status(self):
        cases = [
            (503, {"enabled": True, "unlocked": False, "actor": None}),
            (200, {"enabled": True, "unlocked": True, "actor": None}),
            (200, {"enabled": False, "unlocked": False, "actor": None}),
            (200, {"enabled": True, "unlocked": False, "actor": "admin"}),
            (200, {"enabled": True, "unlocked": False, "actor": None, "accounts": []}),
            (200, "invalid JSON"),
        ]
        for code, state in cases:
            body = json.dumps(state).encode() if isinstance(state, dict) else state.encode()
            with (
                self.subTest(code=code, state=state),
                patch.object(engine, "status", side_effect=[(403, b""), (code, body)]),
                self.assertRaisesRegex(RuntimeError, "locked anonymously"),
            ):
                engine.verify_workspace_access({"LEARNHUB_WORKSPACE_PREVIEW": "1"})


class PublicationRollback(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "site"
        self.backups = self.base / "backups"
        self.release = self.backups / "release"
        self.source = self.release / "source"
        self.old = "a" * 40
        self.new = "b" * 40
        self.head = self.old
        self.env = b"MAIL_MODE=graph\nDJANGO_SETTINGS_MODULE=config.settings.dev\n"
        for folder in [
            "backend/venv",
            "backend/staticfiles",
            "frontend/dist",
            "frontend/node_modules",
        ]:
            path = self.root / folder
            path.mkdir(parents=True)
            (path / "old-marker").write_text("original")
        (self.root / "backend/.env").write_bytes(self.env)
        (self.root / "backend/celerybeat-schedule").write_bytes(b"original scheduler state")
        (self.root / "frontend/dist/index.html").write_bytes(b"old frontend")
        (self.root / "frontend/dist/.htaccess").write_bytes(b"original rewrite rules")
        for folder in ["backend/staticfiles", "frontend/dist", "frontend/node_modules"]:
            path = self.source / folder
            path.mkdir(parents=True)
            (path / "new-marker").write_text("new")
        (self.source / "frontend/dist/index.html").write_bytes(b"new frontend")
        (self.release / "runtime-venv").mkdir()
        (self.release / "runtime-venv/new-marker").write_text("new runtime")
        candidate = self.release / "candidate.env"
        candidate.write_text("MAIL_MODE=console\nDJANGO_SETTINGS_MODULE=config.settings.prod\n")
        metadata = {
            "target": self.new,
            "original": self.old,
            "env_hash": engine.digest(self.root / "backend/.env"),
            "candidate_hash": engine.digest(candidate),
            "index_hash": engine.digest(self.source / "frontend/dist/index.html"),
            "replacement_venv": True,
            "replacement_node_modules": True,
        }
        (self.release / "prepared.json").write_text(json.dumps(metadata))
        self.commands = []
        for name, value in [
            ("ROOT", self.root),
            ("BACKUPS", self.backups),
            ("check_ci", MagicMock()),
            ("database_preflight", MagicMock()),
            ("clean_source", MagicMock()),
            ("verify_services", MagicMock()),
        ]:
            patcher = patch.object(engine, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        for name, value in [
            ("git", self.git),
            ("logged", self.logged),
            ("restore_runtime_files", MagicMock()),
        ]:
            patcher = patch.object(engine, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = patch.object(engine.signal, "signal")
        patcher.start()
        self.addCleanup(patcher.stop)
        patcher = patch.object(engine.signal, "SIGHUP", 1, create=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        patcher = patch.object(engine.subprocess, "run", side_effect=self.run_command)
        patcher.start()
        self.addCleanup(patcher.stop)
        patcher = patch.object(engine.time, "sleep")
        patcher.start()
        self.addCleanup(patcher.stop)

    def git(self, *args):
        if args == ("rev-parse", "HEAD"):
            return self.head
        raise AssertionError(args)

    def logged(self, command, name, *args, **kwargs):
        self.commands.append([str(v) for v in command])
        if name == "update-code":
            self.head = self.new

    def run_command(self, command, **kwargs):
        self.commands.append(command)
        if "reset" in command:
            self.head = self.old
        return subprocess.CompletedProcess(command, 0)

    def status(self, path, https=True):
        if not https:
            return 301, b""
        if path in ["/api/v1/dev/actors", "/api/docs"]:
            return 404, b""
        if path == "/":
            return 200, (self.root / "frontend/dist/index.html").read_bytes()
        return 200, b"ok"

    @unittest.skipUnless(sys.platform == "linux", "Requires Linux deployment symlinks")
    def test_success_replaces_dependencies_preserves_scheduler_and_htaccess(self):
        with patch.object(engine, "status", side_effect=self.status):
            engine.apply(self.release)
        self.assertEqual(self.head, self.new)
        self.assertTrue((self.root / "backend/venv").is_symlink())
        self.assertTrue((self.root / "frontend/node_modules/new-marker").exists())
        self.assertEqual(
            (self.root / "frontend/dist/.htaccess").read_bytes(),
            b"original rewrite rules",
        )
        self.assertEqual(
            (self.root / "backend/celerybeat-schedule").read_bytes(),
            b"original scheduler state",
        )
        self.assertTrue((self.release / "backend-venv-previous/old-marker").exists())
        self.assertTrue((self.release / "applied.json").is_file())

    @unittest.skipUnless(sys.platform == "linux", "Requires Linux deployment symlinks")
    def test_health_failure_restores_code_env_assets_dependencies_and_runtime_state(
        self,
    ):
        with (
            patch.object(engine, "status", return_value=(503, b"")),
            self.assertRaisesRegex(RuntimeError, "health/readiness"),
        ):
            engine.apply(self.release)
        self.assertEqual(self.head, self.old)
        self.assertEqual((self.root / "backend/.env").read_bytes(), self.env)
        self.assertEqual((self.root / "frontend/dist/index.html").read_bytes(), b"old frontend")
        for folder in ["backend/venv", "backend/staticfiles", "frontend/node_modules"]:
            self.assertTrue((self.root / folder / "old-marker").is_file(), folder)
        self.assertFalse((self.root / "backend/venv").is_symlink())
        self.assertEqual(
            (self.root / "backend/celerybeat-schedule").read_bytes(),
            b"original scheduler state",
        )
        self.assertFalse((self.release / "applied.json").exists())

    def test_changed_env_before_start_stops_without_stopping_services(self):
        (self.root / "backend/.env").write_bytes(b"concurrent change")
        with self.assertRaisesRegex(RuntimeError, "environment changed"):
            engine.apply(self.release)
        self.assertFalse(any("systemctl" in command for command in self.commands))
        self.assertEqual((self.root / "backend/.env").read_bytes(), b"concurrent change")

    def test_concurrent_env_change_before_publication_is_not_overwritten_on_abort(self):
        count = 0

        def change_after_stop():
            nonlocal count
            count += 1
            if count == 2:
                (self.root / "backend/.env").write_bytes(b"concurrent change")

        engine.clean_source.side_effect = change_after_stop
        with self.assertRaisesRegex(RuntimeError, "environment changed"):
            engine.apply(self.release)
        self.assertEqual((self.root / "backend/.env").read_bytes(), b"concurrent change")
        self.assertEqual(self.head, self.old)


class DirectWorkspaceDeployment(unittest.TestCase):
    def test_explicit_direct_entry_requires_test_mode_and_preserves_anonymous_api_denials(self):
        values = {
            "LEARNHUB_WORKSPACE_PREVIEW": "1",
            "LEARNHUB_WORKSPACE_PREVIEW_PUBLIC": "1",
            "MAIL_MODE": "console",
            "STRIPE_SECRET_KEY": "sk_test_local_settings_placeholder",
        }
        actors = json.dumps([{"key": str(n)} for n in range(9)]).encode()
        state = json.dumps({"enabled": True, "unlocked": True, "actor": None, "direct_entry": True}).encode()
        with patch.object(
            engine, "status", side_effect=[(200, actors), (200, state), (401, b""), (401, b"")]
        ):
            engine.verify_workspace_access(values)
        for change in [{"MAIL_MODE": "graph"}, {"STRIPE_SECRET_KEY": "sk_live_local_settings_placeholder"}]:
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                engine.verify_workspace_access({**values, **change})
        with (
            patch.object(engine, "status", side_effect=[(200, actors), (200, state), (200, b"")]),
            self.assertRaisesRegex(RuntimeError, "real workspace session"),
        ):
            engine.verify_workspace_access(values)


if __name__ == "__main__":
    unittest.main()
