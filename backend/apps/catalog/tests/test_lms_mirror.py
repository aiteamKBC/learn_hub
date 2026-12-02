"""Local Postgres integration: atomic mirror, historical identity and learner isolation."""

import hashlib
import json
from copy import deepcopy
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from django.http import Http404
from django.utils import timezone

from apps.catalog.lms_models import LmsConnection, LmsContentRevision, LmsCourse, LmsSyncRun
from apps.catalog.lms_source import InventoryItem, Page, RequestMetrics, SourceConfig, SourceError
from apps.catalog.lms_sync import _start, inspect_content, sync_source
from apps.identity.models import User
from apps.learning import lms_services
from apps.learning.lms_grading import NATIVE_ENGINE
from apps.learning.lms_models import LmsAccess, LmsAttempt, LmsProgress
from core.errors import ServiceError
from core.tenancy import tenant_context
from core.tests.base import SchemaTransactionTestCase

CONFIG = SourceConfig(
    "https://source.test/login_api/content-export/v1/",
    "source-test",
    "synthetic-token-for-offline-mirror-tests",
    True,
)


def inventory_item(title="Source title", revision="i1", op="upsert"):
    payload = {
        "programme_id": "p1",
        "cohort_id": "co1",
        "group_id": "g1",
        "title": title,
        "start_date": None,
        "end_date": None,
        "schedule_mode": "weekly",
        "week_count": 1,
        "component_count": 2,
        "component_types": ["reading", "quiz"],
    }
    return InventoryItem.model_validate(
        {
            "external_id": "m1",
            "entity_type": "module",
            "op": op,
            "revision": revision,
            "payload": payload if op == "upsert" else None,
        }
    )


def bundle(title="Source title", text="<p>Original lesson</p>"):
    payload = {
        "module": {"id": "m1", "title": title, "programme_id": "p1", "cohort_id": "co1", "group_id": "g1"},
        "weeks": [{"id": "w1", "module_catalogue_id": "m1", "title": "Week 1", "display_order": 0}],
        "components": [
            {
                "id": "c1",
                "module_catalogue_id": "m1",
                "week_id": "w1",
                "type": "reading",
                "title": "Read this",
                "description": "",
                "display_order": 0,
                "engine": "native",
                "settings": {"readingContent": text},
                "assets": [],
            },
            {
                "id": "c2",
                "module_catalogue_id": "m1",
                "week_id": "w1",
                "type": "quiz",
                "title": "Check your learning",
                "description": "",
                "display_order": 1,
                "engine": "native",
                "settings": {"linkedQuizId": "4"},
                "assets": [],
            },
        ],
        "quizzes": [
            {
                "id": 4,
                "engine": NATIVE_ENGINE,
                "title": "Native quiz",
                "passing_grade": 66.7,
                "duration": 30,
                "time_unit": "minutes",
                "retake_after_pass": False,
                "limit_attempts": False,
                "show_correct_answer": False,
                "questions": [
                    {
                        "id": 1,
                        "text": "Select the answer",
                        "type": "single_choice",
                        "points": 1,
                        "sortOrder": 0,
                        "explanation": "secret explanation",
                        "answers": [
                            {"id": 11, "text": "Right", "isCorrect": True, "sortOrder": 0},
                            {"id": 12, "text": "Wrong", "isCorrect": False, "sortOrder": 1},
                        ],
                    }
                ],
            }
        ],
        "sessions": [],
        "occurrences": [],
    }
    fingerprint = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    ).hexdigest()
    return {"fingerprint": fingerprint, "source_as_of": timezone.now().isoformat(), "payload": payload}


class FakeSource:
    def __init__(self, item=None, content=None, error=None):
        self.item = item or inventory_item()
        self.body = content or bundle()
        self.error = error
        self.metrics = RequestMetrics(3, 1200, 0)
        self.content_calls = 0

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def capabilities(self):
        return {"capabilities": {"inventory": True, "content": True}}

    def snapshot(self):
        return [self.item], "checkpoint"

    def changes(self, cursor):
        return Page.model_validate(
            {
                "schema_version": "1",
                "source_id": "source-test",
                "source_as_of": timezone.now().isoformat(),
                "items": [],
                "complete": True,
                "next_cursor": None,
                "changes_cursor": "checkpoint",
            }
        )

    def content(self, module_id):
        self.content_calls += 1
        if self.error:
            raise self.error
        return deepcopy(self.body)


