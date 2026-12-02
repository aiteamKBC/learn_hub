"""Private workspace activation, real role isolation and grant revocation."""

import io
import os
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.core.management import call_command
from django.test import Client, RequestFactory, SimpleTestCase, override_settings

from apps.identity.models import User
from core.dev_switch import ACTORS, actor_specs
from core.management.commands.prepare_workspace_preview import database_fingerprint
from core.tenancy import tenant_context
from core.tests.base import SchemaTransactionTestCase
from core.workspace_preview import COOKIE, MAX_AGE, activate, allowed

SECRET = "local-preview-access-test-only-" * 3


class LocalActorSelectionTests(SimpleTestCase):
    @override_settings(DEBUG=True, DEV_ACTOR_SWITCH=True)
    def test_local_mode_keeps_original_four_accounts(self):
        actors = actor_specs()
        self.assertEqual(list(actors), ["b2b_learner", "b2c_learner", "employer", "admin"])
        self.assertEqual(actors["b2c_learner"].email, "priya.nair@learnhub.example.com")
        self.assertEqual(actors["employer"].label, "Employer")
        self.assertEqual(actors["admin"].label, "Admin")

    def test_other_modes_retain_private_workspace_accounts(self):
        for debug, switch in [(False, True), (False, False), (True, False)]:
            with self.subTest(debug=debug, switch=switch):
                with override_settings(DEBUG=debug, DEV_ACTOR_SWITCH=switch):
                    self.assertIs(actor_specs(), ACTORS)
                    self.assertEqual(len(actor_specs()), 9)


PREVIEW_SETTINGS = {
    "DEBUG": False,
    "DEV_ACTOR_SWITCH": False,
    "WORKSPACE_PREVIEW_ENABLED": True,
    "WORKSPACE_PREVIEW_SECRET": SECRET,
    "WORKSPACE_PREVIEW_PUBLIC": False,
    "MAIL_MODE": "console",
    "STRIPE_SECRET_KEY": "",
}


class WorkspaceProductionSettingsTests(SimpleTestCase):
    def test_preview_requires_private_access_and_test_integrations(self):
        env = {
            **os.environ,
            "DJANGO_SECRET_KEY": "local-production-settings-test-only-" * 3,
            "DJANGO_ALLOWED_HOSTS": "workspace.invalid",
            "FRONTEND_URL": "https://workspace.invalid",
            "DATABASE_URL": "postgresql://lms_app:placeholder@ci-pooler.invalid/lms",
            "DATABASE_URL_OWNER": "postgresql://lms_owner:placeholder@ci.invalid/lms",
            "REDIS_URL": "redis://127.0.0.1:6379/15",
            "MAIL_MODE": "console",
            "STRIPE_SECRET_KEY": "sk_test_local_settings_placeholder",
            "STRIPE_WEBHOOK_SECRET": "whsec_local_settings_placeholder",
            "LEARNHUB_WORKSPACE_PREVIEW": "1",
            "LEARNHUB_WORKSPACE_PREVIEW_SECRET": SECRET,
        }
        cases = [
            ({}, True),
            ({"LEARNHUB_WORKSPACE_PREVIEW_SECRET": ""}, False),
            ({"MAIL_MODE": "graph"}, False),
            ({"STRIPE_SECRET_KEY": "sk_live_local_settings_placeholder"}, False),
            ({"LEARNHUB_WORKSPACE_PREVIEW": "0", "LEARNHUB_WORKSPACE_PREVIEW_SECRET": ""}, True),
        ]
        for overrides, succeeds in cases:
            with self.subTest(overrides=list(overrides)):
                result = subprocess.run(
                    [sys.executable, "-c", "import config.settings.prod"],
                    cwd=Path(__file__).resolve().parents[2],
                    env={**env, **overrides},
                    capture_output=True,
                    text=True,
                    timeout=20,
                )
                self.assertEqual(result.returncode == 0, succeeds)


@override_settings(**PREVIEW_SETTINGS)
class PreviewGrantTests(SimpleTestCase):
    def test_direct_entry_is_explicit_and_only_applies_to_test_integrations(self):
        request = RequestFactory().get("/")
        self.assertFalse(allowed(request))
        with override_settings(WORKSPACE_PREVIEW_PUBLIC=True):
            self.assertTrue(allowed(request))
            with override_settings(MAIL_MODE="graph"):
                self.assertFalse(allowed(request))
            with override_settings(STRIPE_SECRET_KEY="sk_live_local_settings_placeholder"):
                self.assertFalse(allowed(request))
            with override_settings(WORKSPACE_PREVIEW_ENABLED=False):
                self.assertFalse(allowed(request))

    def test_grant_expires_and_cannot_be_tampered_with_or_reused_after_rotation(self):
        from django.http import JsonResponse

        request = RequestFactory().get("/")
        response = activate(request, SECRET, JsonResponse({}))
        cookie = response.cookies[COOKIE]
        self.assertTrue(cookie["secure"])
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Strict")
        request.COOKIES[COOKIE] = cookie.value
        self.assertTrue(allowed(request))
        with patch("django.core.signing.time.time", return_value=time.time() + MAX_AGE + 2):
            self.assertFalse(allowed(request))
        with override_settings(WORKSPACE_PREVIEW_SECRET="rotated-local-test-secret-" * 3):
            self.assertFalse(allowed(request))
        request.COOKIES[COOKIE] = cookie.value + "tampered"
        self.assertFalse(allowed(request))


