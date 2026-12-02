"""Token receipts pin Source IDs, price and history without broadening access."""

from copy import deepcopy
from datetime import timedelta
from unittest.mock import patch

from django.utils import timezone

from apps.catalog import lms_offers
from apps.catalog.lms_offer_models import LmsTokenOffer
from apps.commerce import unlock, wallet
from apps.commerce.models import TokenSpend
from apps.learning import lms_sale_access, lms_services, lms_token_sales
from apps.learning.lms_models import LmsAccess, LmsProgress
from apps.platform.models import ContentEntitlement
from core.errors import ServiceError
from core.tenancy import tenant_context
from core.tests.base import SchemaTransactionTestCase

from . import test_lms_scoped_sales as stage_tests


class SourceTokenSalesTests(SchemaTransactionTestCase):
    def setUp(self):
        stage_tests.ScopedSourceSalesTests.setUp(self)
        for target, value in (
            ("apps.learning.lms_token_sales.approved_scope", self.scope),
            ("apps.learning.lms_token_sales.references", (self.material, self.outline)),
            ("apps.catalog.lms_offers.approved_scope", self.scope),
            ("apps.catalog.lms_offers.references", (self.material, self.outline)),
        ):
            reader = patch(target, side_effect=lambda *a, _value=value, **kw: deepcopy(_value))
            reader.start()
            self.addCleanup(reader.stop)
        with tenant_context(staff=True):
            self.offer = LmsTokenOffer.objects.create(
                source_course=self.material,
                course=self.course,
                title="Reading only",
                component_ids=["reading"],
                token_price=10,
                is_active=True,
            )
            wallet.grant_tokens(user=self.user, source="admin", amount=100, actor=self.staff)

    def buy(self, offer=None, version=None):
        offer = offer or self.offer
        with tenant_context(user_id=self.user.pk):
            return lms_token_sales.unlock(
                user=self.user, offer_id=offer.pk, expected_version=version or offer.version
            )

    def test_receipt_debits_once_and_opens_only_the_selected_source_ids(self):
        bought = self.buy()
        self.assertEqual(bought["balance"], 90)
        with tenant_context(user_id=self.user.pk):
            access = lms_services.access_for(self.user, bought["access_id"])
            self.assertEqual(lms_sale_access.selection(access), {"reading"})
            with self.assertRaises(ServiceError):
                lms_services.component_for(access, "quiz")
            with self.assertRaises(ServiceError):
                self.buy()
            self.assertEqual(wallet.get_balance(self.user), 90)
            self.assertEqual(TokenSpend.objects.filter(user=self.user).count(), 1)
            self.assertEqual(ContentEntitlement.objects.filter(user=self.user).update(expires_at=None), 0)

    def test_full_course_api_checks_the_displayed_price_before_spending_and_only_handles_source_courses(self):
        with tenant_context(staff=True):
            self.course.full_course_token_price = 20
            self.course.save()
        self.client.force_login(self.user)
        endpoint = f"/api/v1/learning/lms-offers/{self.course.pk}/unlock-course"
        self.assertEqual(
            self.client.post(endpoint, {"expected_price": 19}, content_type="application/json").status_code,
            409,
        )
        with tenant_context(user_id=self.user.pk):
            self.assertEqual(wallet.get_balance(self.user), 100)
        response = self.client.post(endpoint, {"expected_price": 20}, content_type="application/json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["tokens_spent"], 20)
        with tenant_context(user_id=self.user.pk):
            self.assertIsNone(
                lms_sale_access.selection(LmsAccess.objects.get(pk=response.json()["access_id"]))
            )

    def test_stale_price_and_removed_activity_fail_before_wallet_debit(self):
        with self.assertRaises(ServiceError):
            self.buy(version=999)
        with tenant_context(staff=True):
            self.offer.component_ids = ["removed-source-id"]
            self.offer.save()
        with self.assertRaises(ServiceError):
            self.buy()
        with tenant_context(user_id=self.user.pk):
            self.assertEqual(wallet.get_balance(self.user), 100)
            self.assertFalse(TokenSpend.objects.filter(user=self.user).exists())

    def test_editing_a_paid_selection_creates_a_new_offer_and_keeps_the_old_students_rights(self):
        first = self.buy()
        with tenant_context(staff=True):
            revised = lms_offers.save(
                by=self.staff,
                source_id=self.material.pk,
                offer_id=self.offer.pk,
                expected_version=1,
                title="Quiz only",
                component_ids=["quiz"],
                token_price=20,
                is_active=True,
            )
            self.assertNotEqual(revised.pk, self.offer.pk)
            self.offer.refresh_from_db()
            self.assertFalse(self.offer.is_active)
        with tenant_context(user_id=self.user.pk):
            access = lms_services.access_for(self.user, first["access_id"])
            self.assertEqual(lms_sale_access.selection(access), {"reading"})
            progress = LmsProgress.objects.create(
                access=access,
                revision=self.revision,
                user=self.user,
                component_id="reading",
                response="Retained notes",
            )
        second = self.buy(revised)
        self.assertEqual(first["access_id"], second["access_id"])
        with tenant_context(user_id=self.user.pk):
            access = lms_services.access_for(self.user, first["access_id"])
            self.assertEqual(lms_sale_access.selection(access), {"reading", "quiz"})
            self.assertEqual(LmsProgress.objects.get(pk=progress.pk).response, "Retained notes")

    def test_expired_token_receipt_can_be_renewed_without_a_new_learning_history(self):
        first = self.buy()
        with tenant_context(staff=True):
            ContentEntitlement.objects.filter(pk=first["entitlement_id"]).update(
                expires_at=timezone.now() - timedelta(seconds=1)
            )
        with tenant_context(user_id=self.user.pk):
            access = LmsAccess.objects.get(pk=first["access_id"])
            self.assertEqual(lms_sale_access.selection(access, refresh=True), set())
        renewed = self.buy()
        self.assertEqual(renewed["access_id"], first["access_id"])
        self.assertNotEqual(renewed["entitlement_id"], first["entitlement_id"])
        with tenant_context(user_id=self.user.pk):
            self.assertEqual(wallet.get_balance(self.user), 80)

    def test_full_course_token_unlock_pins_source_identity_and_upgrades_the_same_partial_history(self):
        first = self.buy()
        with tenant_context(staff=True):
            self.course.full_course_token_price = 20
            self.course.save()
        with tenant_context(user_id=self.user.pk):
            unlock.unlock_course(user=self.user, course_id=self.course.pk)
            access = lms_services.access_for(self.user, first["access_id"])
            self.assertIsNone(lms_sale_access.selection(access))
            self.assertEqual(wallet.get_balance(self.user), 70)
            self.assertEqual(LmsAccess.objects.filter(user=self.user).count(), 1)

    def test_administrator_course_revoke_blocks_old_tokens_and_another_purchase(self):
        first = self.buy()
        with tenant_context(staff=True):
            ContentEntitlement.objects.create(
                user=self.user,
                scope="course",
                target_id=self.course.pk,
                source="admin_grant",
                granted_at=timezone.now() - timedelta(days=1),
                revoked_at=timezone.now(),
            )
        with tenant_context(user_id=self.user.pk):
            with self.assertRaises(ServiceError):
                lms_services.access_for(self.user, first["access_id"])
            with self.assertRaises(ServiceError):
                self.buy()
            self.assertEqual(wallet.get_balance(self.user), 90)

    def test_typed_public_prices_do_not_expose_private_content_and_anonymous_cannot_unlock(self):
        self.client.logout()
        response = self.client.get(f"/api/v1/learning/lms-offers/{self.course.pk}")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["items"][0]["token_price"], 10)
        self.assertNotIn("component_ids", response.json()["items"][0])
        self.assertEqual(
            self.client.post(
                f"/api/v1/learning/lms-offers/{self.offer.pk}/unlock",
                {"expected_version": 1},
                content_type="application/json",
            ).status_code,
            401,
        )

    def test_live_subscription_temporarily_adds_full_rights_without_charging_again(self):
        from apps.commerce.models import Plan, Subscription

        first = self.buy()
        with tenant_context(staff=True):
            self.course.in_subscription = True
            self.course.full_course_token_price = 30
            self.course.save()
            plan = Plan.objects.create(
                code="source-unlimited",
                name="Unlimited",
                audience="personal",
                kind="unlimited_b2c",
                interval="month",
                is_active=True,
            )
            sub = Subscription.objects.create(
                user=self.user,
                plan=plan,
                currency_id="GBP",
                status="active",
                current_period_end=timezone.now() + timedelta(days=1),
            )
        with tenant_context(user_id=self.user.pk):
            access = lms_services.access_for(self.user, first["access_id"])
            self.assertIsNone(lms_sale_access.selection(access))
            with self.assertRaises(ServiceError):
                lms_token_sales.unlock_full(user=self.user, course_id=self.course.pk, expected_price=30)
            self.assertEqual(wallet.get_balance(self.user), 90)
        with tenant_context(staff=True):
            sub.current_period_end = timezone.now() - timedelta(seconds=1)
            sub.save()
        with tenant_context(user_id=self.user.pk):
            access = lms_services.access_for(self.user, first["access_id"])
            self.assertEqual(lms_sale_access.selection(access), {"reading"})

    def test_expired_old_enrolment_keeps_independent_paid_parts_visible_and_playable(self):
        from apps.learning.models import Enrollment

        first = self.buy()
        with tenant_context(staff=True):
            access = LmsAccess.objects.get(pk=first["access_id"])
            Enrollment.objects.filter(pk=access.enrollment_id).update(
                status="expired", access_expires_at=timezone.now() - timedelta(days=1)
            )
        self.client.force_login(self.user)
        library = self.client.get("/api/v1/learning/lms")
        self.assertEqual(library.status_code, 200)
        self.assertEqual(library.json()["items"][0]["id"], str(access.pk))
        self.assertIsNone(library.json()["items"][0]["enrollment_id"])
        player = self.client.get(f"/api/v1/learning/enrollments/{access.enrollment_id}")
        self.assertEqual(player.status_code, 200, player.content)
        self.assertEqual(player.json()["lms_access_id"], str(access.pk))
        with tenant_context(user_id=self.user.pk):
            self.assertEqual(
                lms_sale_access.selection(lms_services.access_for(self.user, access.pk)), {"reading"}
            )

    def test_hiding_unchanged_sold_offer_does_not_depend_on_source_availability(self):
        first = self.buy()
        with (
            tenant_context(staff=True),
            patch(
                "apps.catalog.lms_offers.references",
                side_effect=ServiceError("source_unavailable", "Unavailable", status=503),
            ) as reader,
        ):
            hidden = lms_offers.save(
                by=self.staff,
                source_id=self.material.pk,
                offer_id=self.offer.pk,
                expected_version=1,
                title="Hidden reading",
                component_ids=["reading"],
                token_price=10,
                is_active=False,
            )
            self.assertFalse(hidden.is_active)
            reader.assert_not_called()
        with tenant_context(user_id=self.user.pk):
            self.assertEqual(
                lms_sale_access.selection(lms_services.access_for(self.user, first["access_id"])), {"reading"}
            )

    def test_cash_upgrade_and_refund_keep_separately_paid_parts_and_one_history(self):
        from apps.commerce import services
        from apps.commerce.models import Order, OrderItem
        from apps.learning.models import Enrollment

        first = self.buy()
        with tenant_context(staff=True):
            access = LmsAccess.objects.get(pk=first["access_id"])
            Enrollment.objects.filter(pk=access.enrollment_id).update(
                status="expired", access_expires_at=timezone.now() - timedelta(days=1)
            )
        with tenant_context(user_id=self.user.pk):
            order = Order.objects.create(
                user=self.user,
                currency_id="GBP",
                subtotal_minor=2000,
                total_minor=2000,
                gbp_total_minor=2000,
                fx_rate=1,
            )
            item = OrderItem.objects.create(
                order=order,
                user=self.user,
                course=self.course,
                lms_source_course=self.material,
                lms_source_revision=self.revision,
                lms_scope=deepcopy(self.scope["delivery"]),
                list_minor=2000,
                gross_minor=2000,
                gbp_gross_minor=2000,
            )
            with patch("apps.commerce.services._receipt"), patch("apps.commerce.services.notify_order_paid"):
                services.fulfil_order(
                    order_id=order.pk,
                    payment_intent="isolated-test-payment",
                    amount_minor=2000,
                    currency="GBP",
                )
            access = lms_services.access_for(self.user, first["access_id"])
            self.assertIsNone(lms_sale_access.selection(access))
            item.refresh_from_db()
            self.assertEqual(item.enrollment_id, access.enrollment_id)
            self.assertEqual(LmsAccess.objects.filter(user=self.user).count(), 1)
            with (
                patch("apps.commerce.services.gateway.refund", return_value="isolated-refund"),
                patch("apps.commerce.services.notify_item_refunded"),
                patch("apps.commerce.services._refund_notices"),
            ):
                services.request_refund(item=item, by=self.user)
            self.assertEqual(
                lms_sale_access.selection(lms_services.access_for(self.user, access.pk)), {"reading"}
            )
            self.assertEqual(wallet.get_balance(self.user), 90)

    def test_running_unpaid_quiz_snapshot_is_rejected_before_source_or_attempt_reuse(self):
        from apps.learning.lms_models import LmsAttempt

        first = self.buy()
        with tenant_context(user_id=self.user.pk):
            access = LmsAccess.objects.get(pk=first["access_id"])
            LmsAttempt.objects.create(
                access=access,
                revision=self.revision,
                user=self.user,
                component_id="quiz",
                question_snapshot={"questions": []},
                attempt_no=1,
                started_at=timezone.now(),
            )
            with (
                patch("apps.learning.lms_services.component_for") as reader,
                self.assertRaises(ServiceError) as denied,
            ):
                lms_services.start_attempt(user=self.user, access_id=access.pk, component_id="quiz")
            self.assertEqual(denied.exception.status, 404)
            reader.assert_not_called()
