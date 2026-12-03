"""Group/date isolation, live transitions and honest recording progress."""

from copy import deepcopy
from datetime import timedelta
from unittest.mock import patch

from django.core.cache import cache
from django.http import Http404
from django.utils import timezone

from apps.catalog.lms_live import LIVE_MARKER
from apps.catalog.lms_models import LmsConnection, LmsContentRevision, LmsCourse
from apps.identity.models import User
from apps.learning import lms_delivery, lms_services
from apps.learning.lms_models import LmsAccess, LmsProgress
from core.errors import ServiceError
from core.tenancy import tenant_context
from core.tests.base import SchemaTransactionTestCase


class LmsDeliveryTests(SchemaTransactionTestCase):
    def setUp(self):
        self.user = User.objects.create_user("delivery-local@example.test", "x")
        self.other = User.objects.create_user("delivery-other-local@example.test", "x")
        connection = LmsConnection.objects.create(source_id="delivery-test")
        self.course = LmsCourse.objects.create(
            connection=connection,
            external_id="m1",
            source_title="Source delivery",
            source_present=True,
            delivery_kind="mix",
            source_metadata={
                "group_id": "g1",
                "cohort_id": "cohort1",
                "start_date": "2026-01-01",
                "end_date": "2026-12-31",
            },
            mapping_info={"delivery_scope": {"schedule_module_id": "m1"}},
        )
        revision = LmsContentRevision.objects.create(
            source_course=self.course,
            fingerprint=LIVE_MARKER,
            payload={"storage": LIVE_MARKER, "module_id": "m1"},
            source_as_of=timezone.now(),
            supported=True,
            component_count=2,
            week_count=1,
        )
        self.course.latest_revision = self.course.published_revision = revision
        self.course.save()
        self.now = timezone.now()
        past = self.now - timedelta(days=5)
        future = self.now + timedelta(days=5)
        self.payload = {
            "module": {
                "id": "m1",
                "group_id": "g1",
                "cohort_id": "cohort1",
                "start_date": "2026-01-01",
                "end_date": "2026-12-31",
            },
            "schedule_module_id": "m1",
            "occurrences": [
                {
                    "id": "past",
                    "series_id": "s1",
                    "session_number": 1,
                    "start_at": past.isoformat(),
                    "end_at": (past + timedelta(hours=1)).isoformat(),
                    "timezone": "Europe/London",
                    "status": "scheduled",
                    "join_url": "https://teams.microsoft.com/l/meeting?context=kept",
                    "component_ids": ["c1"],
                    "recordings": [
                        {"id": "a1", "state": "ready", "media_identity": "file1", "duration_seconds": 300}
                    ],
                },
                {
                    "id": "future",
                    "series_id": "s1",
                    "session_number": 2,
                    "start_at": future.isoformat(),
                    "end_at": (future + timedelta(hours=1)).isoformat(),
                    "timezone": "Europe/London",
                    "status": "scheduled",
                    "join_url": "https://teams.microsoft.com/l/meeting?context=kept",
                    "component_ids": ["c2"],
                    "recordings": [],
                },
            ],
        }
        read = patch(
            "apps.learning.lms_delivery.source_delivery",
            side_effect=lambda *args, **kwargs: deepcopy(self.payload),
        )
        read.start()
        self.addCleanup(read.stop)

    def grant(self, kind="mix", user=None):
        self.course.delivery_kind = kind
        self.course.save()
        with tenant_context(staff=True):
            return lms_services.grant(
                user=user or self.user,
                source_course=self.course,
                grant_key="local-delivery-" + str((user or self.user).pk),
            )

    def test_upcoming_is_not_made_live_by_an_early_uploaded_recording(self):
        rows = [deepcopy(self.payload["occurrences"][1])]
        rows[0]["recordings"] = deepcopy(self.payload["occurrences"][0]["recordings"])
        self.assertEqual(lms_delivery.state(rows, self.now), "upcoming")
        self.assertEqual(lms_delivery.state(self.payload["occurrences"], self.now), "mix")
        self.assertEqual(lms_delivery.state(self.payload["occurrences"][:1], self.now), "recorded")

    def test_rights_keep_the_group_and_end_date_when_the_source_delivery_changes(self):
        access = self.grant()
        self.course.source_metadata["end_date"] = "2027-12-31"
        self.course.save()
        self.payload["module"]["end_date"] = "2027-12-31"
        outside = deepcopy(self.payload["occurrences"][1])
        outside.update(id="next-year", start_at="2027-01-02T10:00:00Z", end_at="2027-01-02T11:00:00Z")
        self.payload["occurrences"].append(outside)
        with tenant_context(user_id=self.user.pk):
            self.assertNotIn("next-year", [r["id"] for r in lms_delivery.player(access)["sessions"]])
        new = self.grant(user=self.other)
        with tenant_context(user_id=self.other.pk):
            self.assertIn("next-year", [r["id"] for r in lms_delivery.player(new)["sessions"]])
        self.payload["module"]["group_id"] = "a-different-group"
        with tenant_context(user_id=self.user.pk), self.assertRaises(ServiceError) as changed:
            lms_delivery.player(access)
        self.assertEqual(changed.exception.code, "delivery_changed")

    def test_join_rechecks_live_right_and_current_source_link_without_claiming_attendance(self):
        access = self.grant()
        with tenant_context(user_id=self.user.pk):
            value = lms_delivery.join(user=self.user, access_id=access.pk, occurrence_id="future")
            self.assertIn("context=kept", value["url"])
            self.assertFalse(LmsProgress.objects.exists())
            with self.assertRaises(ServiceError):
                lms_delivery.join(user=self.user, access_id=access.pk, occurrence_id="past")
        self.payload["occurrences"][1]["status"] = "cancelled"
        with tenant_context(user_id=self.user.pk), self.assertRaises(ServiceError):
            lms_delivery.join(user=self.user, access_id=access.pk, occurrence_id="future")

    def test_recorded_right_does_not_inherit_a_future_live_session(self):
        access = self.grant("recorded")
        with tenant_context(user_id=self.user.pk), self.assertRaises(ServiceError) as denied:
            lms_delivery.join(user=self.user, access_id=access.pk, occurrence_id="future")
        self.assertEqual(denied.exception.status, 403)

    def test_source_windows_timezone_keeps_the_summer_local_date(self):
        scope = {"start_date": "2026-07-02", "end_date": "2026-07-02"}
        payload = deepcopy(self.payload)
        row = payload["occurrences"][0]
        row.update(
            start_at="2026-07-01T23:30:00Z", end_at="2026-07-02T00:30:00Z", timezone="GMT Standard Time"
        )
        payload["occurrences"] = [row]
        result = lms_delivery.scoped_occurrences(scope, payload)
        self.assertEqual(result[0]["timezone"], "Europe/London")
        self.assertEqual(row["timezone"], "GMT Standard Time")
        self.assertEqual(lms_delivery.scoped_occurrences({"end_date": "2026-07-01"}, payload), [])
        row["timezone"] = "Unknown timezone"
        with self.assertRaises(ServiceError) as denied:
            lms_delivery.scoped_occurrences(scope, payload)
        self.assertEqual(denied.exception.code, "delivery_timezone_invalid")

    def test_staff_can_explicitly_update_dates_with_history_without_changing_the_purchased_mode(self):
        staff = User.objects.create_user("delivery-admin@example.test", "x", is_staff=True)
        access = self.grant("recorded")
        self.payload["module"]["end_date"] = "2027-12-31"
        self.course.delivery_kind = "mix"
        self.course.save()
        with tenant_context(staff=True):
            updated = lms_delivery.refresh_scope(
                access, by=staff, reason="Extend the same delivery after the source reschedule."
            )
            self.assertEqual(updated.entitlement_scope["end_date"], "2027-12-31")
            self.assertEqual(updated.entitlement_scope["delivery_kind"], "recorded")
            self.assertEqual(
                updated.entitlement_scope["amendment_history"][0]["previous_scope"]["end_date"], "2026-12-31"
            )
            self.assertIsNone(updated.access_expires_at)
            self.payload["module"]["group_id"] = "another-group"
            with self.assertRaises(ServiceError):
                lms_delivery.refresh_scope(
                    updated, by=staff, reason="This must never switch the learner group."
                )
        with tenant_context(user_id=self.user.pk), self.assertRaises(ServiceError):
            lms_delivery.refresh_scope(
                access, by=self.user, reason="A learner cannot expand their own access."
            )

    def test_another_student_and_revoked_right_are_rejected_before_source_reads(self):
        access = self.grant()
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(f"/api/v1/learning/lms/{access.pk}/delivery").status_code, 404)
        with tenant_context(staff=True):
            lms_services.revoke(access)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(f"/api/v1/learning/lms/{access.pk}/delivery").status_code, 403)

    def test_cached_media_still_requires_the_current_learner_right_and_visible_asset(self):
        access = self.grant("recorded")
        cache.clear()
        self.addCleanup(cache.clear)
        media = {
            "url": "https://media.example.test/signed-recording",
            "kind": "video",
            "expires_at": (timezone.now() + timedelta(minutes=5)).isoformat(),
        }
        with (
            patch("apps.learning.lms_delivery.SourceConfig.from_env"),
            patch("apps.learning.lms_delivery.LiveSource") as source,
        ):
            provider = source.return_value.__enter__.return_value
            provider.recording.return_value = media
            with tenant_context(user_id=self.user.pk):
                for _ in range(2):
                    self.assertEqual(
                        lms_delivery.recording_media(
                            user=self.user, access_id=access.pk, occurrence_id="past", artifact_id="a1"
                        ),
                        media,
                    )
            self.assertEqual(provider.recording.call_count, 1)
            with tenant_context(user_id=self.other.pk), self.assertRaises(Http404):
                lms_delivery.recording_media(
                    user=self.other, access_id=access.pk, occurrence_id="past", artifact_id="a1"
                )
            self.payload["occurrences"][0]["recordings"] = []
            with tenant_context(user_id=self.user.pk), self.assertRaises(ServiceError) as removed:
                lms_delivery.recording_media(
                    user=self.user, access_id=access.pk, occurrence_id="past", artifact_id="a1"
                )
            self.assertEqual(removed.exception.status, 404)
            with tenant_context(staff=True):
                lms_services.revoke(access)
            with tenant_context(user_id=self.user.pk), self.assertRaises(ServiceError) as revoked:
                lms_delivery.recording_media(
                    user=self.user, access_id=access.pk, occurrence_id="past", artifact_id="a1"
                )
            self.assertEqual(revoked.exception.status, 403)
            self.assertEqual(provider.recording.call_count, 1)

    def test_admin_date_preview_must_match_the_source_at_apply_time(self):
        import json

        access = self.grant("recorded")
        staff = User.objects.create_user("date-preview-admin@example.test", "x", is_staff=True)
        path = f"/api/v1/console/lms-sources/{self.course.pk}/grants/{access.pk}"
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(path + "/delivery-preview").status_code, 403)
        self.client.force_login(staff)
        preview = self.client.get(path + "/delivery-preview")
        self.assertEqual(preview.status_code, 200)
        self.payload["module"]["end_date"] = "2027-12-31"
        data = {
            "reason": "Apply the reviewed source schedule dates.",
            "expected_fingerprint": preview.json()["fingerprint"],
        }
        stale = self.client.post(path + "/delivery", json.dumps(data), content_type="application/json")
        self.assertEqual(stale.status_code, 409)
        with tenant_context(staff=True):
            access.refresh_from_db()
        self.assertEqual(access.entitlement_scope["end_date"], "2026-12-31")
        data["expected_fingerprint"] = self.client.get(path + "/delivery-preview").json()["fingerprint"]
        applied = self.client.post(path + "/delivery", json.dumps(data), content_type="application/json")
        self.assertEqual(applied.status_code, 200)
        with tenant_context(staff=True):
            access.refresh_from_db()
        self.assertEqual(access.entitlement_scope["end_date"], "2027-12-31")
        self.assertEqual(access.entitlement_scope["delivery_kind"], "recorded")

    def test_recording_api_rejects_boolean_positions_and_unknown_duration_cannot_complete(self):
        import json

        access = self.grant("recorded")
        self.client.force_login(self.user)
        url = f"/api/v1/learning/lms/{access.pk}/delivery/past/recordings/a1/progress"
        response = self.client.post(
            url,
            data=json.dumps({"position_sec": True, "duration_seconds": 300}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 422)
        self.payload["occurrences"][0]["recordings"][0]["duration_seconds"] = None
        with tenant_context(user_id=self.user.pk):
            LmsProgress.objects.create(
                access=access,
                revision=access.revision,
                user=self.user,
                component_id=lms_delivery.progress_key("past", "a1"),
                position_sec=285,
                duration_seconds=300,
                watched_intervals=[[0, 285]],
                last_heartbeat_at=self.now - timedelta(seconds=15),
            )
            result = lms_delivery.save_watch(
                user=self.user,
                access_id=access.pk,
                occurrence_id="past",
                artifact_id="a1",
                position_sec=300,
                duration_seconds=300,
            )
            self.assertFalse(result["completed"])

    def test_seek_replay_and_a_false_short_duration_cannot_complete_a_recording(self):
        access = self.grant("recorded")
        with tenant_context(user_id=self.user.pk):

            def save(position, seconds):
                with patch(
                    "apps.learning.lms_delivery.timezone.now",
                    return_value=self.now + timedelta(seconds=seconds),
                ):
                    return lms_delivery.save_watch(
                        user=self.user,
                        access_id=access.pk,
                        occurrence_id="past",
                        artifact_id="a1",
                        position_sec=position,
                        duration_seconds=300,
                    )

            save(0, 0)
            save(200, 15)
            save(215, 30)
            save(200, 45)
            save(215, 60)
            p = LmsProgress.objects.get()
            self.assertEqual(sum(end - start for start, end in p.watched_intervals), 15)
            self.assertIsNone(p.completed_at)
            with self.assertRaises(ServiceError):
                lms_delivery.save_watch(
                    user=self.user,
                    access_id=access.pk,
                    occurrence_id="past",
                    artifact_id="a1",
                    position_sec=1,
                    duration_seconds=1,
                )

    def test_recorded_completion_updates_existing_notes_but_live_replay_does_not_mark_attendance(self):
        access = self.grant("recorded")
        with tenant_context(user_id=self.user.pk):
            LmsProgress.objects.create(
                access=access,
                revision=access.revision,
                user=self.user,
                component_id="c1",
                response="Saved learner notes",
            )
            LmsProgress.objects.create(
                access=access,
                revision=access.revision,
                user=self.user,
                component_id=lms_delivery.progress_key("past", "a1"),
                position_sec=285,
                duration_seconds=300,
                watched_intervals=[[0, 285]],
                last_heartbeat_at=self.now - timedelta(seconds=15),
            )
            with patch(
                "apps.learning.lms_services.component_for", return_value={"id": "c1", "type": "live_session"}
            ):
                value = lms_delivery.save_watch(
                    user=self.user,
                    access_id=access.pk,
                    occurrence_id="past",
                    artifact_id="a1",
                    position_sec=300,
                    duration_seconds=300,
                )
            self.assertTrue(value["completed"])
            self.assertIsNotNone(LmsProgress.objects.get(component_id="c1").completed_at)
        second = self.grant("live", user=self.other)
        with tenant_context(user_id=self.other.pk):
            LmsProgress.objects.create(
                access=second,
                revision=second.revision,
                user=self.other,
                component_id=lms_delivery.progress_key("past", "a1"),
                position_sec=285,
                duration_seconds=300,
                watched_intervals=[[0, 285]],
                last_heartbeat_at=self.now - timedelta(seconds=15),
            )
            lms_delivery.save_watch(
                user=self.other,
                access_id=second.pk,
                occurrence_id="past",
                artifact_id="a1",
                position_sec=300,
                duration_seconds=300,
            )
            self.assertFalse(LmsProgress.objects.filter(component_id="c1").exists())
        self.assertFalse(LmsAccess.objects.exclude(revision__payload__storage=LIVE_MARKER).exists())