@override_settings(**PREVIEW_SETTINGS)
class WorkspaceSwitchTests(SchemaTransactionTestCase):
    def setUp(self):
        call_command(
            "prepare_workspace_preview",
            apply=True,
            expected_database=database_fingerprint(),
            stdout=io.StringIO(),
        )
        self.client = Client(enforce_csrf_checks=True)

    def post(self, path, data=None, csrf=True):
        self.client.get("/api/v1/identity/csrf", secure=True)
        headers = {"HTTP_ORIGIN": "https://testserver"}
        if csrf:
            headers["HTTP_X_CSRFTOKEN"] = self.client.cookies["csrftoken"].value
        return self.client.post(
            "/api/v1/dev/" + path, data=data or {}, content_type="application/json", secure=True, **headers
        )

    def unlock(self):
        response = self.post("activate", {"secret": SECRET})
        self.assertEqual(response.status_code, 200, response.content)

    def test_anonymous_requests_cannot_list_accounts_or_switch_to_an_admin(self):
        self.assertFalse(self.client.get("/api/v1/dev/status", secure=True).json()["unlocked"])
        self.assertEqual(self.client.get("/api/v1/dev/actors", secure=True).status_code, 403)
        self.assertEqual(self.post("switch", {"actor": "admin"}).status_code, 403)
        self.assertEqual(self.post("activate", {"secret": "wrong"}).status_code, 403)

    def test_activation_and_switch_require_csrf(self):
        self.assertEqual(self.post("activate", {"secret": SECRET}, csrf=False).status_code, 403)
        self.unlock()
        self.assertEqual(self.post("switch", {"actor": "admin"}, csrf=False).status_code, 403)
        self.assertEqual(self.client.get("/api/v1/identity/me", secure=True).status_code, 401)

    def test_activation_has_a_separate_rate_budget_from_normal_browsing(self):
        for _ in range(10):
            self.assertEqual(self.client.get("/api/v1/dev/status", secure=True).status_code, 200)
        self.unlock()
        for _ in range(4):
            self.assertEqual(self.post("activate", {"secret": "wrong"}).status_code, 403)
        self.assertEqual(self.post("activate", {"secret": "wrong"}).status_code, 429)
        self.assertEqual(self.client.get("/api/v1/dev/status", secure=True).status_code, 200)

    def test_workspace_rate_limit_does_not_block_normal_csrf_bootstrap(self):
        for _ in range(120):
            self.assertEqual(self.client.get("/api/v1/dev/status", secure=True).status_code, 200)
        self.assertEqual(self.client.get("/api/v1/dev/status", secure=True).status_code, 429)
        self.assertEqual(self.client.get("/api/v1/identity/csrf", secure=True).status_code, 200)

    def test_every_workspace_uses_its_real_permissions_and_company(self):
        self.unlock()
        actors = self.client.get("/api/v1/dev/actors", secure=True).json()
        self.assertEqual(len(actors), 9)
        self.assertTrue(all(actor["available"] for actor in actors))
        for actor in actors:
            with self.subTest(workspace=actor["key"]):
                response = self.post("switch", {"actor": actor["key"]})
                self.assertEqual(response.status_code, 200, response.content)
                me = self.client.get("/api/v1/identity/me", secure=True).json()
                self.assertEqual(me["is_staff"], actor["key"] == "admin")
                self.assertEqual(me["is_instructor"], actor["key"] == "instructor")
                console = self.client.get("/api/v1/console/recording-sources", secure=True)
                self.assertEqual(console.status_code, 200 if actor["key"] == "admin" else 403)
                if actor["org_id"]:
                    self.assertIn(actor["org_id"], [m["org_id"] for m in me["memberships"]])
                    caps = self.client.get(
                        "/api/v1/org/role-capabilities", HTTP_X_ORG_ID=actor["org_id"], secure=True
                    ).json()
                    if ACTORS[actor["key"]].responsibility:
                        self.assertEqual(
                            [r["code"] for r in caps["responsibilities"]],
                            [ACTORS[actor["key"]].responsibility],
                        )
                self.assertLessEqual(self.client.session.get_expiry_age(), MAX_AGE)

    def test_expired_or_rotated_access_ends_an_admin_session(self):
        self.unlock()
        self.assertEqual(self.post("switch", {"actor": "admin"}).status_code, 200)
        with override_settings(WORKSPACE_PREVIEW_SECRET="another-private-test-secret-" * 3):
            self.assertEqual(
                self.client.get("/api/v1/console/recording-sources", secure=True).status_code, 401
            )
            self.assertFalse(self.client.get("/api/v1/dev/status", secure=True).json()["unlocked"])

    def test_disabling_preview_and_exit_revoke_actor_sessions(self):
        self.unlock()
        self.post("switch", {"actor": "admin"})
        with override_settings(WORKSPACE_PREVIEW_ENABLED=False):
            self.assertEqual(self.client.get("/api/v1/identity/me", secure=True).status_code, 401)
            self.assertEqual(self.client.get("/api/v1/dev/actors", secure=True).status_code, 404)
        self.unlock()
        self.post("switch", {"actor": "admin"})
        self.assertEqual(self.post("exit").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/identity/me", secure=True).status_code, 401)
        self.assertFalse(self.client.get("/api/v1/dev/status", secure=True).json()["unlocked"])

    def test_arbitrary_identities_and_incorrect_role_accounts_are_rejected(self):
        self.unlock()
        self.assertEqual(self.post("switch", {"actor": "somebody@learnhub.example"}).status_code, 400)
        with tenant_context(staff=True):
            User.objects.filter(email=ACTORS["b2b_learner"].email).update(is_staff=True)
        self.assertEqual(self.post("switch", {"actor": "b2b_learner"}).status_code, 409)
        self.assertEqual(self.client.get("/api/v1/identity/me", secure=True).status_code, 401)

    def test_preparation_is_explicit_targeted_and_repeatable(self):
        from django.core.management.base import CommandError

        before = User.objects.count()
        call_command("prepare_workspace_preview", stdout=io.StringIO())
        with self.assertRaises(CommandError):
            call_command(
                "prepare_workspace_preview", apply=True, expected_database="wrong", stdout=io.StringIO()
            )
        call_command(
            "prepare_workspace_preview",
            apply=True,
            expected_database=database_fingerprint(),
            stdout=io.StringIO(),
        )
        self.assertEqual(User.objects.count(), before)
        self.assertEqual(settings.MAIL_MODE, "console")

    def test_demo_instructor_does_not_depend_on_or_approve_an_existing_teacher(self):
        from apps.identity.models import InstructorProfile

        existing = User.objects.create_user("daniel.reeve@learnhub.example.com", full_name="Existing teacher")
        profile = InstructorProfile.objects.create(user=existing, public_slug="workspace-instructor")
        original_status = profile.status
        call_command(
            "prepare_workspace_preview",
            apply=True,
            expected_database=database_fingerprint(),
            stdout=io.StringIO(),
        )
        profile.refresh_from_db()
        self.assertEqual(profile.status, original_status)
        self.unlock()
        self.assertEqual(self.post("switch", {"actor": "instructor"}).status_code, 200)
        me = self.client.get("/api/v1/identity/me", secure=True).json()
        self.assertNotEqual(me["id"], str(existing.id))
        self.assertTrue(me["is_instructor"])


@override_settings(**{**PREVIEW_SETTINGS, "WORKSPACE_PREVIEW_PUBLIC": True})
class DirectWorkspaceSwitchTests(SchemaTransactionTestCase):
    setUp = WorkspaceSwitchTests.setUp
    post = WorkspaceSwitchTests.post

    def test_direct_picker_needs_no_activation_but_creates_no_anonymous_privileges(self):
        response = self.client.get("/api/v1/dev/status", secure=True)
        self.assertEqual(
            response.json(), {"enabled": True, "unlocked": True, "actor": None, "direct_entry": True}
        )
        actors = self.client.get("/api/v1/dev/actors", secure=True)
        self.assertEqual(actors.status_code, 200)
        self.assertEqual(len(actors.json()), 9)
        self.assertNotIn(COOKIE, self.client.cookies)
        self.assertEqual(self.client.get("/api/v1/identity/me", secure=True).status_code, 401)
        self.assertEqual(self.client.get("/api/v1/console/lms-sources", secure=True).status_code, 401)
        self.assertEqual(self.post("switch", {"actor": "admin"}, csrf=False).status_code, 403)

    def test_switching_admin_to_personal_student_preserves_server_permissions(self):
        self.assertEqual(self.post("switch", {"actor": "admin"}).status_code, 200)
        self.assertTrue(self.client.get("/api/v1/identity/me", secure=True).json()["is_staff"])
        self.assertEqual(self.client.get("/api/v1/console/lms-sources", secure=True).status_code, 200)
        self.assertEqual(self.post("switch", {"actor": "b2c_learner"}).status_code, 200)
        self.assertFalse(self.client.get("/api/v1/identity/me", secure=True).json()["is_staff"])
        self.assertEqual(self.client.get("/api/v1/console/lms-sources", secure=True).status_code, 403)
        self.assertEqual(self.post("switch", {"actor": "arbitrary@example.test"}).status_code, 400)

    def test_turning_off_direct_entry_invalidates_an_unactivated_demo_session(self):
        self.assertEqual(self.post("switch", {"actor": "admin"}).status_code, 200)
        with override_settings(WORKSPACE_PREVIEW_PUBLIC=False):
            self.assertEqual(self.client.get("/api/v1/identity/me", secure=True).status_code, 401)
            self.assertEqual(self.client.get("/api/v1/dev/actors", secure=True).status_code, 403)
        with override_settings(WORKSPACE_PREVIEW_ENABLED=False):
            self.assertEqual(self.client.get("/api/v1/dev/actors", secure=True).status_code, 404)
