"""Explicit staff verification, scope/version checks, correction and learner privacy."""

import json
from copy import deepcopy
from datetime import timedelta
from unittest.mock import patch

from apps.identity.models import User
from apps.learning import lms_attendance, lms_completion, lms_delivery
from apps.learning.lms_attendance_models import LmsAttendance, LmsAttendanceRevision
from apps.learning.lms_models import LmsProgress
from apps.learning.lms_work_models import LmsSubmission
from core.tenancy import tenant_context
from core.tests.base import SchemaTransactionTestCase

from . import test_lms_delivery as delivery_tests


class LocalAttendanceTests(SchemaTransactionTestCase):
    def setUp(self):
        delivery_tests.LmsDeliveryTests.setUp(self)
        self.staff = User.objects.create_user("attendance-staff@example.test", "x", is_staff=True)
        self.access = delivery_tests.LmsDeliveryTests.grant(self, "live")
        self.components = {
            key: {
                "id": key,
                "type": "live_session",
                "title": "Actual authored lecture",
                "settings": {},
                "expected_otjh": 2.5,
            }
            for key in ("c1", "c2")
        }
        for target in (
            "apps.learning.lms_attendance.component_for",
            "apps.learning.lms_services.component_for",
        ):
            reader = patch(
                target, side_effect=lambda access, identity, **kwargs: deepcopy(self.components[identity])
            )
            reader.start()
            self.addCleanup(reader.stop)
        for target in (
            "apps.learning.lms_attendance.content_outline",
            "apps.learning.lms_services.content_outline",
        ):
            reader = patch(
                target, side_effect=lambda *a, **k: {"components": list(deepcopy(self.components).values())}
            )
            reader.start()
            self.addCleanup(reader.stop)
        self.base = f"/api/v1/console/lms-sources/{self.course.pk}/grants/{self.access.pk}/attendance"
        self.client.force_login(self.staff)

    def preview(self, occurrence="past"):
        response = self.client.get(self.base)
        self.assertEqual(response.status_code, 200, response.content)
        return next(row for row in response.json()["items"] if row["occurrence_id"] == occurrence)

    def record(self, *, occurrence="past", **changes):
        row = self.preview(occurrence)
        data = {
            "expected_version": row["version"],
            "expected_fingerprint": row["fingerprint"],
            "status": "present",
            "attended_seconds": None,
            "completion_override": False,
            "reason": "Verified against the actual signed tutor register.",
            "evidence_reference": "Private class roster reference; not shared with learners.",
        } | changes
        return self.client.post(
            self.base + "/" + occurrence, json.dumps(data), content_type="application/json"
        )

    def test_staff_verified_presence_completes_the_unique_lecture_and_private_roster_stays_private(self):
        self.assertTrue(self.preview()["can_record"])
        saved = self.record()
        self.assertEqual(saved.status_code, 200, saved.content)
        with tenant_context(staff=True):
            self.assertIsNotNone(LmsProgress.objects.get(component_id="c1").completed_at)
            self.assertEqual(LmsAttendanceRevision.objects.count(), 1)
        self.client.force_login(self.user)
        response = self.client.get(f"/api/v1/learning/lms/{self.access.pk}/attendance")
        self.assertEqual(response.status_code, 200, response.content)
        past = response.json()["items"][0]
        self.assertEqual(past["status"], "present")
        self.assertEqual(past["verification_method"], "staff_verified")
        self.assertIsNone(past["attended_seconds"])
        self.assertFalse(past["can_record"])
        self.assertEqual(past["history"], [])
        self.assertNotIn("Private class roster", response.content.decode())
        with tenant_context(user_id=self.user.pk):
            self.assertEqual(lms_delivery.player(self.access)["sessions"][0]["attendance_status"], "present")
        self.assertIn("no-store", response["Cache-Control"])

    def test_learners_cannot_verify_or_read_another_learner_and_rls_hides_the_rows(self):
        self.assertEqual(self.record().status_code, 200)
        self.client.force_login(self.other)
        self.assertEqual(
            self.client.get(f"/api/v1/learning/lms/{self.access.pk}/attendance").status_code, 404
        )
        self.assertEqual(self.client.get(self.base).status_code, 403)
        self.assertEqual(
            self.client.post(self.base + "/past", "{}", content_type="application/json").status_code, 403
        )
        with tenant_context(user_id=self.other.pk):
            self.assertFalse(LmsAttendance.objects.exists())
            self.assertFalse(LmsAttendanceRevision.objects.exists())

    def test_future_cancelled_changed_and_recorded_deliveries_cannot_be_verified(self):
        self.assertFalse(self.preview("future")["can_record"])
        self.assertEqual(self.record(occurrence="future").status_code, 409)
        self.assertEqual(self.record(expected_fingerprint="0" * 64).status_code, 409)
        previous = self.preview()["fingerprint"]
        self.payload["occurrences"][0]["end_at"] = (self.now - timedelta(days=4)).isoformat()
        self.assertEqual(self.record(expected_fingerprint=previous).status_code, 409)
        self.payload["occurrences"][0]["status"] = "cancelled"
        row = {
            "expected_version": 0,
            "expected_fingerprint": previous,
            "status": "present",
            "reason": "A cancelled session must never be marked present.",
        }
        self.assertEqual(
            self.client.post(
                self.base + "/past", json.dumps(row), content_type="application/json"
            ).status_code,
            404,
        )
        self.payload["occurrences"][0]["status"] = "scheduled"
        recorded = delivery_tests.LmsDeliveryTests.grant(self, "recorded", user=self.other)
        self.base = f"/api/v1/console/lms-sources/{self.course.pk}/grants/{recorded.pk}/attendance"
        self.assertFalse(self.preview()["can_record"])
        self.assertEqual(self.record().status_code, 409)

    def test_absence_correction_recalculates_completion_and_keeps_versions(self):
        self.assertEqual(self.record().status_code, 200)
        stale = self.record(expected_version=0)
        self.assertEqual(stale.status_code, 409)
        corrected = self.record(
            status="absent",
            attended_seconds=0,
            reason="Corrected after checking the original signed register.",
        )
        self.assertEqual(corrected.status_code, 200, corrected.content)
        with tenant_context(staff=True):
            self.assertIsNone(LmsProgress.objects.get(component_id="c1").completed_at)
            self.assertEqual(LmsAttendanceRevision.objects.count(), 2)
            self.assertEqual(
                LmsAttendanceRevision.objects.order_by("version").first().snapshot["status"], "present"
            )

    def test_learning_review_is_separate_and_a_manual_completion_override_is_explicit(self):
        self.components["c1"]["coach_validation_required"] = True
        self.assertEqual(self.record().status_code, 200)
        with tenant_context(staff=True):
            self.assertFalse(LmsProgress.objects.exists())
        override = self.record(
            completion_override=True,
            reason="Explicitly confirmed lecture completion after checking the register and work.",
        )
        self.assertEqual(override.status_code, 200, override.content)
        with tenant_context(staff=True):
            self.assertIsNotNone(LmsProgress.objects.get(component_id="c1").completed_at)
            self.assertTrue(LmsAttendance.objects.get().completion_override)
            self.assertFalse(LmsSubmission.objects.exists())

    def test_existing_review_and_presence_combine_but_neither_invents_attendance(self):
        self.components["c1"]["reflection_required"] = True
        with tenant_context(staff=True):
            LmsSubmission.objects.create(
                access=self.access,
                user=self.user,
                component_id="c1",
                topic_id="",
                status="accepted",
                source_context={"workflow": "reflection"},
            )
            self.assertFalse(lms_completion.complete_reviewed(self.access, self.components["c1"]))
        self.assertEqual(self.record().status_code, 200)
        with tenant_context(staff=True):
            self.assertIsNotNone(LmsProgress.objects.get(component_id="c1").completed_at)

    def test_measured_presence_cannot_exceed_duration_and_absence_has_no_time_or_override(self):
        self.assertEqual(self.record(attended_seconds=7200).status_code, 400)
        self.assertEqual(self.record(attended_seconds=True).status_code, 422)
        self.assertEqual(self.record(status="absent", attended_seconds=1).status_code, 400)
        self.assertEqual(self.record(status="absent", completion_override=True).status_code, 400)
        with tenant_context(staff=True):
            self.assertFalse(LmsAttendance.objects.exists())

    def test_changed_occurrence_makes_old_evidence_stale_and_cannot_move_it_to_a_new_session(self):
        self.assertEqual(self.record().status_code, 200)
        self.payload["occurrences"][0]["end_at"] = (self.now - timedelta(days=4)).isoformat()
        current = self.preview()
        self.assertTrue(current["stale"])
        self.assertEqual(current["status"], "unconfirmed")
        self.assertEqual(current["previous_status"], "present")
        with tenant_context(staff=True):
            self.assertFalse(lms_attendance.reconcile(self.access, self.components["c1"]))
            self.assertEqual(LmsAttendanceRevision.objects.count(), 1)

    def test_ambiguous_live_links_and_self_verification_are_rejected(self):
        self.payload["occurrences"][0]["component_ids"] = ["c1", "c2"]
        self.assertFalse(self.preview()["can_record"])
        self.assertEqual(self.record().status_code, 409)
        self.payload["occurrences"][0]["component_ids"] = ["c1"]
        own = delivery_tests.LmsDeliveryTests.grant(self, "live", user=self.staff)
        self.base = f"/api/v1/console/lms-sources/{self.course.pk}/grants/{own.pk}/attendance"
        self.assertFalse(self.preview()["can_record"])
        self.assertEqual(self.record().status_code, 403)
