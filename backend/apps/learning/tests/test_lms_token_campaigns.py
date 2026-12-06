from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

from django.db import connections
from django.utils import timezone

from apps.catalog import lms_token_campaigns as campaigns
from apps.catalog.lms_offer_models import LmsTokenRedemption
from apps.catalog.lms_tariffs import CourseTokenPolicy
from apps.commerce import wallet
from apps.commerce.models import TokenGrant, TokenLedgerEntry, TokenSpend
from apps.learning import lms_token_sales
from apps.learning.lms_sale_models import LmsSaleBinding
from core.errors import ServiceError
from core.tenancy import tenant_context
from core.tests.base import SchemaTransactionTestCase

from . import test_lms_token_sales as fixtures


class TokenCampaignTests(SchemaTransactionTestCase):
    setUp = fixtures.SourceTokenSalesTests.setUp
    buy = fixtures.SourceTokenSalesTests.buy

    def publish(self, offer=None, regular=100):
        with tenant_context(staff=True):
            policy = CourseTokenPolicy(offer=offer).model_dump(mode="json")
            self.course.full_course_token_price = regular
            self.course.save()
            self.material.course = self.course
            terms = campaigns.publish_terms(
                self.material,
                {
                    "token_policy": policy,
                    "full_course_tokens": regular,
                    "components": [
                        {"component_id": "reading", "token_price": 10},
                        {"component_id": "quiz", "token_price": 90},
                    ],
                },
                self.outline,
            )
            self.material.mapping_info.update(terms)
            self.material.save()
            return terms["token_terms_version"]

    def full(self, user, price, version):
        with tenant_context(user_id=user.pk):
            return lms_token_sales.unlock_full(
                user=user, course_id=self.course.pk, expected_price=price, expected_version=version
            )

    def test_public_offer_update_expiry_and_historical_receipt(self):
        version = self.publish({"mode": "price", "value": 50, "first_buyers": 1, "days": 2})
        url = f"/api/v1/learning/lms-offers/{self.course.pk}"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.content)
        terms = response.json()["token_quote"]
        self.assertEqual(
            (terms["regular"], terms["price"], terms["discount_percent"], terms["remaining"]),
            (100, 50, 50, 1),
        )
        self.assertNotIn("members", terms)
        self.client.force_login(self.user)
        response = self.client.post(
            url + "/unlock-course",
            {"expected_price": 50, "expected_version": version},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["tokens_spent"], 50)
        self.assertEqual(
            self.client.post(
                url + "/unlock-course",
                {"expected_price": 50, "expected_version": version},
                content_type="application/json",
            ).status_code,
            409,
        )
        with tenant_context(staff=True):
            self.assertEqual(campaigns.quote(self.material, self.other)["price"], 100)
            receipt = LmsSaleBinding.objects.get(receipt_kind="course_token").scope["token_quote"]
            self.assertEqual(receipt["price"], 50)
        self.publish(None, regular=120)
        with self.assertRaises(ServiceError):
            self.full(self.other, 50, version)
        with tenant_context(staff=True):
            self.assertEqual(
                LmsSaleBinding.objects.get(receipt_kind="course_token").scope["token_quote"], receipt
            )
            self.assertEqual(wallet.get_balance(self.user), 50)
        now = timezone.now()
        self.publish({"mode": "percent", "value": 25, "starts_at": now.isoformat(), "days": 2})
        self.assertEqual(campaigns.quote(self.material, now=now - timedelta(seconds=1))["price"], 100)
        self.assertEqual(campaigns.quote(self.material, now=now)["price"], 75)
        self.assertEqual(campaigns.quote(self.material, now=now + timedelta(days=2))["price"], 100)

    def test_frozen_percentage_of_cohort_and_failed_attempt_uses_no_place(self):
        self.material.source_metadata = {"cohort_id": "co-1"}
        offer = {
            "mode": "percent",
            "value": 50,
            "audience": "cohort",
            "audience_percent": 50,
            "roster": [self.user.email, self.other.email],
            "first_buyers": 2,
        }
        version = self.publish(offer)
        self.assertEqual(campaigns.quote(self.material, self.user)["remaining"], 1)
        self.assertEqual(campaigns.quote(self.material, self.staff)["price"], 100)
        with self.assertRaises(wallet.InsufficientTokens):
            self.full(self.other, 50, version)
        self.assertFalse(LmsTokenRedemption.objects.exists())
        self.assertEqual(self.full(self.user, 50, version)["tokens_spent"], 50)
        with self.assertRaisesMessage(ServiceError, "frozen roster"):
            self.publish({**offer, "roster": [self.user.email]})
        self.assertEqual(LmsTokenRedemption.objects.count(), 1)

    def test_paid_credit_is_net_of_refunds_and_excludes_bonus_and_admin(self):
        version = self.publish({"mode": "price", "value": 50})
        with tenant_context(staff=True):
            grant = TokenGrant.objects.get(user=self.user)
            grant.source, grant.unit_cost_gbp = "pack", 1
            grant.save()
        receipt = self.buy()
        with tenant_context(staff=True):
            spend = TokenSpend.objects.get(entitlement_id=receipt["entitlement_id"])
            self.assertEqual(spend.paid_tokens_used, 10)
            base = campaigns.quote(self.material, self.user, {"reading"}, delivery=self.scope["delivery"])
            self.assertEqual(base["price"], 40)
            TokenLedgerEntry.objects.create(
                user=self.user,
                spend=spend,
                kind="refund_reversal",
                amount=4,
                balance_after=wallet.get_balance(self.user),
            )
            self.assertEqual(
                campaigns.quote(self.material, self.user, {"reading"}, delivery=self.scope["delivery"])[
                    "price"
                ],
                44,
            )
        self.assertEqual(self.full(self.user, 44, version)["access_id"], receipt["access_id"])

    def test_free_activity_creates_rights_without_a_wallet_debit(self):
        version = self.publish()
        with tenant_context(staff=True):
            self.offer.token_price = 0
            self.offer.save()
        self.assertEqual(self.buy()["balance"], 100)
        self.assertFalse(TokenSpend.objects.filter(user=self.user).exists())
        self.assertEqual(self.full(self.user, 100, version)["balance"], 0)

    def test_upgrade_respects_remaining_activity_value_and_can_cost_zero(self):
        version = self.publish({"mode": "price", "value": 5})
        with tenant_context(staff=True):
            grant = TokenGrant.objects.get(user=self.user)
            grant.source, grant.unit_cost_gbp = "topup", 1
            grant.save()
        receipt = self.buy()
        bought = self.full(self.user, 0, version)
        self.assertEqual(bought["access_id"], receipt["access_id"])
        self.assertEqual(bought["balance"], 90)
        with tenant_context(staff=True):
            self.assertFalse(TokenSpend.objects.filter(scope="course").exists())
            self.assertFalse(LmsTokenRedemption.objects.exists())
            terms = LmsSaleBinding.objects.get(receipt_kind="course_token").scope["token_quote"]
            self.assertEqual(terms["upgrade_credit"], 5)

    def test_unowned_value_caps_upgrade_and_bonus_funding_never_creates_paid_credit(self):
        self.publish()
        with tenant_context(staff=True):
            grant = TokenGrant.objects.get(user=self.user)
            grant.source, grant.unit_cost_gbp, grant.amount, grant.remaining = "pack", 1, 1, 1
            grant.save()
            wallet.grant_tokens(user=self.user, source="bonus", amount=99, actor=self.staff)
        self.buy()
        with tenant_context(staff=True):
            spend = TokenSpend.objects.get(user=self.user)
            self.assertEqual(spend.paid_tokens_used, 1)
            self.assertEqual(
                campaigns.quote(self.material, self.user, {"reading"}, delivery=self.scope["delivery"])[
                    "price"
                ],
                90,
            )

    def test_no_double_sale_of_the_last_place_on_separate_connections(self):
        version = self.publish({"mode": "price", "value": 50, "first_buyers": 1})
        with tenant_context(staff=True):
            wallet.grant_tokens(user=self.other, source="admin", amount=100, actor=self.staff)
        gate = Barrier(2)

        def buy_last(user):
            try:
                gate.wait(timeout=15)
                return self.full(user, 50, version)["tokens_spent"]
            except ServiceError as error:
                return error.code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(buy_last, [self.user, self.other]))
        self.assertCountEqual(results, [50, "offer_changed"])
        with tenant_context(staff=True):
            self.assertEqual(LmsTokenRedemption.objects.count(), 1)
            self.assertEqual(TokenSpend.objects.filter(scope="course").count(), 1)