class LmsMirrorTests(SchemaTransactionTestCase):
    def setUp(self):
        self.alice = User.objects.create_user("alice-lms@example.test", "x")
        self.bob = User.objects.create_user("bob-lms@example.test", "x")
        self.patch = patch("apps.catalog.lms_sync.SourceConfig.from_env", return_value=CONFIG)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def sync(self, source=None, full=True):
        return sync_source(
            content_module_ids=["m1"], full=full, source_factory=lambda: source or FakeSource()
        )

    def ready(self, content=None):
        self.sync(FakeSource(content=content))
        row = LmsCourse.objects.select_related("latest_revision").get(external_id="m1")
        self.assertTrue(row.latest_revision.supported)
        row.published_revision = row.latest_revision
        row.delivery_kind = "recorded"
        row.save()
        with tenant_context(staff=True):
            grant = lms_services.grant(user=self.alice, source_course=row, grant_key="staff-first-grant")
        return row, grant

    def test_first_import_is_hidden_and_repeated_sync_does_not_duplicate(self):
        first = self.sync()
        source = FakeSource()
        second = self.sync(source)
        self.assertEqual((first["new_courses"], first["new_revisions"]), (1, 1))
        self.assertEqual((second["new_courses"], second["new_revisions"], source.content_calls), (0, 0, 0))
        self.assertEqual((LmsCourse.objects.count(), LmsContentRevision.objects.count()), (1, 1))
        self.assertFalse(LmsCourse.objects.get().is_public)

    def test_source_rename_and_content_change_preserve_staff_fields_and_history(self):
        self.sync()
        row = LmsCourse.objects.get()
        old = row.latest_revision_id
        row.title = "Our title"
        row.caption = "Our caption"
        row.manual_fields = ["title", "caption"]
        row.save()
        changed = FakeSource(inventory_item("Renamed", "i2"), bundle("Renamed", "<p>New lesson</p>"))
        self.sync(changed)
        row.refresh_from_db()
        self.assertEqual((row.title, row.caption, row.source_title), ("Our title", "Our caption", "Renamed"))
        self.assertNotEqual(old, row.latest_revision_id)
        self.assertEqual(
            LmsContentRevision.objects.get(pk=old).payload["components"][0]["settings"]["readingContent"],
            "<p>Original lesson</p>",
        )

    def test_failed_fetch_commits_neither_inventory_nor_content_nor_cursor(self):
        self.sync()
        row = LmsCourse.objects.get()
        old = row.latest_revision_id
        with self.assertRaises(SourceError):
            self.sync(
                FakeSource(
                    inventory_item("Incorrect partial rename", "i2"), error=SourceError("source_unavailable")
                )
            )
        row.refresh_from_db()
        self.assertEqual((row.source_title, row.latest_revision_id), ("Source title", old))
        self.assertEqual(LmsConnection.objects.get().last_error_code, "source_unavailable")
        self.assertEqual(LmsSyncRun.objects.filter(status="failed").count(), 1)

    def test_orphan_and_duplicate_components_are_rejected_before_commit(self):
        for change in ("orphan", "duplicate"):
            body = bundle()
            if change == "orphan":
                body["payload"]["components"][0]["week_id"] = "someone-else"
            else:
                body["payload"]["components"].append(deepcopy(body["payload"]["components"][0]))
            with self.subTest(change=change), self.assertRaises(SourceError):
                inspect_content(body)

    def test_concurrent_sync_is_rejected_and_expired_lease_is_recoverable(self):
        connection, run, lease = _start(CONFIG.source_id)
        with self.assertRaises(ServiceError):
            _start(CONFIG.source_id)
        LmsConnection.objects.filter(pk=connection.pk).update(
            lease_expires_at=timezone.now() - timedelta(seconds=1)
        )
        new_connection, new_run, new_lease = _start(CONFIG.source_id)
        run.refresh_from_db()
        self.assertEqual(run.error_code, "lease_expired")
        self.assertNotEqual(lease, new_lease)

    def test_explicit_tombstone_preserves_snapshots_and_local_learner_grants(self):
        row, grant = self.ready()
        self.sync(FakeSource(inventory_item(op="delete", revision="deleted")))
        row.refresh_from_db()
        self.assertFalse(row.source_present)
        self.assertEqual(LmsContentRevision.objects.count(), 1)
        with tenant_context(user_id=self.alice.pk):
            self.assertEqual(lms_services.access_for(self.alice, grant.pk).pk, grant.pk)

    def test_same_source_ids_from_different_connections_do_not_collide(self):
        self.sync()
        other = LmsConnection.objects.create(source_id="other-environment")
        LmsCourse.objects.create(connection=other, external_id="m1", source_title="Other environment")
        self.assertEqual(LmsCourse.objects.filter(external_id="m1").count(), 2)

    def test_grants_are_local_idempotent_and_version_pinned(self):
        row, grant = self.ready()
        with tenant_context(staff=True):
            same = lms_services.grant(user=self.alice, source_course=row, grant_key="staff-first-grant")
        self.assertEqual(grant.pk, same.pk)
        self.sync(FakeSource(inventory_item("Updated", "i2"), bundle("Updated", "New content")))
        with tenant_context(user_id=self.alice.pk):
            grant.refresh_from_db()
        row.refresh_from_db()
        self.assertNotEqual(grant.revision_id, row.latest_revision_id)
        self.assertEqual(
            grant.revision.payload["components"][0]["settings"]["readingContent"], "<p>Original lesson</p>"
        )

    def test_learner_cannot_read_another_learner_grant_or_forge_component(self):
        row, grant = self.ready()
        with tenant_context(user_id=self.bob.pk), self.assertRaises(Http404):
            lms_services.access_for(self.bob, grant.pk)
        with tenant_context(user_id=self.alice.pk), self.assertRaises(ServiceError):
            lms_services.component_content(lms_services.access_for(self.alice, grant.pk), "foreign-component")

    def test_revocation_and_expiry_take_effect_without_source_request(self):
        row, grant = self.ready()
        with tenant_context(staff=True):
            lms_services.revoke(grant)
        with tenant_context(user_id=self.alice.pk), self.assertRaises(ServiceError):
            lms_services.access_for(self.alice, grant.pk)

    def test_progress_is_local_and_html_is_sanitised(self):
        row, grant = self.ready()
        with tenant_context(user_id=self.alice.pk):
            result = lms_services.save_progress(
                user=self.alice,
                access_id=grant.pk,
                component_id="c1",
                complete=True,
                response="<script>bad()</script>Reflection",
            )
            self.assertIsNotNone(result.completed_at)
            self.assertNotIn("<script>", result.response)
            with self.assertRaises(ServiceError):
                lms_services.save_progress(
                    user=self.alice, access_id=grant.pk, component_id="c2", complete=True
                )

    def test_quiz_is_local_scrubbed_idempotent_and_keeps_historical_answers(self):
        row, grant = self.ready()
        with tenant_context(user_id=self.alice.pk):
            attempt = lms_services.start_attempt(user=self.alice, access_id=grant.pk, component_id="c2")
            same = lms_services.start_attempt(user=self.alice, access_id=grant.pk, component_id="c2")
            self.assertEqual(attempt.pk, same.pk)
            safe = json.dumps(lms_services.safe_quiz(attempt), default=str)
            self.assertNotIn("isCorrect", safe)
            self.assertNotIn("explanation", safe)
            submitted = lms_services.submit_attempt(
                user=self.alice, access_id=grant.pk, attempt_id=attempt.pk, answers={"1": 11}
            )
            again = lms_services.submit_attempt(
                user=self.alice, access_id=grant.pk, attempt_id=attempt.pk, answers={"1": 12}
            )
            self.assertEqual(submitted.result, again.result)
            self.assertEqual(submitted.result["grade_pct"], 100.0)
            self.assertTrue(submitted.result["passed"])
            self.assertNotIn("questions", lms_services.attempt_result(submitted)["result"])
            self.assertEqual(LmsAttempt.objects.count(), 1)
            self.assertIsNotNone(LmsProgress.objects.get(access=grant, component_id="c2").completed_at)

    def test_unknown_quiz_and_unready_media_prevent_readiness(self):
        body = bundle()
        body["payload"]["quizzes"][0]["engine"] = "unknown"
        self.assertIn("unsupported_quiz:c2", inspect_content(body))
        body = bundle()
        body["payload"]["components"][0]["type"] = "video"
        self.assertIn("missing_media:c1", inspect_content(body))
        body["payload"]["components"][0]["assets"] = [{"uri": "https://vimeo.com/unsupported-player"}]
        self.assertIn("unsupported_media:c1", inspect_content(body))

    def test_database_rls_hides_progress_even_when_queryset_omits_user_filter(self):
        row, grant = self.ready()
        with tenant_context(user_id=self.alice.pk):
            lms_services.save_progress(user=self.alice, access_id=grant.pk, component_id="c1")
        with tenant_context(user_id=self.bob.pk):
            self.assertEqual(LmsAccess.objects.count(), 0)
            self.assertEqual(LmsProgress.objects.count(), 0)

    def test_playback_seeking_and_replaying_do_not_satisfy_watch_requirement(self):
        body = bundle()
        activity = body["payload"]["components"][0]
        activity.update(
            type="video",
            settings={"durationSeconds": 100, "requiredProgressPercentage": 80},
            assets=[{"id": "asset", "kind": "video", "uri": "https://youtu.be/synthetic"}],
        )
        row, access = self.ready(body)
        start = timezone.now()
        with tenant_context(user_id=self.alice.pk):
            with patch("apps.learning.lms_services.timezone.now", return_value=start):
                lms_services.save_progress(
                    user=self.alice,
                    access_id=access.pk,
                    component_id="c1",
                    position_sec=0,
                    response="Keep this note",
                )
            with patch("apps.learning.lms_services.timezone.now", return_value=start + timedelta(seconds=10)):
                progress = lms_services.save_progress(
                    user=self.alice, access_id=access.pk, component_id="c1", position_sec=90
                )
            self.assertEqual(progress.watched_intervals, [])
            self.assertEqual(progress.response, "Keep this note")
            with self.assertRaises(ServiceError) as error:
                lms_services.save_progress(
                    user=self.alice, access_id=access.pk, component_id="c1", complete=True
                )
            self.assertEqual(error.exception.code, "watch_required")
            # Seeking back does not earn time. Watching the same ten seconds twice earns ten.
            for seconds, position in [(20, 0), (30, 10), (40, 0), (50, 10)]:
                with patch(
                    "apps.learning.lms_services.timezone.now", return_value=start + timedelta(seconds=seconds)
                ):
                    progress = lms_services.save_progress(
                        user=self.alice, access_id=access.pk, component_id="c1", position_sec=position
                    )
            self.assertEqual(sum(end - begin for begin, end in progress.watched_intervals), 10)

    def test_zero_source_watch_gate_does_not_invent_a_mandatory_duration(self):
        body = bundle()
        body["payload"]["components"][0].update(
            type="video",
            settings={"requiredProgressPercentage": 0},
            assets=[{"id": "asset", "kind": "video", "uri": "https://youtu.be/synthetic"}],
        )
        row, access = self.ready(body)
        with tenant_context(user_id=self.alice.pk):
            progress = lms_services.save_progress(
                user=self.alice, access_id=access.pk, component_id="c1", complete=True
            )
        self.assertIsNotNone(progress.completed_at)

    def test_enrolment_creates_one_local_right_and_refund_blocks_it(self):
        from apps.catalog.models import Course, CourseVersion
        from apps.learning.models import Enrollment
        from apps.learning.services import enrol

        self.sync()
        row = LmsCourse.objects.get()
        with tenant_context(staff=True):
            course = Course.objects.create(
                title="Local mapped course", slug="local-mapped", ownership="platform", created_by=self.alice
            )
            version = CourseVersion.objects.create(course=course, number=1, status="published")
            course.live_version = version
            course.save()
            row.course = course
            row.is_public = True
            row.delivery_kind = "recorded"
            row.published_revision = row.latest_revision
            row.save()
        with tenant_context(user_id=self.alice.pk):
            first = enrol(user=self.alice, course=course, source="purchase")
            again = enrol(user=self.alice, course=course, source="purchase")
            self.assertEqual(first.pk, again.pk)
            access = LmsAccess.objects.get(enrollment=first)
            self.assertIsNone(access.access_expires_at)
            self.client.force_login(self.alice)
            player_url = f"/api/v1/learning/enrollments/{first.pk}"
            response = self.client.get(player_url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["lms_access_id"], str(access.pk))
            self.assertEqual(response.json()["sections"], [])
            legacy_url = f"{player_url}/lectures/{uuid4()}"
            self.assertEqual(self.client.get(legacy_url).status_code, 409)
            self.assertEqual(self.client.post(legacy_url + "/complete").status_code, 409)
            self.client.force_login(self.bob)
            self.assertEqual(self.client.get(player_url).status_code, 404)
            self.client.force_login(self.alice)
            with tenant_context(staff=True):
                lms_services.revoke(access)
            self.assertEqual(self.client.get(player_url).status_code, 403)
            with tenant_context(staff=True):
                LmsAccess.objects.filter(pk=access.pk).update(status="active", revoked_at=None)
            Enrollment.objects.filter(pk=first.pk).update(status="revoked")
            with self.assertRaises(ServiceError) as error:
                lms_services.access_for(self.alice, access.pk)
            self.assertEqual(error.exception.code, "no_access")

    def test_public_display_overlay_requires_explicit_unambiguous_approval(self):
        from apps.catalog.lms_catalog import overlay, public_deliveries
        from apps.catalog.models import Course

        self.sync()
        row = LmsCourse.objects.get()
        with tenant_context(staff=True):
            course = Course.objects.create(
                title="Catalogue title", slug="mapped-display", ownership="platform", created_by=self.alice
            )
            row.course = course
            row.title = "Edited title"
            row.caption = "Edited caption"
            row.delivery_kind = "recorded"
            row.published_revision = row.latest_revision
            row.save()
            self.assertEqual(public_deliveries([course]), {})
            row.is_public = True
            row.save()
            material = public_deliveries([course])[course.pk]
            card = {
                "title": "Original",
                "subtitle": "Original caption",
                "thumbnail_url": "",
                "instructors": [],
                "instructor_avatars": [],
                "delivery": [],
            }
            shown = overlay(card, material)
            self.assertEqual((shown["title"], shown["subtitle"]), ("Edited title", "Edited caption"))
            other = LmsCourse.objects.create(
                connection=row.connection,
                external_id="another-batch",
                course=course,
                is_public=True,
                published_revision=row.published_revision,
            )
            self.assertEqual(public_deliveries([course]), {})
            other.archived_at = timezone.now()
            other.save()
            self.assertIn(course.pk, public_deliveries([course]))

    def test_staff_can_archive_restore_and_edit_without_touching_source_payload(self):
        row, access = self.ready()
        self.alice.is_staff = True
        self.alice.save(update_fields=["is_staff"])
        self.client.force_login(self.alice)
        url = f"/api/v1/console/lms-sources/{row.pk}"
        result = self.client.patch(
            url, data=json.dumps({"title": "Local edited display"}), content_type="application/json"
        )
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["title"], "Local edited display")
        preview = self.client.get(url + "/preview")
        self.assertEqual(preview.status_code, 200)
        self.assertEqual(len(preview.json()["items"]), 2)
        self.assertNotIn("isCorrect", json.dumps(preview.json()))
        self.assertNotIn("secret explanation", json.dumps(preview.json()))
        for archived in [True, False]:
            result = self.client.post(
                url + "/archive", data=json.dumps({"archived": archived}), content_type="application/json"
            )
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json()["archived"], archived)
            self.assertFalse(result.json()["is_public"])
        row.refresh_from_db()
        self.assertEqual(row.latest_revision.payload["module"]["title"], "Source title")
        with tenant_context(user_id=self.alice.pk):
            self.assertEqual(lms_services.access_for(self.alice, access.pk).pk, access.pk)

    def test_expired_attempt_has_a_saved_result_and_a_counted_retake(self):
        row, access = self.ready()
        with tenant_context(user_id=self.alice.pk):
            attempt = lms_services.start_attempt(user=self.alice, access_id=access.pk, component_id="c2")
            LmsAttempt.objects.filter(pk=attempt.pk).update(started_at=timezone.now() - timedelta(hours=2))
            result = lms_services.submit_attempt(
                user=self.alice, access_id=access.pk, attempt_id=attempt.pk, answers={"1": 11}
            )
            self.assertEqual(result.status, "graded")
            self.assertTrue(result.result["timed_out"])
            self.assertEqual(result.result["grade_pct"], 0)
            second = lms_services.start_attempt(user=self.alice, access_id=access.pk, component_id="c2")
            self.assertEqual(second.attempt_no, 2)

    def test_console_grant_is_idempotent_and_revocation_is_immediate(self):
        row, access = self.ready()
        self.alice.is_staff = True
        self.alice.save(update_fields=["is_staff"])
        self.client.force_login(self.alice)
        url = f"/api/v1/console/lms-sources/{row.pk}/grants"
        body = json.dumps({"user_id": str(self.bob.pk), "grant_key": "staff-test-idempotent-right"})
        first = self.client.post(url, data=body, content_type="application/json")
        second = self.client.post(url, data=body, content_type="application/json")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json()["id"], second.json()["id"])
        page = self.client.get(url)
        self.assertEqual(len(page.json()["items"]), 2)
        revoked = self.client.post(url + f"/{first.json()['id']}/revoke")
        self.assertEqual(revoked.status_code, 200)
        self.assertEqual(revoked.json()["status"], "revoked")
        self.client.force_login(self.bob)
        denied = self.client.get(f"/api/v1/learning/lms/{first.json()['id']}")
        self.assertEqual(denied.status_code, 403)
        self.assertIn(self.client.get(url).status_code, (401, 403))

    def test_staff_sync_route_is_not_shadowed_by_the_material_detail_route(self):
        self.alice.is_staff = True
        self.alice.save(update_fields=["is_staff"])
        self.client.force_login(self.alice)
        metrics = {
            name: 0
            for name in (
                "new_courses",
                "new_revisions",
                "inventory_items",
                "content_modules",
                "requests",
                "response_bytes",
                "retries",
            )
        }
        with patch("apps.platform.console.lms_sources.sync_source", return_value=metrics) as sync:
            response = self.client.post(
                "/api/v1/console/lms-sources/sync",
                data=json.dumps({"module_ids": ["m1"]}),
                content_type="application/json",
            )
        self.assertEqual(response.status_code, 200)
        sync.assert_called_once_with(content_module_ids=["m1"], full=False)

    def test_private_company_mapping_cannot_be_granted_as_personal_access(self):
        from apps.catalog.models import Course
        from apps.org.services import create_organization

        row, access = self.ready()
        with tenant_context(user_id=self.alice.pk):
            org = create_organization(
                name="Private material company", slug="private-material", owner=self.alice
            )
        with tenant_context(staff=True):
            course = Course.objects.create(
                title="Private",
                slug="private-mapped",
                ownership="organization",
                owner_org_id=org.pk,
                created_by=self.alice,
            )
            row.course = course
            row.save()
            with self.assertRaises(ServiceError) as error:
                lms_services.grant(
                    user=self.bob, source_course=row, grant_key="private-mapping-personal-denied"
                )
        self.assertEqual(error.exception.code, "company_enrolment_required")

    def test_public_video_is_read_from_the_pinned_copy_without_an_lms_call(self):
        body = bundle()
        body["payload"]["components"][0]["assets"] = [
            {"id": "video", "kind": "video", "uri": "https://youtu.be/synthetic"}
        ]
        row, access = self.ready(body)
        self.client.force_login(self.alice)
        with patch("apps.catalog.lms_source.ApprenticeSource") as source:
            response = self.client.get(f"/api/v1/learning/lms/{access.pk}/components/c1/assets/video")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["url"], "https://youtu.be/synthetic")
        source.assert_not_called()

    def test_repeated_source_summaries_are_not_repeated_in_the_reading_body(self):
        component = bundle()["payload"]["components"][0]
        component["description"] = "Shared introduction"
        component["settings"] = {
            "shortDescription": "Shared introduction",
            "readingContent": "<p>Shared introduction</p><p>Full chapter</p>",
            "reflectionPrompt": "A unique reflection",
        }
        body = lms_services.activity_body(component)
        self.assertEqual(body.count("Shared introduction"), 1)
        self.assertIn("Full chapter", body)
        self.assertIn("A unique reflection", body)

    def test_private_grant_cache_reuses_source_request_but_still_checks_revocation(self):
        body = bundle()
        body["payload"]["components"][0]["assets"] = [
            {"id": "file", "kind": "reading", "uri": "/curriculum_api/curriculum/uploads/synthetic.pdf"}
        ]
        row, access = self.ready(body)
        self.client.force_login(self.alice)
        url = f"/api/v1/learning/lms/{access.pk}/components/c1/assets/file"
        result = {
            "url": "https://files.example.test/synthetic.pdf?read=synthetic",
            "kind": "reading",
            "expires_at": (timezone.now() + timedelta(minutes=5)).isoformat(),
        }
        with patch("apps.catalog.lms_source.ApprenticeSource") as source:
            source.return_value.__enter__.return_value.media.return_value = result
            self.assertEqual(self.client.get(url).status_code, 200)
            self.assertEqual(self.client.get(url).status_code, 200)
            self.assertEqual(source.return_value.__enter__.return_value.media.call_count, 1)
            with tenant_context(staff=True):
                lms_services.revoke(access)
            self.assertEqual(self.client.get(url).status_code, 403)

    def test_readiness_blocks_private_quiz_images_and_non_https_media(self):
        body = bundle()
        question = body["payload"]["quizzes"][0]["questions"][0]
        question["imageUrl"] = "https://private.blob.core.windows.net/files/question.png"
        self.assertIn("quiz_image_grant_required:c2", inspect_content(body))
        historic = SimpleNamespace(revision=SimpleNamespace(payload=body["payload"]))
        with self.assertRaises(ServiceError) as error:
            lms_services._quiz(historic, body["payload"]["components"][1])
        self.assertEqual(error.exception.code, "quiz_media_unavailable")
        question["imageUrl"] = "https://www.kentbusinesscollege.org/wp-content/uploads/question.png"
        self.assertNotIn("quiz_image_grant_required:c2", inspect_content(body))
        question.update(type="image_matching", imageUrl="")
        question["answers"] = [
            {
                "id": 11,
                "text": json.dumps(
                    {"imageUrl": "/curriculum_api/curriculum/uploads/private.png", "right": "A"}
                ),
                "isCorrect": True,
            }
        ]
        self.assertIn("quiz_image_grant_required:c2", inspect_content(body))
        body["payload"]["components"][0]["assets"] = [
            {
                "id": "unsafe",
                "kind": "reading",
                "uri": "http://lms.kentbusinesscollege.org/curriculum_api/curriculum/uploads/file.pdf",
            }
        ]
        self.assertIn("unsupported_media:c1", inspect_content(body))

    def test_final_timed_out_attempt_is_saved_when_retake_is_refused(self):
        body = bundle()
        body["payload"]["quizzes"][0].update(limit_attempts=True, duration=1, time_unit="seconds")
        body["payload"]["components"][1]["settings"]["attemptsAllowed"] = 1
        _, access = self.ready(body)
        with tenant_context(user_id=self.alice.pk):
            first = lms_services.start_attempt(user=self.alice, access_id=access.pk, component_id="c2")
            LmsAttempt.objects.filter(pk=first.pk).update(started_at=timezone.now() - timedelta(minutes=1))
            with self.assertRaises(ServiceError) as error:
                lms_services.start_attempt(user=self.alice, access_id=access.pk, component_id="c2")
            self.assertEqual(error.exception.code, "attempt_limit")
            first.refresh_from_db()
            self.assertEqual(first.status, "graded")
            self.assertTrue(first.result["timed_out"])
            self.assertEqual(LmsAttempt.objects.filter(access=access).count(), 1)

    def test_live_and_mix_publication_require_their_own_workflows(self):
        row, _ = self.ready()
        self.alice.is_staff = True
        self.alice.save(update_fields=["is_staff"])
        self.client.force_login(self.alice)
        url = f"/api/v1/console/lms-sources/{row.pk}"
        for kind in ("live", "mix", "review"):
            changed = self.client.patch(
                url, data=json.dumps({"delivery_kind": kind}), content_type="application/json"
            )
            self.assertEqual(changed.status_code, 200)
            result = self.client.post(
                url + "/publication", data=json.dumps({"visible": True}), content_type="application/json"
            )
            self.assertEqual(result.status_code, 409)
        self.client.patch(
            url, data=json.dumps({"delivery_kind": "recorded"}), content_type="application/json"
        )
        result = self.client.post(
            url + "/publication", data=json.dumps({"visible": True}), content_type="application/json"
        )
        self.assertEqual(result.status_code, 200)
        self.assertTrue(result.json()["is_public"])
