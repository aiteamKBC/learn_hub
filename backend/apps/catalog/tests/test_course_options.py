"""Real course settings, calendar expiry and optional coaching purchase receipts."""

from copy import deepcopy
from datetime import datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.utils import timezone

from apps.catalog import access_duration, course_coaching, lms_course_setup, lms_review, programmes
from apps.catalog import services as catalogue
from apps.catalog.models import Category, Programme
from apps.commerce import services
from apps.commerce.course_coaching import upgrade
from apps.identity.models import InstructorProfile, User
from apps.learning.lms_models import LmsAccess
from apps.learning.models import Enrollment
from core.errors import ServiceError
from core.tests.base import SchemaTransactionTestCase

from . import test_lms_cash_pricing as cash_tests

URL = "https://outlook.office.com/book/coach@example.test/s/support"


class CourseOptionsTests(SchemaTransactionTestCase):
    source = cash_tests.LmsCashPricingTests.source
    save = cash_tests.LmsCashPricingTests.save
    publish = cash_tests.LmsCashPricingTests.publish
    quote = cash_tests.LmsCashPricingTests.quote

    def setUp(self):
        cash_tests.LmsCashPricingTests.setUp(self)
        for component in self.payload["components"]:
            if component["type"] == "reading":
                component["has_body"] = True
            if component["type"] == "quiz":
                component["quiz_summary"] = {"question_count": 1, "limit_attempts": False}
        self.coach = User.objects.create_user("options-coach@example.test", "x", full_name="Support Coach")
        InstructorProfile.objects.create(user=self.coach, status="approved")
        self.p = lms_review.workspace(self.row)["data"]["presentation"]
        self.p["setup"].update(
            coach_included=True,
            coach_required=True,
            team=[
                {
                    "user_id": str(self.coach.pk),
                    "role": "coach",
                    "can_edit": False,
                    "show_to_learners": False,
                    "booking_url": URL,
                }
            ],
        )
        self.spec.update(amount_minor=10000, coaching_extra_minor=2000)
        self.publish(presentation=self.p)
        for name in ("notify_order_paid", "_receipt", "notify_item_refunded", "_refund_notices"):
            mocked = patch("apps.commerce.services." + name)
            mocked.start()
            self.addCleanup(mocked.stop)
        self.session = patch(
            "apps.commerce.gateway.create_checkout_session",
            side_effect=lambda **kwargs: {
                "id": "cs_" + kwargs["metadata"]["id"],
                "url": "https://checkout.example.test/session",
            },
        )
        self.session.start()
        self.addCleanup(self.session.stop)

    def buy(self, included, user=None, currency="GBP"):
        user = user or self.learner
        result = services.create_order(
            user=user,
            course_ids=[self.row.course_id],
            currency=currency,
            coaching={str(self.row.course_id): included},
        )
        order = result["order"]
        services.fulfil_order(
            order_id=order.pk,
            payment_intent="pi_" + str(order.pk),
            amount_minor=order.total_minor,
            currency=currency,
        )
        return order, LmsAccess.objects.select_related("enrollment", "source_course", "revision").get(
            user=user, source_course=self.row
        )

    def test_checkout_choices_are_server_priced_and_booking_is_released_only_after_payment(self):
        result = services.create_order(
            user=self.learner,
            course_ids=[self.row.course_id],
            currency="GBP",
            coaching={str(self.row.course_id): True},
        )
        order = result["order"]
        self.assertEqual(order.total_minor, 12000)
        self.assertFalse(LmsAccess.objects.filter(user=self.learner).exists())
        with self.assertRaises(ServiceError):
            services.fulfil_order(
                order_id=order.pk, payment_intent="wrong", amount_minor=10000, currency="GBP"
            )
        order.refresh_from_db()
        self.assertEqual(order.status, "pending")
        services.fulfil_order(order_id=order.pk, payment_intent="correct", amount_minor=12000, currency="GBP")
        access = LmsAccess.objects.select_related("enrollment").get(user=self.learner)
        _, state = course_coaching.learner_status(user=self.learner, access_id=access.pk, currency="GBP")
        self.assertTrue(state["included"])
        self.assertEqual(state["coaches"][0]["booking_url"], URL)
        self.assertEqual(lms_course_setup.public_team(self.row), [])
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(f"/api/v1/commerce/coaching/access/{access.pk}").status_code, 404)
        self.client.force_login(self.learner)
        public = self.client.get(f"/api/v1/commerce/coaching/courses/{self.row.course_id}/offer").json()
        self.assertEqual((public["without_minor"], public["with_minor"]), (10000, 12000))
        self.assertNotIn("booking_url", str(public))

    def test_upgrade_preserves_enrollment_dates_progress_and_refund_removes_only_coaching(self):
        _, access = self.buy(False)
        self.assertIsNone(course_coaching.purchased(access))
        _, state = course_coaching.learner_status(user=self.learner, access_id=access.pk, currency="GBP")
        self.assertTrue(state["can_add"])
        self.assertEqual(state["coaches"], [])
        before = (access.enrollment_id, access.enrollment.enrolled_at, access.enrollment.access_expires_at)
        result = upgrade(user=self.learner, access_id=access.pk, currency="GBP")
        order = result["order"]
        self.assertEqual(order.total_minor, 2000)
        self.assertIsNone(course_coaching.purchased(access))
        with patch(
            "apps.commerce.gateway.retrieve_checkout_session",
            return_value={"status": "open", "url": result["checkout_url"]},
        ):
            retry = upgrade(user=self.learner, access_id=access.pk, currency="GBP")
        self.assertEqual(retry["order"].pk, order.pk)
        for _ in range(2):
            services.fulfil_order(
                order_id=order.pk, payment_intent="pi_upgrade", amount_minor=2000, currency="GBP"
            )
        access.enrollment.refresh_from_db()
        self.assertEqual(
            (access.enrollment_id, access.enrollment.enrolled_at, access.enrollment.access_expires_at), before
        )
        self.assertEqual(Enrollment.objects.filter(user=self.learner).count(), 1)
        self.assertEqual(course_coaching.purchased(access)["coaches"][0]["booking_url"], URL)
        with self.assertRaises(ServiceError):
            upgrade(user=self.learner, access_id=access.pk, currency="GBP")
        with patch("apps.commerce.gateway.refund", return_value="re_local"):
            services.request_refund(item=order.items.get(), by=self.staff)
        access.enrollment.refresh_from_db()
        self.assertEqual(access.enrollment.status, "active")
        self.assertIsNone(course_coaching.purchased(access))

    def test_explicit_currency_totals_and_cart_choices_survive_checkout(self):
        self.publish(
            {**self.spec, "currency_prices": [{"currency": "USD", "amount_minor": 14000}]},
            presentation=self.p,
        )
        services.add_to_cart(user=self.learner, course_id=self.row.course_id, include_coaching=False)
        priced = services.price_cart(user=self.learner, course_ids=[self.row.course_id], currency="USD")
        self.assertEqual(priced["total"], 11500)
        order, _ = self.buy(False, currency="USD")
        self.assertEqual(order.total_minor, 11500)
        self.assertFalse(order.items.get().lms_scope["coaching"]["included"])

    def test_calendar_duration_is_pinned_at_purchase_and_saved_edits_do_not_extend_existing_access(self):
        self.p["setup"]["access_duration"] = {"unit": "months", "count": 1}
        self.publish(presentation=self.p)
        start = datetime(2028, 1, 31, 12, tzinfo=ZoneInfo("UTC"))
        with patch("django.utils.timezone.now", return_value=start):
            _, access = self.buy(False)
        self.assertEqual(access.enrollment.access_expires_at, start.replace(month=2, day=29))
        self.p["setup"]["access_duration"] = {"unit": "years", "count": 1}
        self.publish(presentation=self.p)
        access.enrollment.refresh_from_db()
        self.assertEqual(access.enrollment.access_expires_at, start.replace(month=2, day=29))
        self.assertEqual(
            access_duration.expires(
                start.replace(month=2, day=29), {"access_duration": {"unit": "years", "count": 1}}
            ).day,
            28,
        )

    def test_coaching_can_be_added_without_charge_and_unpaid_receipts_never_unlock_it(self):
        self.publish({**self.spec, "coaching_extra_minor": None}, presentation=self.p)
        _, access = self.buy(False)
        result = upgrade(user=self.learner, access_id=access.pk, currency="GBP")
        result["order"].refresh_from_db()
        self.assertEqual(result["order"].status, "paid")
        self.assertEqual(result["order"].total_minor, 0)
        self.assertIsNotNone(course_coaching.purchased(access))

    def test_booking_url_and_required_coach_are_validated_before_publication(self):
        p = deepcopy(self.p)
        p["setup"]["team"][0]["booking_url"] = "javascript:alert(1)"
        with self.assertRaises(ServiceError):
            self.save(presentation=p)
        p["setup"]["team"][0]["booking_url"] = ""
        self.assertIn("course_coach_booking_required", lms_course_setup.publication_issues(p))

    def test_campaign_prices_use_the_selected_course_option_and_cart_card_matches_total(self):
        spec = {
            **self.spec,
            "offer": {
                "percent_off": 10,
                "starts_at": None,
                "ends_at": (timezone.now() + timedelta(days=1)).isoformat(),
                "max_redemptions": None,
            },
        }
        self.publish(spec, presentation=self.p)
        for included, amount in ((False, 8999), (True, 10900)):
            priced = services.price_cart(
                user=self.learner,
                course_ids=[self.row.course_id],
                currency="GBP",
                coaching={str(self.row.course_id): included},
            )
            self.assertEqual(priced["total"], amount)
            self.assertEqual(priced["quotes"][self.row.course_id]["sale_minor"], amount)
        public = self.client.get(f"/api/v1/commerce/coaching/courses/{self.row.course_id}/offer").json()
        self.assertEqual((public["without_minor"], public["with_minor"]), (8999, 10900))

    def test_replacing_the_cash_tier_does_not_silently_make_paid_coaching_free(self):
        from apps.commerce.models import CoursePrice, PriceTier

        # Reference tiers deliberately survive --keepdb test teardown.
        tier, _ = PriceTier.objects.update_or_create(
            name="A changed external price", defaults={"gbp_minor": 15000}
        )
        CoursePrice.objects.filter(course_id=self.row.course_id).update(tier=tier)
        with self.assertRaises(ServiceError) as error:
            course_coaching.offers([self.row.course_id], "GBP")
        self.assertEqual(error.exception.code, "coaching_price_review")


