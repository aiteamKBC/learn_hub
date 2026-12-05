"""C1 coach add-on: buying with the course, on its own and for company seats; the admin
assigning a coach; booking within the session quota; messages; and coaching ending when
access ends. Stripe is replaced at the gateway boundary; everything else is real."""

from datetime import timedelta
from unittest import mock

from django.utils import timezone

from apps.commerce import services
from apps.commerce.models import CartItem, Order
from apps.commerce.tests.test_commerce import CommerceBase, fake_session
from apps.identity.models import InstructorProfile, User
from apps.learning import coaching
from apps.learning import coaching_selectors as sel
from apps.learning.coaching_models import CoachBooking, CoachingOrder, CoachingPlan
from apps.learning.models import Enrollment
from core.errors import ServiceError
from core.tenancy import tenant_context


@mock.patch("apps.commerce.gateway.create_checkout_session", side_effect=fake_session)
class CoachingTest(CommerceBase):
    def setUp(self):
        super().setUp()
        self.coach = User.objects.create_user("coach@learnhub-demo.com", "x", full_name="Cara Coach")
        self.coach2 = User.objects.create_user("coach2@learnhub-demo.com", "x", full_name="Ben Coach")
        with tenant_context(**self.STAFF):
            for u in (self.coach, self.coach2):
                InstructorProfile.objects.create(user=u, status="approved", instructor_type="in_house")
            coaching.set_offer(
                course_id=self.python.id, price_minor=5000, sessions_included=2, is_active=True, by=self.staff
            )

    # ------------------------------------------------------------ helpers
    def buy_with_coach(self):
        with tenant_context(user_id=self.sara.id):
            services.add_to_cart(user=self.sara, course_id=self.python.id)
            services.set_cart_coaching(user=self.sara, course_id=self.python.id, on=True)
            order = services.create_order(user=self.sara, course_ids=[self.python.id], currency="GBP")[
                "order"
            ]
        self.deliver(self.paid_event(order))
        with tenant_context(**self.STAFF):
            plan = CoachingPlan.objects.get(user=self.sara, course=self.python)
        return order, plan

    def slot(self, coach=None, hours=48):
        start = timezone.now() + timedelta(hours=hours)
        with tenant_context(**self.STAFF):
            return coaching.create_slot(
                coach_id=(coach or self.coach).id, starts_at=start, ends_at=start + timedelta(hours=1),
                join_url="https://meet.test/x", by=self.staff,
            )  # fmt: skip

    def assign(self, plan, coach=None):
        with tenant_context(**self.STAFF):
            coaching.assign_coach(plan_id=plan.id, coach_id=(coach or self.coach).id, by=self.staff)

    def test_console_queue_filters_by_course(self, session):
        _, plan = self.buy_with_coach()
        self.client.force_login(self.staff)
        url = "/api/v1/console/coaching/plans?status=all&course_id="
        ids = [r["id"] for r in self.client.get(url + str(self.python.id)).json()["items"]]
        self.assertEqual(ids, [str(plan.id)])
        other = "00000000-0000-0000-0000-000000000001"
        self.assertEqual(self.client.get(url + other).json()["items"], [])

    # ------------------------------------------------------------ buying (B2C)
    def test_cart_charges_the_coach_on_top_and_creates_the_plan(self, session):
        with tenant_context(user_id=self.sara.id):
            services.add_to_cart(user=self.sara, course_id=self.python.id)
            before = services.price_cart(user=self.sara, course_ids=[self.python.id], currency="GBP")
            services.set_cart_coaching(user=self.sara, course_id=self.python.id, on=True)
            after = services.price_cart(user=self.sara, course_ids=[self.python.id], currency="GBP")
        self.assertEqual(after["total"] - before["total"], 5000)
        self.assertEqual(after["coaching"][self.python.id], (5000, 2))
        order, plan = self.buy_with_coach_after_toggle()
        names = [li["price_data"]["product_data"]["name"] for li in session.call_args.kwargs["line_items"]]
        self.assertIn(f"Coaching: {self.python.title}", names)
        self.assertEqual(plan.status, "awaiting_coach")
        self.assertEqual(plan.sessions_total, 2)
        self.assertEqual(order.total_minor, 3499 + 5000)

    def buy_with_coach_after_toggle(self):
        with tenant_context(user_id=self.sara.id):
            order = services.create_order(user=self.sara, course_ids=[self.python.id], currency="GBP")[
                "order"
            ]
        self.deliver(self.paid_event(order))
        with tenant_context(**self.STAFF):
            return order, CoachingPlan.objects.get(user=self.sara, course=self.python)

    def test_coach_option_needs_an_active_offer(self, _session):
        with tenant_context(user_id=self.sara.id):
            services.add_to_cart(user=self.sara, course_id=self.sql.id)
            with self.assertRaises(ServiceError):
                services.set_cart_coaching(user=self.sara, course_id=self.sql.id, on=True)
            self.assertFalse(CartItem.objects.get(user=self.sara, course=self.sql).with_coaching)

    def test_refund_returns_the_coach_money_and_ends_coaching(self, _session):
        order, plan = self.buy_with_coach()
        self.assign(plan)
        s = self.slot()
        with tenant_context(user_id=self.sara.id):
            coaching.book(user=self.sara, plan_id=plan.id, slot_id=s.id)
        with (
            tenant_context(user_id=self.sara.id),
            mock.patch("apps.commerce.gateway.refund", return_value="re_1") as refund,
        ):
            services.request_refund(item=order.items.get(), by=self.sara)
        self.assertEqual(refund.call_args.kwargs["amount"], 3499 + 5000)
        with tenant_context(**self.STAFF):
            plan.refresh_from_db()
            self.assertEqual(plan.status, "ended")
            self.assertEqual(CoachBooking.objects.get(plan=plan).status, "cancelled")

    # ------------------------------------------------------------ assigning and booking
    def test_admin_assigns_then_learner_books_within_the_quota(self, _session):
        _, plan = self.buy_with_coach()
        s1, s2, s3 = self.slot(hours=30), self.slot(hours=60), self.slot(hours=90)
        with tenant_context(user_id=self.sara.id), self.assertRaises(ServiceError):
            coaching.book(user=self.sara, plan_id=plan.id, slot_id=s1.id)  # no coach yet
        self.assign(plan)
        with tenant_context(user_id=self.sara.id):
            detail = sel.plan_detail(coaching.learner_plan(user=self.sara, plan_id=plan.id))
            self.assertEqual(len(detail["open_slots"]), 3)
            coaching.book(user=self.sara, plan_id=plan.id, slot_id=s1.id)
            coaching.book(user=self.sara, plan_id=plan.id, slot_id=s2.id)
            with self.assertRaises(ServiceError) as err:
                coaching.book(user=self.sara, plan_id=plan.id, slot_id=s3.id)
            self.assertEqual(err.exception.code, "no_sessions_left")
            # cancelling more than 24h ahead gives the session back
            b1 = CoachBooking.objects.get(slot=s1)
            coaching.cancel_booking(user=self.sara, booking_id=b1.id)
            coaching.book(user=self.sara, plan_id=plan.id, slot_id=s3.id)

    def test_late_cancel_uses_the_session(self, _session):
        _, plan = self.buy_with_coach()
        self.assign(plan)
        soon = self.slot(hours=5)
        with tenant_context(user_id=self.sara.id):
            b = coaching.book(user=self.sara, plan_id=plan.id, slot_id=soon.id)
            coaching.cancel_booking(user=self.sara, booking_id=b.id)
            self.assertEqual(coaching.remaining(CoachingPlan.objects.get(pk=plan.pk)), 1)

    def test_a_slot_cannot_be_booked_twice(self, _session):
        _, plan = self.buy_with_coach()
        self.assign(plan)
        s = self.slot()
        with tenant_context(**self.STAFF):
            other = CoachingPlan.objects.create(
                user=self.omar, course=self.python, sessions_total=2, source="order_item",
                coach=self.coach, status="active",
            )  # fmt: skip
            Enrollment.objects.create(
                user=self.omar, course=self.python, source="purchase", enrolled_at=timezone.now()
            )
        with tenant_context(user_id=self.sara.id):
            coaching.book(user=self.sara, plan_id=plan.id, slot_id=s.id)
        with tenant_context(user_id=self.omar.id), self.assertRaises(ServiceError):
            coaching.book(user=self.omar, plan_id=other.id, slot_id=s.id)

    def test_reassigning_cancels_future_sessions_with_the_old_coach(self, _session):
        _, plan = self.buy_with_coach()
        self.assign(plan)
        s = self.slot()
        with tenant_context(user_id=self.sara.id):
            coaching.book(user=self.sara, plan_id=plan.id, slot_id=s.id)
        self.assign(plan, self.coach2)
        with tenant_context(**self.STAFF):
            b = CoachBooking.objects.get(slot=s)
            self.assertEqual((b.status, b.counts), ("cancelled", False))
            self.assertEqual(CoachingPlan.objects.get(pk=plan.pk).coach_id, self.coach2.id)

    def test_only_approved_coaches_can_be_assigned(self, _session):
        _, plan = self.buy_with_coach()
        with tenant_context(**self.STAFF), self.assertRaises(ServiceError):
            coaching.assign_coach(plan_id=plan.id, coach_id=self.omar.id, by=self.staff)

    # ------------------------------------------------------------ coach side and messages
    def test_coach_sees_only_their_learners_and_can_message(self, _session):
        _, plan = self.buy_with_coach()
        self.assign(plan)
        with tenant_context(**self.STAFF):
            User.objects.filter(pk=plan.user_id).update(linkedin_url="https://www.linkedin.com/in/learner")
        with tenant_context(user_id=self.coach.id):
            rows = sel.coach_learners(self.coach)
            self.assertTrue(rows["is_coach"])
            self.assertEqual([r["plan_id"] for r in rows["items"]], [plan.id])
            self.assertEqual(rows["items"][0]["learner_linkedin_url"], "https://www.linkedin.com/in/learner")
            p = coaching.coach_plan(coach=self.coach, plan_id=plan.id)
            coaching.send_message(plan=p, user=self.coach, body="<b>Hi</b> Sara")
        with tenant_context(user_id=self.coach2.id):
            self.assertEqual(sel.coach_learners(self.coach2)["items"], [])
            with self.assertRaises(ServiceError):
                coaching.coach_plan(coach=self.coach2, plan_id=plan.id)
        with tenant_context(user_id=self.sara.id):
            p = coaching.learner_plan(user=self.sara, plan_id=plan.id)
            msgs = sel.thread(p, self.sara)
            self.assertEqual(msgs[0]["body"], "Hi Sara")  # plain text only
            self.assertFalse(msgs[0]["mine"])
        with tenant_context(user_id=self.omar.id), self.assertRaises(ServiceError):
            coaching.learner_plan(user=self.omar, plan_id=plan.id)

    def test_lost_access_ends_coaching_on_next_use(self, _session):
        _, plan = self.buy_with_coach()
        self.assign(plan)
        s = self.slot()
        with tenant_context(**self.STAFF):
            Enrollment.objects.filter(user=self.sara, course=self.python).update(status="revoked")
        with tenant_context(user_id=self.sara.id), self.assertRaises(ServiceError) as err:
            coaching.book(user=self.sara, plan_id=plan.id, slot_id=s.id)
        self.assertEqual(err.exception.code, "coaching_ended")
        # the seat-release style hook ends it for good
        with tenant_context(**self.STAFF):
            self.assertEqual(coaching.end_without_access(user_id=self.sara.id, org_id=None, reason="x"), 1)
            self.assertEqual(CoachingPlan.objects.get(pk=plan.pk).status, "ended")

    # ------------------------------------------------------------ bought on its own
    def test_buy_coaching_after_the_course_started(self, session):
        with tenant_context(user_id=self.sara.id):
            with self.assertRaises(ServiceError):  # needs the course first
                coaching.start_coaching_order(user=self.sara, course_id=self.python.id)
            order = services.create_order(user=self.sara, course_ids=[self.python.id], currency="GBP")[
                "order"
            ]
        self.deliver(self.paid_event(order))
        with tenant_context(user_id=self.sara.id):
            self.assertTrue(sel.offer_for_course(self.sara, self.python.id)["can_buy"])
            co = coaching.start_coaching_order(user=self.sara, course_id=self.python.id)["order"]
        self.assertEqual(session.call_args.kwargs["metadata"], {"kind": "coaching_addon", "id": str(co.id)})
        event = {
            "id": "evt_c1",
            "type": "checkout.session.completed",
            "data": {"object": {"id": "cs_x", "payment_status": "paid", "payment_intent": "pi_c",
                                "amount_total": 5000, "currency": "gbp",
                                "metadata": {"kind": "coaching_addon", "id": str(co.id)}}},
        }  # fmt: skip
        self.deliver(event)
        self.deliver({**event, "id": "evt_c2"})  # a repeat does nothing
        with tenant_context(**self.STAFF):
            self.assertEqual(CoachingOrder.objects.get(pk=co.pk).status, "paid")
            self.assertEqual(CoachingPlan.objects.filter(user=self.sara, course=self.python).count(), 1)

    def test_wrong_amount_is_refused(self, _session):
        with tenant_context(**self.STAFF):
            Enrollment.objects.create(
                user=self.sara, course=self.python, source="purchase", enrolled_at=timezone.now()
            )
        with tenant_context(user_id=self.sara.id):
            co = coaching.start_coaching_order(user=self.sara, course_id=self.python.id)["order"]
        with tenant_context(**self.STAFF), self.assertRaises(ServiceError):
            coaching.fulfil_coaching_order(order_id=co.id, amount_minor=1, currency="gbp")

    def test_admin_offer_validation(self, _session):
        with tenant_context(**self.STAFF):
            with self.assertRaises(ServiceError):
                coaching.set_offer(
                    course_id=self.sql.id, price_minor=0, sessions_included=2, is_active=True, by=self.staff
                )
            with self.assertRaises(ServiceError):
                coaching.set_offer(
                    course_id=self.sql.id, price_minor=100, sessions_included=0, is_active=True, by=self.staff
                )

    def test_order_total_matches_stripe_lines(self, session):
        order, _ = self.buy_with_coach()
        lines = session.call_args.kwargs["line_items"]
        self.assertEqual(
            sum(li["price_data"]["unit_amount"] * li["quantity"] for li in lines), order.total_minor
        )
        with tenant_context(**self.STAFF):
            self.assertEqual(Order.objects.get(pk=order.pk).status, "paid")
