"""Live certificates: one per paid period (part) attended enough, then a final one.
An unpaid part waits; earned parts stay; the employer gets one summary."""

from datetime import timedelta

from django.test import override_settings

from apps.corporate.live_certificates import issue_for_cohort, parts
from apps.corporate.live_renewals import _months, _start, instalment_paid
from apps.corporate.models import (
    LiveAttendee,
    LiveCertificate,
    LiveCourseTerms,
    SeatInstalment,
    Session,
    SessionAttendance,
)
from apps.corporate.tests import test_live_renewals as renewals
from apps.engagement.models import Notification
from core.tenancy import tenant_context


@override_settings(
    CELERY_TASK_ALWAYS_EAGER=True, EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"
)
class LiveCertificateTest(renewals.LiveRenewalTest):
    def test_schedule_reminder_payment_and_lock(self):  # covered by the renewals tests
        pass

    def test_company_sees_what_is_due_and_pays(self):  # covered there too
        pass

    def _session(self, n, at):
        return Session.objects.create(cohort=self.cohort, sequence=n, scheduled_at=at, duration_min=60,
                                      delivery_mode="online")  # fmt: skip

    def _came(self, session, attendee):
        SessionAttendance.objects.create(session=session, user_id=attendee.user_id, org_id=attendee.org_id,
                                         source="manual_admin", match_status="verified",
                                         join_at=session.scheduled_at)  # fmt: skip

    def test_parts_then_final_and_unpaid_part_waits(self):
        self.assertEqual(parts({"deposit_months": 2, "instalments": [{"months": 2}, {"months": 2}]}),
                         [(1, 0, 2), (2, 2, 4), (3, 4, 6)])  # fmt: skip
        b = self._placed()
        with tenant_context(staff=True):
            LiveCourseTerms.objects.filter(course=self.course).update(certificate_attendance_pct=50)
            start = _start(self.cohort)
            me = LiveAttendee.objects.get(cohort=self.cohort, user=self.emp)
            day = timedelta(days=1)
            p1 = [self._session(1, start + day), self._session(2, start + 5 * day)]
            p2 = self._session(3, _months(start, 2) + day)
            p3 = [self._session(4, _months(start, 4) + day), self._session(5, _months(start, 4) + 3 * day)]
            self._came(p1[0], me)  # 1 of 2 = 50%: enough
            self._came(p2, me)
            # part 3: came to none of 2 at first
            after = _months(start, 6) + day
            got = issue_for_cohort(self.cohort, now=after)
            # only part 1: parts 2 and 3 are not paid yet
            self.assertEqual(got, {"parts": 1, "finals": 0})
            self.assertTrue(
                Notification.objects.filter(user=self.emp, kind="corporate_live_certificate").exists()
            )
            for i in SeatInstalment.objects.filter(seat_purchase_id=b.deposit_purchase_id):
                instalment_paid({}, {"id": str(i.id)})
            self.assertEqual(issue_for_cohort(self.cohort, now=after), {"parts": 1, "finals": 0})  # part 2
            self._came(p3[1], me)
            self.assertEqual(issue_for_cohort(self.cohort, now=after), {"parts": 1, "finals": 1})
            self.assertEqual(issue_for_cohort(self.cohort, now=after), {"parts": 0, "finals": 0})  # once
            kinds = list(
                LiveCertificate.objects.filter(attendee=me)
                .order_by("-kind", "part_no")
                .values_list("kind", "part_no")
            )
            self.assertEqual(kinds, [("part", 1), ("part", 2), ("part", 3), ("final", 0)])
            self.assertTrue(
                Notification.objects.filter(
                    user=self.admin, kind="corporate_live_certificates_summary"
                ).exists()
            )
            code = LiveCertificate.objects.get(attendee=me, kind="final").verification_code
        # the employee and the company see them; anyone can verify the code
        self.client.force_login(self.emp)
        mine = self.client.get("/api/v1/corporate/live/my-certificates").json()
        self.assertEqual(len(mine), 4)
        self.assertEqual(len(self._get("/live/certificates").json()), 4)
        self.client.logout()
        ok = self.client.get(f"/api/v1/corporate/live/certificates/verify/{code}")
        self.assertEqual((ok.status_code, ok.json()["kind"]), (200, "final"))
        self.assertEqual(
            self.client.get("/api/v1/corporate/live/certificates/verify/LV-NOPE").status_code, 404
        )

    def test_part_not_over_yet_waits(self):
        self._placed()
        with tenant_context(staff=True):
            start = _start(self.cohort)
            me = LiveAttendee.objects.get(cohort=self.cohort, user=self.emp)
            s1 = self._session(1, start + timedelta(days=1))
            self._session(2, start + timedelta(days=20))
            self._came(s1, me)
            self.assertEqual(
                issue_for_cohort(self.cohort, now=start + timedelta(days=2)), {"parts": 0, "finals": 0}
            )
