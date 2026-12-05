"""B2C live places: an individual picks an intake on the course page, pays the deposit
(plus instalments already due when joining late), sees sessions and catches up."""

import uuid
from datetime import timedelta
from unittest.mock import patch

from django.test import override_settings
from django.utils import timezone

from apps.catalog.models import Lecture, Section
from apps.commerce.webhooks import dispatch
from apps.corporate.models import LiveCohort, PersonalLiveInstalment, PersonalLiveSeat, Session, SessionLesson
from apps.corporate.tests import test_live_renewals as renewals
from apps.identity.models import User
from apps.learning.models import Enrollment
from core.tenancy import tenant_context

STRIPE = "apps.corporate.personal_live.gateway.create_checkout_session"


def _event(kind, meta, typ="checkout.session.completed"):
    return {
        "type": typ,
        "data": {
            "object": {"payment_status": "paid", "payment_intent": "pi", "metadata": {"kind": kind, **meta}}
        },
    }


@override_settings(
    CELERY_TASK_ALWAYS_EAGER=True, EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"
)
class PersonalLiveTest(renewals.LiveRenewalTest):
    def test_schedule_reminder_payment_and_lock(self):  # covered by the renewals tests
        pass

    def test_company_sees_what_is_due_and_pays(self):
        pass

    def setUp(self):
        super().setUp()
        now = timezone.now()
        with tenant_context(staff=True):
            self.me = User.objects.create_user(f"solo-{uuid.uuid4().hex[:6]}@example.com", "x")
            # running for 70 days: the deposit covers 2 months, so instalment 1 is already due
            LiveCohort.objects.filter(pk=self.cohort.pk).update(
                scheduled_start=timezone.localdate() - timedelta(days=70)
            )
            self.cohort.refresh_from_db()
            self.held = Session.objects.create(cohort=self.cohort, sequence=1, scheduled_at=now - timedelta(days=60),
                                               duration_min=60, delivery_mode="online")  # fmt: skip
            Session.objects.create(cohort=self.cohort, sequence=2, scheduled_at=now + timedelta(days=3),
                                   duration_min=60, delivery_mode="online")  # fmt: skip
            v = self.course.live_version
            sec = Section.objects.create(version=v, title="Week 1", position=0)
            self.l1 = Lecture.objects.create(version=v, section=sec, lecture_key=uuid.uuid4(), kind="article",
                                             title="Session 1 recording", position=0, body="<p>x</p>")  # fmt: skip
            self.l2 = Lecture.objects.create(version=v, section=sec, lecture_key=uuid.uuid4(), kind="article",
                                             title="Other lesson", position=1, body="<p>y</p>")  # fmt: skip
            SessionLesson.objects.create(session=self.held, lecture_key=self.l1.lecture_key)

    @patch(STRIPE)
    def test_book_late_pay_due_and_catch_up(self, stripe):
        stripe.return_value = {"id": "cs_1", "url": "https://stripe.example/c"}
        offer = self.client.get(f"/api/v1/corporate/live/courses/{self.course.slug}/intakes").json()
        self.assertTrue(offer["available"])
        intake = offer["intakes"][0]
        self.assertEqual(
            (intake["id"], intake["running"], intake["sessions_held"]), (str(self.cohort.id), True, 1)
        )
        self.assertEqual(intake["pay_now_minor"], 20000 + 20000)  # deposit + instalment 1 already due

        self.client.force_login(self.me)
        r = self.client.post(f"/api/v1/corporate/live/intakes/{self.cohort.id}/book")
        self.assertEqual(r.json().get("checkout_url"), "https://stripe.example/c", r.content)
        self.assertEqual(len(stripe.call_args.kwargs["line_items"]), 2)
        with tenant_context(staff=True):
            seat = PersonalLiveSeat.objects.get(user=self.me)
        dispatch(_event("personal_live_deposit", {"id": str(seat.id)}))
        dispatch(_event("personal_live_deposit", {"id": str(seat.id)}))  # a replay changes nothing
        from apps.engagement.models import Notification

        with tenant_context(staff=True):  # booked without a coach: still confirmed
            self.assertTrue(Notification.objects.filter(user=self.me, kind="personal_live_booked").exists())
        with tenant_context(staff=True):
            seat.refresh_from_db()
            self.assertEqual(seat.status, "active")
            self.assertEqual(
                list(
                    PersonalLiveInstalment.objects.filter(seat=seat)
                    .order_by("sequence")
                    .values_list("status", flat=True)
                ),
                ["paid", "pending"],
            )
            e = Enrollment.objects.get(user=self.me, course=self.course, org__isnull=True)
            self.assertEqual(e.source_ref, seat.id)

        mine = self.client.get("/api/v1/corporate/my/personal-live").json()
        self.assertEqual(len(mine), 1)
        self.assertEqual([c["sequence"] for c in mine[0]["catch_up"]], [1])
        self.assertEqual(mine[0]["catch_up"][0]["lessons"][0]["title"], "Session 1 recording")
        # only the linked lesson opens in the player
        base = f"/api/v1/learning/enrollments/{e.id}/lectures"
        ok = self.client.get(f"{base}/{self.l1.lecture_key}")
        self.assertEqual(ok.status_code, 200, ok.content)
        self.assertEqual(self.client.get(f"{base}/{self.l2.lecture_key}").status_code, 403)
        # booking the same intake again is refused
        self.assertEqual(
            self.client.post(f"/api/v1/corporate/live/intakes/{self.cohort.id}/book").status_code, 409
        )
        self.assertEqual(
            self.client.get(f"/api/v1/corporate/live/courses/{self.course.slug}/intakes").json()[
                "my_seat_cohort_id"
            ],
            str(self.cohort.id),
        )

        # the next instalment: pay it through Stripe
        nxt = [i for i in mine[0]["instalments"] if i["status"] == "pending"][0]
        stripe.return_value = {"id": "cs_2", "url": "https://stripe.example/i"}
        pay = self.client.post(f"/api/v1/corporate/my/personal-live/instalments/{nxt['id']}/pay")
        self.assertEqual(pay.json()["checkout_url"], "https://stripe.example/i")
        dispatch(_event("personal_live_instalment", {"id": nxt["id"]}))
        mine = self.client.get("/api/v1/corporate/my/personal-live").json()
        self.assertIsNone(mine[0]["paid_until"])  # everything paid

        # someone else cannot pay or see it
        with tenant_context(staff=True):
            other = User.objects.create_user(f"other-{uuid.uuid4().hex[:6]}@example.com", "x")
        self.client.force_login(other)
        self.assertEqual(self.client.get("/api/v1/corporate/my/personal-live").json(), [])
        self.assertEqual(
            self.client.post(f"/api/v1/corporate/my/personal-live/instalments/{nxt['id']}/pay").status_code,
            404,
        )

    @patch(STRIPE)
    def test_closed_past_half_and_expired_checkout(self, stripe):
        stripe.return_value = {"id": "cs_1", "url": "u"}
        self.client.force_login(self.me)
        r = self.client.post(f"/api/v1/corporate/live/intakes/{self.cohort.id}/book")
        with tenant_context(staff=True):
            seat = PersonalLiveSeat.objects.get(user=self.me)
        dispatch(_event("personal_live_deposit", {"id": str(seat.id)}, typ="checkout.session.expired"))
        with tenant_context(staff=True):
            seat.refresh_from_db()
        self.assertEqual((r.status_code, seat.status), (200, "cancelled"))
        with tenant_context(staff=True):
            LiveCohort.objects.filter(pk=self.cohort.pk).update(
                scheduled_start=timezone.localdate() - timedelta(days=120)
            )
        r = self.client.post(f"/api/v1/corporate/live/intakes/{self.cohort.id}/book")
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (400, "closed"))
        self.assertEqual(
            self.client.get(f"/api/v1/corporate/live/courses/{self.course.slug}/intakes").json()["intakes"],
            [],
        )

    @patch(STRIPE)
    def test_book_with_coach_queues_plan_for_admin(self, stripe):
        """C1: a personal coach in the live checkout; once paid the plan waits for the
        admin to assign a coach. Without coaching on the course the option is refused."""
        from apps.learning.coaching_models import CoachingOffer, CoachingOrder, CoachingPlan

        stripe.return_value = {"id": "cs_c", "url": "https://stripe.example/c"}
        self.client.force_login(self.me)
        url = f"/api/v1/corporate/live/intakes/{self.cohort.id}/book"
        r = self.client.post(f"{url}?with_coaching=true")
        self.assertEqual(r.status_code, 400, r.content)  # no coaching offer on this course yet
        with tenant_context(staff=True):
            self.assertFalse(PersonalLiveSeat.objects.filter(user=self.me).exists())
            CoachingOffer.objects.create(
                course=self.course, price_minor=15000, sessions_included=4, is_active=True
            )

        r = self.client.post(f"{url}?with_coaching=true")
        self.assertEqual(r.status_code, 200, r.content)
        lines = stripe.call_args.kwargs["line_items"]
        self.assertEqual(lines[-1]["price_data"]["unit_amount"], 15000)
        meta = stripe.call_args.kwargs["metadata"]
        self.assertIn("coaching_order_id", meta)
        dispatch(_event("personal_live_deposit", {k: v for k, v in meta.items() if k != "kind"}))
        dispatch(_event("personal_live_deposit", {k: v for k, v in meta.items() if k != "kind"}))
        with tenant_context(staff=True):
            self.assertEqual(CoachingOrder.objects.get(pk=meta["coaching_order_id"]).status, "paid")
            plans = list(CoachingPlan.objects.filter(user=self.me, course=self.course))
        self.assertEqual(len(plans), 1)
        self.assertEqual((plans[0].status, plans[0].sessions_total), ("awaiting_coach", 4))

    @patch(STRIPE)
    def test_profile_shows_live_place_paid_by_card(self, stripe):
        stripe.return_value = {"id": "cs_p", "url": "https://stripe.example/c"}
        self.client.force_login(self.me)
        self.client.post(f"/api/v1/corporate/live/intakes/{self.cohort.id}/book")
        with tenant_context(staff=True):
            seat = PersonalLiveSeat.objects.get(user=self.me)
        dispatch(_event("personal_live_deposit", {"id": str(seat.id)}))
        r = self.client.get("/api/v1/learning/my/profile")
        self.assertEqual(r.status_code, 200, r.content)
        body = r.json()
        row = next(c for c in body["courses"] if c["course_id"] == str(self.course.id))
        self.assertEqual((row["delivery"], row["paid_with"]), ("live", "money"))
        self.assertEqual((body["stats"]["live"], body["stats"]["paid_money"]), (1, 1))

    @patch(STRIPE)
    def test_console_filters_students_by_live_intake_dates(self, stripe):
        from datetime import date

        stripe.return_value = {"id": "cs_d", "url": "https://stripe.example/c"}
        self.client.force_login(self.me)
        self.client.post(f"/api/v1/corporate/live/intakes/{self.cohort.id}/book")
        with tenant_context(staff=True):
            seat = PersonalLiveSeat.objects.get(user=self.me)
        dispatch(_event("personal_live_deposit", {"id": str(seat.id)}))
        with tenant_context(staff=True):
            LiveCohort.objects.filter(pk=self.cohort.pk).update(
                scheduled_start=date(2026, 1, 10), scheduled_end=date(2026, 7, 10)
            )
        self.client.force_login(self.staff)

        def ids(query):
            r = self.client.get(f"/api/v1/console/people/students?{query}")
            self.assertEqual(r.status_code, 200, r.content)
            return [row["id"] for row in r.json()["items"]]

        me = str(self.me.id)
        self.assertIn(me, ids("live_from=2026-03-01&live_to=2026-04-01"))  # inside the intake
        self.assertIn(me, ids("live_from=2025-12-01&live_to=2026-01-10"))  # touches the first day
        self.assertIn(me, ids("live_from=2026-07-01"))  # open end
        self.assertNotIn(me, ids("live_from=2026-08-01&live_to=2026-09-01"))  # after it ended
        self.assertNotIn(me, ids("live_to=2025-12-31"))  # before it began
        r = self.client.get("/api/v1/console/people/students?live_from=2026-05-01&live_to=2026-04-01")
        self.assertEqual(r.status_code, 422)