class InlineCatalogueTests(SchemaTransactionTestCase):
    def setUp(self):
        from core.tests import factories as f

        self.staff, _, self.learner, _ = f.users()
        self.client.force_login(self.staff)

    def test_concurrent_category_creates_share_the_name_lock(self):
        from concurrent.futures import ThreadPoolExecutor

        from django.db import connections

        def create(name):
            try:
                return str(catalogue.create_category(name=name).pk)
            except ServiceError as error:
                return error.code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            result = list(pool.map(create, ["Concurrent category", " concurrent   CATEGORY "]))
        self.assertEqual(result.count("duplicate_name"), 1)
        self.assertEqual(
            Category.objects.filter(name="Concurrent category").count()
            + Category.objects.filter(name="concurrent CATEGORY").count(),
            1,
        )

    def test_category_name_is_shared_and_duplicate_normalized_names_are_rejected(self):
        response = self.client.post(
            "/api/v1/console/categories", {"name": "  Project   Skills "}, content_type="application/json"
        )
        self.assertEqual(response.status_code, 200)
        identity = response.json()["id"]
        self.assertTrue(
            any(str(row["id"]) == identity for row in self.client.get("/api/v1/catalog/categories").json())
        )
        response = self.client.post(
            "/api/v1/console/categories", {"name": "project skills"}, content_type="application/json"
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(Category.objects.filter(name="Project Skills").count(), 1)

    def test_programme_uses_shared_draft_and_duplicate_names_are_rejected(self):
        category = catalogue.create_category(name="Programme category")
        row = programmes.save_programme(
            by=self.staff, values={"title": "New Programme", "category_id": category.pk}
        )
        with self.assertRaises(ServiceError):
            programmes.save_programme(
                by=self.staff, values={"title": " new   programme ", "category_id": category.pk}
            )
        self.assertEqual(Programme.objects.count(), 1)
        self.assertEqual(row.path.status, "draft")
        self.client.force_login(self.learner)
        self.assertEqual(
            self.client.post(
                "/api/v1/console/programmes",
                {"title": "Unapproved Programme", "category_id": str(category.pk)},
                content_type="application/json",
            ).status_code,
            403,
        )
