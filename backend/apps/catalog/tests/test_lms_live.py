"""Metadata-only discovery, editable mappings and authoritative learner reads."""

import json
from copy import deepcopy
from unittest.mock import patch

from django.core.cache import cache

from apps.catalog.lms_live import LIVE_MARKER, read_live
from apps.catalog.lms_models import LmsContentRevision, LmsCourse
from apps.catalog.lms_registry import sync_registry
from apps.catalog.lms_source import RequestMetrics, SourceError
from apps.catalog.models import Course, LearningPathItem
from apps.identity.models import User
from apps.learning import lms_services
from apps.learning.lms_models import LmsAttempt
from core.tenancy import tenant_context
from core.tests.base import SchemaTransactionTestCase

from .test_lms_mirror import CONFIG, bundle


def metadata(identity="m1", **changes):
    return {
        "id": identity,
        "title": "Source course",
        "source_present": True,
        "week_count": 1,
        "component_count": 2,
        "component_types": ["reading", "quiz"],
        "source_type": "module_authoring",
        "source_id": "origin-1",
        "programme_id": "p1",
        "programme_name": "Source programme",
        "description": "<p>Marketing summary</p>",
        **changes,
    }


class RegistrySource:
    def __init__(self, rows):
        self.rows = rows
        self.metrics = RequestMetrics(4, 4000, 0)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def capabilities(self):
        return {"storage": "source", "writes": False}

    def catalogue(self, known_revision=None):
        return deepcopy(self.rows), "catalogue-fingerprint"


