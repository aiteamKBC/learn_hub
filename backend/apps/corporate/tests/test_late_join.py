"""Joining a live intake late: open until half the course has gone, the recorded lessons
linked to missed sessions open (only those), and finishing them counts as attending."""

import uuid
from datetime import timedelta

from django.test import override_settings
from django.utils import timezone

from apps.catalog.models import Lecture, Section
from apps.corporate.late_join import is_joinable, next_joinable, watched_sessions
from apps.corporate.models import CohortCompany, LiveAttendee, LiveCohort, Session
from apps.corporate.tests import test_live_renewals as renewals
from apps.learning.models import Enrollment
from core.tenancy import tenant_context


@override_settings(
    CELERY_TASK_ALWAYS_EAGER=True, EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"
)
class LateJoinTest(renewals.LiveRenewalTest):
    def test_schedule_reminder_payment_and_lock(self):  # covered by the renewals tests
        pass

    def test_company_sees_what_is_due_and_pays(self):
        pass

    def setUp(self):
        super().setUp()
        today = timezone.localdate()
        now = timezone.now()
        with tenant_context(staff=True):
            # the intake started 20 days ago (6 months long: joining is open for ~3 months)
            LiveCohort.objects.filter(pk=self.cohort.pk).update(scheduled_start=today - timedelta(days=20))
            self.cohort.refresh_from_db()
            self.held = Session.objects.create(cohort=self.cohort, sequence=1, scheduled_at=now - timedelta(days=10),
                                               duration_min=60, delivery_mode="online")  # fmt: skip
            self.later = Session.objects.create(cohort=self.cohort, sequence=2, scheduled_at=now + timedelta(days=5),
                                                duration_min=60, delivery_mode="online")  # fmt: skip
            v = self.course.live_version
            sec = Section.objects.create(version=v, title="Week 1", position=0)
            self.l1 = Lecture.objects.create(version=v, section=sec, lecture_key=uuid.uuid4(), kind="article",
                                             title="Recap of session 1", position=0, body="<p>x</p>")  # fmt: skip
            self.l2 = Lecture.objects.create(version=v, section=sec, lecture_key=uuid.uuid4(), kind="article",
                                             title="Not linked", position=1, body="<p>y</p>")  # fmt: skip

    def test_late_joiner_catches_up_on_linked_lessons(self):
        self.assertTrue(is_joinable(self.cohort))
        # the platform admin links session 1 to its recorded lesson
        self.client.force_login(self.staff)
        lessons = self.client.get(f"/api/v1/console/corporate/cohorts/{self.cohort.id}/lessons").json()
        self.assertEqual([x["title"] for x in lessons], ["Recap of session 1", "Not linked"])
        url = f"/api/v1/console/corporate/sessions/{self.held.id}/lessons"
        r = self.client.put(
            url, {"lecture_keys": [str(self.l1.lecture_key)]}, content_type="application/json"
        )
        self.assertEqual(r.json()["lesson_keys"], [str(self.l1.lecture_key)])
        bad = self.client.put(url, {"lecture_keys": [str(uuid.uuid4())]}, content_type="application/json")
        self.assertEqual(bad.status_code, 400)
        listed = self.client.get(f"/api/v1/console/corporate/cohorts/{self.cohort.id}/sessions").json()
        self.assertEqual(listed[0]["lesson_keys"], [str(self.l1.lecture_key)])
        self.client.force_login(self.emp)
        self.assertEqual(
            self.client.put(url, {"lecture_keys": []}, content_type="application/json").status_code, 403
        )

        # the company books now: the seats go into the running intake, not a later one
        b = self._placed()
        self.assertEqual(b.cohort_id, self.cohort.id)
        with tenant_context(staff=True):
            me = LiveAttendee.objects.get(cohort=self.cohort, user=self.emp)
            e = Enrollment.objects.get(user=self.emp, course=self.course, org_id=me.org_id)
            self.assertEqual((e.source, e.source_ref), ("organization", me.id))

        # only the linked, missed lesson opens
        self.client.force_login(self.emp)
        player = self.client.get(f"/api/v1/learning/enrollments/{e.id}").json()
        state = {x["title"]: (x["locked"], x["locked_reason"]) for x in player["sections"][0]["lectures"]}
        self.assertEqual(state, {"Recap of session 1": (False, None), "Not linked": (True, "live")})
        base = f"/api/v1/learning/enrollments/{e.id}/lectures"
        self.assertEqual(self.client.get(f"{base}/{self.l1.lecture_key}").status_code, 200)
        self.assertEqual(self.client.get(f"{base}/{self.l2.lecture_key}").status_code, 403)

        # the employee sees what they missed; finishing it counts as attending
        live = self.client.get("/api/v1/corporate/my/live").json()[0]
        self.assertEqual([(c["sequence"], c["caught_up"]) for c in live["catch_up"]], [(1, False)])
        self.assertEqual(self.client.post(f"{base}/{self.l1.lecture_key}/complete").status_code, 200)
        live = self.client.get("/api/v1/corporate/my/live").json()[0]
        self.assertTrue(live["catch_up"][0]["caught_up"])
        with tenant_context(staff=True):
            got = watched_sessions(self.cohort.id, [self.held.id, self.later.id], [self.emp.id])
        self.assertEqual(got, {(self.held.id, self.emp.id)})

    def test_closed_after_half_of_the_course(self):
        with tenant_context(staff=True):
            LiveCohort.objects.filter(pk=self.cohort.pk).update(
                scheduled_start=timezone.localdate() - timedelta(days=100)
            )
            self.cohort.refresh_from_db()
            self.assertFalse(is_joinable(self.cohort))
            self.assertIsNone(next_joinable(self.course.id))
            # a later intake is offered instead
            nxt = LiveCohort.objects.create(course=self.course, delivery_mode="online", max_learners=30,
                                            scheduled_start=timezone.localdate() + timedelta(days=9))  # fmt: skip
            self.assertEqual(next_joinable(self.course.id), nxt)
            cc = CohortCompany.objects.create(
                org=self.org, cohort=self.cohort, approved_seats=2, status="paid"
            )
        r = self._post(f"/live-bookings/{cc.id}/attendees", {"user_id": str(self.emp.id)})
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (400, "cohort_started"))

    def test_on_time_attendee_gets_no_catch_up(self):
        with tenant_context(staff=True):
            LiveCohort.objects.filter(pk=self.cohort.pk).update(
                scheduled_start=timezone.localdate() + timedelta(days=3)
            )
            Session.objects.filter(pk=self.held.pk).update(scheduled_at=timezone.now() + timedelta(days=4))
        self._placed()
        with tenant_context(staff=True):
            self.assertFalse(Enrollment.objects.filter(user=self.emp, course=self.course).exists())
        self.client.force_login(self.emp)
        self.assertEqual(self.client.get("/api/v1/corporate/my/live").json()[0]["catch_up"], [])

    @renewals.patch(renewals.STRIPE)
    def test_company_picks_the_intake(self, stripe):
        from apps.corporate.live_booking import fulfil_deposit
        from apps.corporate.models import LiveBooking

        stripe.return_value = {"id": "cs", "url": "u"}
        with tenant_context(staff=True):
            later = LiveCohort.objects.create(course=self.course, delivery_mode="online", max_learners=30,
                                              scheduled_start=timezone.localdate() + timedelta(days=40))  # fmt: skip
        offer = self._get(f"/live/offer/{self.course.id}").json()
        self.assertEqual([(i["running"], i["sessions_held"], i["sessions_total"]) for i in offer["intakes"]],
                         [(True, 1, 2), (False, 0, 0)])  # fmt: skip
        body = {"course_id": str(self.course.id), "quantity": 1, "employees": [{"email": self.emp.email}],
                "cohort_id": str(later.id)}  # fmt: skip
        bid = self._post("/live/book", body).json()["purchase_id"]
        with tenant_context(staff=True):
            fulfil_deposit({"payment_status": "paid"}, {"id": bid})
            self.assertEqual(LiveBooking.objects.get(pk=bid).cohort_id, later.id)  # not the running one
        # an intake past its middle cannot be picked
        with tenant_context(staff=True):
            LiveCohort.objects.filter(pk=self.cohort.pk).update(
                scheduled_start=timezone.localdate() - timedelta(days=150)
            )
        body["cohort_id"] = str(self.cohort.id)
        r = self._post("/live/book", body)
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (400, "intake_closed"))
