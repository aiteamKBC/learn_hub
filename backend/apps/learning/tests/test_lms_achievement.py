"""Required progress and owned award evidence cannot be replaced by declared time."""

from copy import deepcopy
from decimal import Decimal
from unittest.mock import patch

from django.db import DatabaseError, transaction
from django.utils import timezone

from apps.catalog.models import Course, CourseVersion
from apps.learning import lms_achievement, lms_services
from apps.learning.lms_achievement_models import LmsAchievement
from apps.learning.lms_models import LmsProgress
from apps.learning.lms_work_models import LmsSubmission
from apps.learning.models import Certificate, Enrollment
from core.errors import ServiceError
from core.tenancy import tenant_context
from core.tests.base import SchemaTransactionTestCase

from . import test_lms_work as work_tests


class LocalAchievementTests(SchemaTransactionTestCase):
    def setUp(self):
        work_tests.LocalLmsWorkTests.setUp(self)
        self.components = [
            {
                "id": "c1",
                "type": "reading",
                "title": "Required reading",
                "expected_otjh": "2.5",
                "settings": {},
                "week_id": "w1",
            },
            {
                "id": "optional",
                "type": "reading",
                "title": "Optional reading",
                "expected_otjh": "0",
                "settings": {},
                "week_id": "w1",
            },
        ]
        self.outline = {
            "components": self.components,
            "weeks": [{"id": "w1", "title": "Source week", "display_order": 1}],
            "source_revision": "source-1",
        }
        self.reader = patch(
            "apps.learning.lms_services.content_outline", side_effect=lambda *a, **kw: deepcopy(self.outline)
        )
        self.reader.start()
        self.addCleanup(self.reader.stop)
        with tenant_context(staff=True):
            course = Course.objects.create(
                title="Local commercial descriptor",
                slug="local-award",
                status="published",
                ownership="platform",
                created_by=self.staff,
            )
            version = CourseVersion.objects.create(course=course, number=1, status="published")
            course.live_version = version
            course.save()
            self.enrollment = Enrollment.objects.create(
                user=self.user, course=course, enrolled_at=timezone.now(), source="free"
            )
            self.access.enrollment = self.enrollment
            self.access.save()

    def complete(self):
        return LmsProgress.objects.create(
            access=self.access,
            revision=self.access.revision,
            user=self.user,
            component_id="c1",
            completed_at=timezone.now(),
        )

    def test_optional_material_is_not_in_required_denominator_and_empty_never_awards(self):
        with tenant_context(user_id=self.user.pk):
            self.complete()
            report = lms_achievement.report(self.access)
            self.assertEqual(report["progress_pct"], 100)
            self.assertEqual(report["required_count"], 1)
            self.assertEqual(report["completed_allocated_hours"], Decimal("2.5"))
            self.assertTrue(report["certificate_eligible"])
            self.assertIsNone(report["official_otjh"])
            self.assertEqual(lms_services.player(self.access)["progress_pct"], 100)
            self.components[0]["expected_otjh"] = 0
            self.assertFalse(lms_achievement.report(self.access)["certificate_eligible"])

    def test_claim_is_owned_idempotent_preserves_a_small_award_snapshot_and_never_copies_content(self):
        with tenant_context(user_id=self.user.pk), patch("apps.learning.services._award_badges_later"):
            self.complete()
            cert = lms_achievement.claim(user=self.user, access_id=self.access.pk)
            cert.refresh_from_db()
            self.assertEqual(lms_achievement.claim(user=self.user, access_id=self.access.pk).pk, cert.pk)
            row = LmsAchievement.objects.get(access=self.access)
            self.assertEqual(row.snapshot["required_component_ids"], ["c1"])
            self.assertNotIn("components", row.snapshot)
            self.assertEqual(cert.user_id, self.user.pk)
            self.assertEqual(cert.course_id, self.enrollment.course_id)
            self.assertIsNone(cert.cpd_hours)
            self.components.append({**self.components[0], "id": "new-required"})
            self.assertEqual(lms_achievement.report(self.access)["certificate_id"], cert.pk)
        with tenant_context(user_id=self.other.pk):
            self.assertFalse(LmsAchievement.objects.filter(access=self.access).exists())

    def test_declared_and_reviewed_hours_never_complete_an_activity_or_manufacture_official_credit(self):
        with tenant_context(user_id=self.user.pk):
            work = LmsSubmission.objects.create(
                access=self.access,
                user=self.user,
                component_id="c1",
                source_context={"workflow": "reflection"},
                payload={"reflection": {"actualTimeHours": 4}},
                status="draft",
            )
            report = lms_achievement.report(self.access)
            self.assertEqual(report["declared_hours"], 4)
            self.assertEqual(report["reviewed_declared_hours"], 0)
            self.assertFalse(report["certificate_eligible"])
            work.status = "accepted"
            work.reviewed_at = timezone.now()
            work.save()
            self.assertEqual(lms_achievement.report(self.access)["reviewed_declared_hours"], 4)
            self.assertFalse(lms_achievement.report(self.access)["certificate_eligible"])

    def test_current_quiz_review_and_media_proof_are_required_even_when_old_completed_flag_exists(self):
        with tenant_context(user_id=self.user.pk):
            progress = self.complete()
            self.components[0]["type"] = "quiz"
            self.assertFalse(lms_achievement.report(self.access)["certificate_eligible"])
            self.components[0]["type"] = "video"
            self.components[0]["settings"] = {"durationSeconds": 120, "requiredProgressPercentage": 80}
            progress.watched_intervals = [[0, 10]]
            progress.save()
            self.assertFalse(lms_achievement.report(self.access)["certificate_eligible"])
            self.components[0]["type"] = "reading"
            self.components[0]["reflection_required"] = True
            self.assertFalse(lms_achievement.report(self.access)["certificate_eligible"])

    def test_missing_source_new_required_scope_and_revocation_fail_closed(self):
        with tenant_context(user_id=self.user.pk):
            with self.assertRaises(ServiceError):
                lms_achievement.claim(user=self.user, access_id=self.access.pk)
            self.complete()
            self.access.entitlement_scope = {"component_ids": ["c1"]}
            self.access.save()
            self.assertFalse(lms_achievement.report(self.access)["certificate_eligible"])
            self.access.status = "revoked"
            self.access.save()
            with self.assertRaises(ServiceError):
                lms_achievement.claim(user=self.user, access_id=self.access.pk)

    def test_typed_endpoints_reject_other_student_and_repeated_claim_returns_same_certificate(self):
        base = f"/api/v1/learning/lms/{self.access.pk}"
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(base + "/achievement").status_code, 404)
        self.assertEqual(self.client.post(base + "/certificate").status_code, 404)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(base + "/achievement").status_code, 200)
        self.assertEqual(self.client.post(base + "/certificate").status_code, 409)
        with tenant_context(user_id=self.user.pk):
            self.complete()
        with patch("apps.learning.services._award_badges_later"):
            first = self.client.post(base + "/certificate")
            self.assertEqual(first.status_code, 200, first.content)
            self.assertEqual(self.client.post(base + "/certificate").json(), first.json())

    def test_numeric_source_wire_values_are_finite_positive_and_not_boolean(self):
        for value in (None, False, True, 0, -1, "NaN", "Infinity", "-2", "n/a"):
            self.assertEqual(lms_achievement.hours(value), 0)
        for value in (1, 2.5, "2.50", Decimal("2.50")):
            self.assertGreater(lms_achievement.hours(value), 0)

    def test_database_rejects_award_linked_to_another_students_certificate(self):
        with tenant_context(staff=True):
            other = Enrollment.objects.create(
                user=self.other, course=self.enrollment.course, source="free", enrolled_at=timezone.now()
            )
            cert = Certificate.objects.create(
                enrollment=other,
                course=self.enrollment.course,
                course_version_id=self.enrollment.course.live_version_id,
                recipient_name="Other local student",
                course_title="Local course",
                issued_at=timezone.now(),
            )
            with self.assertRaises(DatabaseError), transaction.atomic():
                LmsAchievement.objects.create(access=self.access, certificate=cert, user=self.user)

    def test_source_outage_preserves_work_and_cannot_issue_an_unverified_award(self):
        with tenant_context(user_id=self.user.pk):
            self.complete()
            with patch(
                "apps.learning.lms_services.content_outline",
                side_effect=ServiceError("source_unavailable", "Source temporarily unavailable.", status=503),
            ):
                with self.assertRaises(ServiceError):
                    lms_achievement.claim(user=self.user, access_id=self.access.pk)
            self.assertTrue(LmsProgress.objects.filter(access=self.access).exists())
            self.assertFalse(Certificate.objects.filter(enrollment=self.enrollment).exists())

    def test_enrolment_revoked_during_source_refresh_cannot_be_completed_by_a_claim(self):
        def changed(*args, **kwargs):
            Enrollment.objects.filter(pk=self.enrollment.pk).update(status="revoked")
            return deepcopy(self.outline)

        with tenant_context(user_id=self.user.pk):
            self.complete()
            with patch("apps.learning.lms_services.content_outline", side_effect=changed):
                with self.assertRaises(ServiceError):
                    lms_achievement.claim(user=self.user, access_id=self.access.pk)
            self.assertFalse(Certificate.objects.filter(enrollment=self.enrollment).exists())


class LocalAchievementAttendanceTests(SchemaTransactionTestCase):
    def setUp(self):
        from . import test_lms_attendance as attendance_tests

        attendance_tests.LocalAttendanceTests.setUp(self)

    def preview(self, occurrence="past"):
        from . import test_lms_attendance as attendance_tests

        return attendance_tests.LocalAttendanceTests.preview(self, occurrence)

    def record(self, **changes):
        from . import test_lms_attendance as attendance_tests

        return attendance_tests.LocalAttendanceTests.record(self, **changes)

    def test_changed_source_schedule_or_absence_cannot_count_towards_an_award(self):
        self.assertEqual(self.record(attended_seconds=600).status_code, 200)
        with tenant_context(user_id=self.user.pk):
            record = lms_achievement.report(self.access)
            self.assertEqual(record["required_completed_count"], 1)
            self.assertEqual(record["verified_attendance_hours"], Decimal(1) / 6)
        self.payload["occurrences"][0]["session_number"] = 99
        with tenant_context(user_id=self.user.pk):
            record = lms_achievement.report(self.access)
            self.assertEqual(record["required_completed_count"], 0)
            self.assertEqual(record["verified_attendance_hours"], 0)