class AuthoritativeLmsTests(SchemaTransactionTestCase):
    def test_recorded_checkout_checks_current_source_readiness_after_publication(self):
        from apps.catalog.lms_catalog import purchase_bindings
        from core.errors import ServiceError

        row, _ = self.ready()
        row.is_public = True
        row.save()
        outline = bundle()["payload"]
        outline["components"][0]["type"] = "assignment"
        with (
            tenant_context(user_id=self.learner.pk),
            patch("apps.learning.lms_services.read_live", return_value={"payload": outline}),
            patch("apps.catalog.lms_live.read_live", return_value={"payload": {}}),
            self.assertRaises(ServiceError) as blocked,
        ):
            purchase_bindings([row.course])
        self.assertEqual(blocked.exception.code, "source_delivery_not_ready")

    def test_mixed_delivery_is_reviewed_before_payment_and_keeps_its_purchased_scope(self):
        from datetime import timedelta

        from django.utils import timezone

        from apps.catalog.lms_catalog import purchase_bindings
        from apps.commerce import services as commerce
        from apps.commerce.models import CoursePrice, PriceTier
        from apps.learning.lms_models import LmsAccess
        from core.errors import ServiceError

        self.sync([metadata(group_id="g1", cohort_id="co1", session_count=1, future_occurrence_count=1)])
        row = LmsCourse.objects.select_related("latest_revision", "course").get()
        row.delivery_kind = "mix"
        row.manual_fields = ["delivery_kind"]
        row.save()
        outline = bundle()["payload"]
        outline["components"] = [{**outline["components"][0], "type": "live_session", "settings": {}}]
        now = timezone.now()
        delivery = {
            "module": {"id": "m1", "group_id": "g1", "cohort_id": "co1", "end_date": "2027-01-31"},
            "schedule_module_id": "m1",
            "occurrences": [
                {
                    "id": "future",
                    "series_id": "s1",
                    "session_number": 1,
                    "start_at": (now + timedelta(days=5)).isoformat(),
                    "end_at": (now + timedelta(days=5, hours=1)).isoformat(),
                    "timezone": "GMT Standard Time",
                    "status": "scheduled",
                    "join_url": "https://teams.microsoft.com/l/meeting",
                    "component_ids": ["c1"],
                    "recordings": [],
                }
            ],
        }
        CoursePrice.objects.create(
            course=row.course, tier=PriceTier.objects.filter(is_active=True, gbp_minor__gt=0).first()
        )
        self.client.force_login(self.staff)
        with (
            patch("apps.learning.lms_services.read_live", return_value={"payload": outline}),
            patch(
                "apps.learning.lms_delivery.source_delivery", side_effect=lambda *a, **k: deepcopy(delivery)
            ),
        ):
            response = self.client.post(
                f"/api/v1/console/lms-sources/{row.pk}/publication",
                json.dumps({"visible": True}),
                content_type="application/json",
            )
            self.assertEqual(response.status_code, 200, response.content)
            row.course.refresh_from_db()
            with (
                tenant_context(user_id=self.learner.pk),
                patch(
                    "apps.commerce.services.gateway.create_checkout_session",
                    return_value={"id": "cs_mix_local", "url": "https://checkout.example.test/mix"},
                ),
                patch("apps.commerce.services.notify_order_paid"),
                patch("apps.commerce.services._receipt"),
            ):
                order = commerce.create_order(user=self.learner, course_ids=[row.course_id], currency="GBP")[
                    "order"
                ]
                delivery["module"]["end_date"] = "2028-01-31"
                commerce.fulfil_order(
                    order_id=order.pk,
                    payment_intent="pi_mix_local",
                    amount_minor=order.total_minor,
                    currency="GBP",
                )
                access = LmsAccess.objects.get()
                self.assertEqual(access.entitlement_scope["delivery_kind"], "mix")
                self.assertEqual(access.entitlement_scope["end_date"], "2027-01-31")
                self.assertEqual(access.entitlement_scope["group_id"], "g1")
                delivery["module"]["group_id"] = "different-group"
                with self.assertRaises(ServiceError):
                    purchase_bindings([row.course])
        self.sync([metadata(group_id="different-group", cohort_id="co1", session_count=1)])
        row.refresh_from_db()
        self.assertFalse(row.is_public)
        self.assertIsNotNone(row.published_revision_id)

    def setUp(self):
        self.staff = User.objects.create_user(
            "staff-source@example.test", "x", is_staff=True, is_superuser=True
        )
        self.learner = User.objects.create_user("learner-source@example.test", "x")
        config = patch("apps.catalog.lms_registry.SourceConfig.from_env", return_value=CONFIG)
        config.start()
        self.addCleanup(config.stop)

    def sync(self, rows=None):
        with tenant_context(staff=True):
            result = sync_registry(
                source_factory=lambda: RegistrySource(rows or [metadata()]), actor=self.staff
            )
            for row in LmsCourse.objects.all():
                row.mapping_info["bunny_verification"] = {
                    "eligible": True,
                    "collections": [
                        {
                            "library_id": "798153",
                            "collection_id": "11111111-1111-1111-1111-111111111111",
                            "video_count": 1,
                        }
                    ],
                }
                row.save(update_fields=["mapping_info"])
            return result

    def ready(self):
        self.sync()
        row = LmsCourse.objects.select_related("latest_revision", "connection").get(external_id="m1")
        row.published_revision = row.latest_revision
        row.save()
        with tenant_context(staff=True):
            access = lms_services.grant(
                user=self.learner, source_course=row, grant_key="live-reference-grant"
            )
        return row, access

    def test_full_catalogue_has_no_small_pilot_limit_or_curriculum_copy(self):
        result = self.sync([metadata(f"m{i:03}", source_id=f"origin-{i}") for i in range(236)])
        self.assertEqual(result["inventory_items"], 236)
        self.assertEqual(result["content_modules"], 0)
        self.assertEqual(LmsCourse.objects.count(), 236)
        self.assertFalse(LmsCourse.objects.filter(is_public=True).exists())
        for revision in LmsContentRevision.objects.all():
            self.assertEqual(set(revision.payload), {"storage", "module_id"})
            self.assertEqual(revision.payload["storage"], LIVE_MARKER)
        self.assertEqual(
            self.sync([metadata(f"m{i:03}", source_id=f"origin-{i}") for i in range(236)])["new_courses"], 0
        )

    def test_source_product_cannot_create_a_second_local_curriculum(self):
        from apps.catalog.services import create_draft
        from core.errors import ServiceError

        self.sync()
        row = LmsCourse.objects.select_related("course").get()
        with tenant_context(staff=True), self.assertRaises(ServiceError) as caught:
            create_draft(course=row.course, by=self.staff)
        self.assertEqual(caught.exception.code, "source_curriculum")
        self.assertFalse(row.course.versions.exists())

    def test_management_refresh_uses_a_scoped_staff_context(self):
        from io import StringIO

        from django.core.management import call_command

        output = StringIO()
        with (
            patch("apps.catalog.lms_live.live_enabled", return_value=True),
            patch("apps.catalog.lms_registry.LiveSource", return_value=RegistrySource([metadata()])),
        ):
            call_command("sync_lms_source", stdout=output)
        self.assertEqual(json.loads(output.getvalue())["inventory_items"], 1)
        self.assertEqual(Course.objects.count(), 1)

    def test_an_existing_empty_draft_cannot_add_a_second_source_curriculum(self):
        from apps.catalog.models import CourseVersion
        from apps.catalog.services import add_section
        from core.errors import ServiceError

        self.sync()
        row = LmsCourse.objects.select_related("course").get()
        with tenant_context(staff=True):
            draft = CourseVersion.objects.create(course=row.course, number=1)
            with self.assertRaises(ServiceError) as error:
                add_section(version=draft, title="A duplicate source lesson")
            self.assertEqual(error.exception.code, "source_curriculum")
            self.assertFalse(draft.sections.exists())

    def test_explicit_source_identity_reuses_product_and_programme_membership(self):
        self.sync([metadata(), metadata("m2", group_id="other-group")])
        self.assertEqual(Course.objects.count(), 1)
        self.assertEqual(LearningPathItem.objects.count(), 1)
        self.assertEqual(LmsCourse.objects.values("programme_id").distinct().count(), 1)

    def test_manual_unlink_and_display_changes_survive_author_edits_and_sync(self):
        self.sync()
        row = LmsCourse.objects.get()
        row.title = "Our chosen title"
        row.course = None
        row.programme = None
        row.manual_fields = ["course_id", "programme_id", "title"]
        row.save()
        self.sync([metadata(title="Updated source title")])
        row.refresh_from_db()
        self.assertIsNone(row.course_id)
        self.assertIsNone(row.programme_id)
        self.assertEqual(row.title, "Our chosen title")
        self.assertEqual(row.source_title, "Updated source title")
        self.assertEqual(LmsContentRevision.objects.count(), 1)

    def test_student_reads_current_source_after_edit_without_new_local_version(self):
        row, access = self.ready()
        old = bundle()["payload"]["components"][0]
        new = deepcopy(old)
        new["settings"]["readingContent"] = "<p>Edited in LMS</p>"
        with patch("apps.learning.lms_services.read_live", side_effect=[{"payload": old}, {"payload": new}]):
            self.assertIn("Original lesson", lms_services.component_content(access, "c1")["body"])
            self.assertIn("Edited in LMS", lms_services.component_content(access, "c1")["body"])
        self.assertEqual(LmsContentRevision.objects.count(), 1)
        self.assertNotIn("components", row.latest_revision.payload)

    def test_running_attempt_uses_its_saved_questions_during_source_outage(self):
        row, access = self.ready()
        payload = bundle()["payload"]
        component = payload["components"][1]
        component["quiz"] = payload["quizzes"][0]
        with (
            tenant_context(staff=True),
            patch("apps.learning.lms_services.read_live", return_value={"payload": component}),
        ):
            first = lms_services.start_attempt(user=self.learner, access_id=access.pk, component_id="c2")
        with (
            tenant_context(staff=True),
            patch(
                "apps.learning.lms_services.read_live", side_effect=SourceError("source_unavailable")
            ) as source,
        ):
            second = lms_services.start_attempt(user=self.learner, access_id=access.pk, component_id="c2")
        source.assert_not_called()
        self.assertEqual(first.pk, second.pk)
        with tenant_context(staff=True):
            self.assertEqual(LmsAttempt.objects.count(), 1)

    def test_short_shared_cache_does_not_persist_source_content(self):
        self.sync()
        row = LmsCourse.objects.select_related("connection").get()
        with (
            patch("apps.catalog.lms_live.SourceConfig.from_env", return_value=CONFIG),
            patch("apps.catalog.lms_live.LiveSource") as source,
        ):
            source.return_value.__enter__.return_value.outline.return_value = {"payload": bundle()["payload"]}
            first = read_live(row)
            first["payload"]["module"]["title"] = "mutated client object"
            self.assertNotEqual(read_live(row)["payload"]["module"]["title"], "mutated client object")
            source.return_value.__enter__.return_value.outline.assert_called_once()
            cache.clear()
            read_live(row)
            self.assertEqual(source.return_value.__enter__.return_value.outline.call_count, 2)
        self.assertEqual(set(LmsContentRevision.objects.get().payload), {"storage", "module_id"})

    def test_private_quiz_image_uses_a_scoped_asset_without_revealing_its_stored_url(self):
        import hashlib

        row, access = self.ready()
        payload = bundle()["payload"]
        quiz = payload["quizzes"][0]
        uri = "/curriculum_api/curriculum/uploads/question.png"
        identity = hashlib.sha256(("quiz-image\0" + uri).encode()).hexdigest()[:24]
        quiz["questions"][0]["imageUrl"] = uri + "?sig=expired-private"
        component = payload["components"][1]
        component.update(quiz=quiz, assets=[{"id": identity, "kind": "image", "uri": uri}])
        with (
            tenant_context(staff=True),
            patch("apps.learning.lms_services.read_live", return_value={"payload": component}),
        ):
            attempt = lms_services.start_attempt(user=self.learner, access_id=access.pk, component_id="c2")
            safe = lms_services.safe_quiz(attempt)
        self.assertEqual(safe["questions"][0]["imageAssetId"], identity)
        self.assertEqual(safe["questions"][0]["imageUrl"], "")
        self.assertNotIn("expired-private", json.dumps(safe, default=str))
        self.assertNotIn("isCorrect", json.dumps(safe, default=str))

    def test_admin_publishes_priced_reference_purchase_grants_it_and_hide_stops_new_sales(self):
        from apps.commerce import services as commerce
        from apps.commerce.models import CoursePrice, PriceTier
        from apps.learning.lms_models import LmsAccess

        self.sync()
        row = LmsCourse.objects.select_related("latest_revision", "course").get()
        self.client.force_login(self.staff)
        url = f"/api/v1/console/lms-sources/{row.pk}"
        outline = bundle()["payload"]
        outline["components"][0]["has_body"] = True
        outline["components"][1]["quiz_summary"] = {"question_count": 1, "limit_attempts": False}
        # The purchase flow completes two required activities. Optional activities
        # (no expected OTJH) correctly do not count toward Source achievement.
        for component in outline["components"]:
            component["expected_otjh"] = 1
        with patch("apps.learning.lms_services.read_live", return_value={"payload": outline}):
            missing_price = self.client.post(
                url + "/publication", data=json.dumps({"visible": True}), content_type="application/json"
            )
            self.assertEqual(missing_price.status_code, 409)
            self.assertEqual(missing_price.json()["error"]["code"], "price_required")
            tier = PriceTier.objects.filter(is_active=True, gbp_minor__gt=0).first()
            self.assertIsNotNone(tier)
            CoursePrice.objects.create(course=row.course, tier=tier)
            published = self.client.post(
                url + "/publication", data=json.dumps({"visible": True}), content_type="application/json"
            )
            self.assertEqual(published.status_code, 200, published.content)
        row.course.refresh_from_db()
        self.assertEqual(row.course.status, "published")
        self.assertEqual(row.course.live_version.sections.count(), 0)
        with (
            tenant_context(user_id=self.learner.pk),
            patch("apps.learning.lms_services.read_live", return_value={"payload": outline}),
            patch(
                "apps.commerce.services.gateway.create_checkout_session",
                return_value={"id": "cs_local_live_test", "url": "https://checkout.example.test/local"},
            ),
            patch("apps.commerce.services.notify_order_paid"),
            patch("apps.commerce.services._receipt"),
        ):
            order = commerce.create_order(user=self.learner, course_ids=[row.course_id], currency="GBP")[
                "order"
            ]
            self.assertEqual(LmsAccess.objects.count(), 0)
            commerce.fulfil_order(
                order_id=order.pk,
                payment_intent="pi_local_live_test",
                amount_minor=order.total_minor,
                currency="GBP",
            )
            commerce.fulfil_order(
                order_id=order.pk,
                payment_intent="pi_local_live_test",
                amount_minor=order.total_minor,
                currency="GBP",
            )
            self.assertEqual(LmsAccess.objects.count(), 1)
            access = LmsAccess.objects.get()
            self.assertEqual(access.source_course_id, row.pk)
            self.assertEqual(access.revision.fingerprint, LIVE_MARKER)

            def live_content(source, component_id=None, **kwargs):
                if component_id is None:
                    return {"payload": outline}
                item = deepcopy(next(c for c in outline["components"] if c["id"] == component_id))
                if item["type"] == "quiz":
                    item["quiz"] = outline["quizzes"][0]
                return {"payload": item}

            with patch("apps.learning.lms_services.read_live", side_effect=live_content):
                lms_services.save_progress(
                    user=self.learner, access_id=access.pk, component_id="c1", complete=True
                )
                access.enrollment.refresh_from_db()
                self.assertEqual(float(access.enrollment.progress_pct), 50)
                self.assertEqual(lms_services.player(access)["resume_component_id"], "c2")
                attempt = lms_services.start_attempt(
                    user=self.learner, access_id=access.pk, component_id="c2"
                )
                lms_services.submit_attempt(
                    user=self.learner, access_id=access.pk, attempt_id=attempt.pk, answers={"1": 11}
                )
                access.enrollment.refresh_from_db()
                self.assertEqual(float(access.enrollment.progress_pct), 100)
        hidden = self.client.post(
            url + "/publication", data=json.dumps({"visible": False}), content_type="application/json"
        )
        self.assertEqual(hidden.status_code, 200)
        row.course.refresh_from_db()
        self.assertEqual(row.course.status, "unlisted")
        with tenant_context(user_id=self.learner.pk):
            self.assertEqual(lms_services.access_for(self.learner, access.pk).pk, access.pk)

    def test_manual_placement_and_home_feature_are_real_public_filters(self):
        self.sync()
        row = LmsCourse.objects.select_related("programme__path", "course").get()
        self.client.force_login(self.staff)
        url = f"/api/v1/console/lms-sources/{row.pk}"
        patch_result = self.client.patch(
            url,
            data=json.dumps({"programme_id": None, "category_id": None, "featured": True, "sort_order": 7}),
            content_type="application/json",
        )
        self.assertEqual(patch_result.status_code, 200, patch_result.content)
        self.assertFalse(LearningPathItem.objects.filter(course=row.course).exists())
        self.sync([metadata(title="New source title")])
        row.refresh_from_db()
        self.assertIsNone(row.programme_id)
        self.assertIsNone(row.category_id)
        self.assertTrue(row.featured)
        self.assertEqual(row.sort_order, 7)

    def test_reading_images_are_sanitised_and_redirect_only_after_local_authorisation(self):
        import hashlib
        from datetime import timedelta

        from django.utils import timezone

        row, access = self.ready()
        uri = "/curriculum_api/curriculum/uploads/diagram.png"
        identity = hashlib.sha256(("inline-image\0" + uri).encode()).hexdigest()[:24]
        item = bundle()["payload"]["components"][0]
        item["settings"]["readingContent"] = (
            f'<p>Read this diagram</p><img src="{uri}?sig=private" onerror="alert(1)"><img src="/admin/delete">'
        )
        item["assets"] = [{"id": identity, "kind": "image", "uri": uri}]
        self.client.force_login(self.learner)
        url = f"/api/v1/learning/lms/{access.pk}/components/c1"
        with patch("apps.learning.lms_services.read_live", return_value={"payload": item}):
            result = self.client.get(url)
            self.assertEqual(result.status_code, 200)
            body = result.json()["body"]
            self.assertIn("/images/" + identity, body)
            self.assertNotIn("sig=private", body)
            self.assertNotIn("onerror", body)
            self.assertNotIn("/admin/delete", body)
            with patch("apps.learning.lms_services.LiveSource") as source:
                source.return_value.__enter__.return_value.media.return_value = {
                    "url": "https://files.example.test/diagram.png?read=synthetic",
                    "kind": "image",
                    "expires_at": (timezone.now() + timedelta(minutes=5)).isoformat(),
                }
                image = self.client.get(url + "/images/" + identity)
                self.assertEqual(image.status_code, 302)
                self.assertEqual(image["Cache-Control"], "private, no-store")
                self.client.force_login(self.staff)
                denied = self.client.get(url + "/images/" + identity)
                self.assertEqual(denied.status_code, 404)

    def test_retiring_unused_pilot_copies_never_removes_a_students_history(self):
        from django.utils import timezone

        from apps.catalog.lms_retirement import retire_unused_copies
        from apps.learning.lms_models import LmsAccess

        row, access = self.ready()
        old = LmsContentRevision.objects.create(
            source_course=row,
            fingerprint="unused-copy",
            payload=bundle()["payload"],
            source_as_of=timezone.now(),
        )
        protected = LmsContentRevision.objects.create(
            source_course=row,
            fingerprint="protected-copy",
            payload=bundle()["payload"],
            source_as_of=timezone.now(),
        )
        other = User.objects.create_user("historical-right@example.test", "x")
        with tenant_context(staff=True):
            LmsAccess.objects.create(
                source_course=row,
                revision=protected,
                user=other,
                granted_at=timezone.now(),
                grant_key="historical-copy-protection",
            )
        dry = retire_unused_copies(CONFIG.source_id)
        self.assertEqual(dry, {"eligible": 1, "retired": 0, "protected": 1})
        self.assertIn("components", LmsContentRevision.objects.get(pk=old.pk).payload)
        applied = retire_unused_copies(CONFIG.source_id, apply=True)
        self.assertEqual(applied["retired"], 1)
        self.assertNotIn("components", LmsContentRevision.objects.get(pk=old.pk).payload)
        self.assertIn("components", LmsContentRevision.objects.get(pk=protected.pk).payload)

    def test_grade_commits_when_the_content_cache_is_down(self):
        from django.utils import timezone
        from redis.exceptions import ConnectionError as CacheConnectionError

        from apps.learning.lms_models import LmsAttempt
        from apps.learning.models import Enrollment

        row, access = self.ready()
        content = bundle()["payload"]
        item = content["components"][1]
        item["quiz"] = content["quizzes"][0]
        with tenant_context(staff=True):
            enrollment = Enrollment.objects.create(
                user=self.learner, course=row.course, source="free", enrolled_at=timezone.now()
            )
            access.enrollment = enrollment
            access.save(update_fields=["enrollment", "updated_at"])
            with patch("apps.learning.lms_services.read_live", return_value={"payload": item}):
                attempt = lms_services.start_attempt(
                    user=self.learner, access_id=access.pk, component_id="c2"
                )
            with patch(
                "apps.catalog.lms_live.cache.get", side_effect=CacheConnectionError("cache unavailable")
            ):
                result = lms_services.submit_attempt(
                    user=self.learner, access_id=access.pk, attempt_id=attempt.pk, answers={"1": 11}
                )
            self.assertTrue(result.result["passed"])
            self.assertEqual(LmsAttempt.objects.get(pk=attempt.pk).status, "graded")

    def test_catalogue_jobs_are_coalesced_and_recheck_the_staff_actor(self):
        from apps.catalog.lms_jobs import request_catalogue_sync, request_key
        from apps.catalog.tasks import sync_lms_catalogue_requested_task

        key = request_key(CONFIG.source_id)
        with patch("apps.catalog.tasks.sync_lms_catalogue_requested_task.apply_async") as enqueue:
            first = request_catalogue_sync(self.staff)
            second = request_catalogue_sync(self.staff)
        self.assertTrue(first["queued"] and second["queued"])
        enqueue.assert_called_once()
        params = enqueue.call_args.kwargs["kwargs"]
        self.staff.is_staff = False
        self.staff.save(update_fields=["is_staff"])
        with patch("apps.catalog.lms_registry.sync_registry") as source:
            result = sync_lms_catalogue_requested_task(**params)
        self.assertEqual(result["status"], "forbidden")
        source.assert_not_called()
        self.assertIsNone(cache.get(key))

    def test_admin_can_edit_offline_metadata_during_a_source_outage(self):
        self.sync()
        row = LmsCourse.objects.get()
        self.client.force_login(self.staff)
        url = f"/api/v1/console/lms-sources/{row.pk}"
        with patch("apps.learning.lms_services.read_live", side_effect=SourceError("source_unavailable")):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["readiness_errors"], ["source_temporarily_unavailable"])
            saved = self.client.patch(
                url, data=json.dumps({"caption": "An offline edit"}), content_type="application/json"
            )
            self.assertEqual(saved.status_code, 200)
        row.refresh_from_db()
        self.assertEqual(row.caption, "An offline edit")

    def test_pending_payment_keeps_its_source_identity_and_access_terms_after_admin_remapping(self):
        from django.utils import timezone

        from apps.catalog.lms_publishing import publish_listing
        from apps.commerce import services as commerce
        from apps.commerce.models import CoursePrice, PriceTier
        from apps.learning.lms_models import LmsAccess

        self.sync()
        row = LmsCourse.objects.select_related("course", "latest_revision").get()
        CoursePrice.objects.create(
            course=row.course, tier=PriceTier.objects.filter(is_active=True, gbp_minor__gt=0).first()
        )
        row.published_revision = row.latest_revision
        row.is_public = True
        row.save()
        with (
            tenant_context(staff=True),
            patch("apps.learning.lms_services.read_live", return_value={"payload": bundle()["payload"]}),
        ):
            publish_listing(row, actor=self.staff)
        with (
            tenant_context(user_id=self.learner.pk),
            patch(
                "apps.commerce.services.gateway.create_checkout_session",
                return_value={"id": "cs_pending_binding", "url": "https://checkout.example.test/pending"},
            ),
            patch("apps.catalog.lms_readiness.review", return_value=([], None)),
            patch("apps.commerce.services.notify_order_paid"),
            patch("apps.commerce.services._receipt"),
        ):
            order = commerce.create_order(user=self.learner, course_ids=[row.course_id], currency="GBP")[
                "order"
            ]
            original_course = row.course
            with tenant_context(staff=True):
                original_course.access_days = 1
                original_course.save(update_fields=["access_days", "updated_at"])
                row.course = None
                row.is_public = False
                row.archived_at = timezone.now()
                row.source_present = False
                row.save()
            commerce.fulfil_order(
                order_id=order.pk,
                payment_intent="pi_pending_binding",
                amount_minor=order.total_minor,
                currency="GBP",
            )
            access = LmsAccess.objects.get()
            self.assertEqual(access.source_course_id, row.pk)
            self.assertEqual(access.enrollment.course_id, original_course.pk)
            self.assertIsNone(access.access_expires_at)
            self.assertIsNone(access.enrollment.access_expires_at)
            self.assertEqual(access.entitlement_scope["delivery_kind"], "recorded")
            self.assertEqual(order.items.get().lms_source_course_id, row.pk)
