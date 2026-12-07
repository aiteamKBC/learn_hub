"""Optional review pricing reaches real quotes/checkout only after publication."""

import json
from copy import deepcopy
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.utils import timezone

from apps.catalog import lms_cash_pricing as cash
from apps.catalog import lms_review
from apps.catalog import services as catalogue
from apps.commerce import pricing, services
from apps.commerce.models import (
    CoursePrice,
    Currency,
    FxRate,
    Order,
    PriceTier,
    PriceTierAmount,
    Promotion,
    RegionalPrice,
)
from apps.commerce.tests.test_commerce import fake_session
from apps.platform import services as platform
from core.errors import ServiceError
from core.tests.base import SchemaTransactionTestCase

from . import test_lms_review as review_tests


class LmsCashPricingTests(SchemaTransactionTestCase):
    source = review_tests.LmsReviewTests.source
    save = review_tests.LmsReviewTests.save

    def setUp(self):
        review_tests.LmsReviewTests.setUp(self)
        for code, exponent, rate in [
            ("GBP", 2, "1"),
            ("USD", 2, "1.25"),
            ("EGP", 2, "60"),
            ("JPY", 0, "200"),
            ("KWD", 3, "0.4"),
        ]:
            Currency.objects.update_or_create(
                code=code, defaults={"name": code, "exponent": exponent, "is_active": True}
            )
            FxRate.objects.update_or_create(
                currency_id=code,
                rate_date=timezone.now().date(),
                defaults={"rate": Decimal(rate), "source": "manual"},
            )
        self.spec = {
            "currency": "GBP",
            "amount_minor": 12345,
            "currency_prices": [],
            "regional_prices": [],
            "offer": None,
        }

    def publish(self, spec=None, **changes):
        state = self.save(cash_price="manual", pricing=spec or self.spec, **changes)
        with patch("apps.catalog.lms_readiness.review", return_value=([], None)):
            result = lms_review.publish(
                source_id=self.row.pk,
                expected_version=state["version"],
                actor=self.staff,
                reason="Reviewed optional prices",
            )
        self.row.refresh_from_db()
        return result

    def quote(self, code="GBP", country="", now=None):
        return pricing.quote([self.row.course_id], code, country=country, now=now)[self.row.course_id]

    def test_publication_creates_a_private_price_with_template_flag(self):
        result = self.publish()
        self.assertTrue(result["is_public"])
        tier = CoursePrice.objects.select_related("tier").get(course_id=self.row.course_id).tier
        self.assertFalse(tier.is_template)
        self.assertEqual(tier.gbp_minor, self.spec["amount_minor"])

    def test_draft_has_no_financial_writes_and_incomplete_price_can_be_saved(self):
        before = (PriceTier.objects.count(), Promotion.objects.count(), RegionalPrice.objects.count())
        self.save(cash_price="manual", pricing={**self.spec, "amount_minor": None})
        self.assertFalse(CoursePrice.objects.filter(course=self.row.course).exists())

        self.assertEqual(
            before, (PriceTier.objects.count(), Promotion.objects.count(), RegionalPrice.objects.count())
        )
        with self.assertRaises(ServiceError) as error:
            with patch("apps.catalog.lms_readiness.review", return_value=([], None)):
                lms_review.publish(
                    source_id=self.row.pk, expected_version=1, actor=self.staff, reason="Missing price"
                )
        self.assertEqual(error.exception.code, "price_required")
        self.assertFalse(CoursePrice.objects.filter(course=self.row.course).exists())

    def test_pre_upgrade_draft_can_be_reviewed_and_published_without_unnecessary_edits(self):
        state = self.save()
        saved = self.row.mapping_info["review_workspace"]
        saved["base_signature"] = lms_review.signature(self.row, legacy=True)
        saved["data"].pop("pricing", None)
        saved["base_data"].pop("pricing", None)
        self.row.save(update_fields=["mapping_info"])
        current = lms_review.workspace(self.row)
        self.assertFalse(current["catalogue_changed"])
        self.assertFalse(current["stale"])
        with patch("apps.catalog.lms_readiness.review", return_value=([], None)):
            result = lms_review.publish(
                source_id=self.row.pk,
                expected_version=state["version"],
                actor=self.staff,
                reason="Reviewed an existing saved draft",
            )
        self.assertTrue(result["is_public"])

    def test_manual_price_does_not_change_shared_tier_or_other_courses(self):
        tier, _ = PriceTier.objects.get_or_create(name="Shared legacy price", defaults={"gbp_minor": 9900})
        other = catalogue.create_course(
            title="Other course", slug="other-course", ownership="platform", created_by=self.staff
        )
        CoursePrice.objects.create(course=self.row.course, tier=tier)
        CoursePrice.objects.create(course=other, tier=tier)
        PriceTierAmount.objects.create(tier=tier, currency_id="USD", amount_minor=14900, is_locked=True)
        result = self.publish({**self.spec, "currency_prices": [{"currency": "USD", "amount_minor": 15900}]})
        tier.refresh_from_db()
        self.assertEqual(tier.gbp_minor, 9900)
        self.assertEqual(CoursePrice.objects.get(course=other).tier_id, tier.pk)
        self.assertEqual(PriceTierAmount.objects.get(tier=tier, currency_id="USD").amount_minor, 14900)
        self.assertEqual(self.quote()["list_minor"], 12345)
        self.assertEqual(self.quote("USD")["list_minor"], 15900)
        self.assertEqual(result["data"]["cash_price"], "manual")
        self.assertEqual(result["data"]["pricing"]["amount_minor"], 12345)

    def test_primary_currency_and_zero_three_decimal_prices_are_exact(self):
        self.publish(
            {
                **self.spec,
                "currency": "KWD",
                "amount_minor": 12345,
                "currency_prices": [
                    {"currency": "JPY", "amount_minor": 1234},
                    {"currency": "GBP", "amount_minor": 3011},
                ],
            }
        )
        self.assertEqual(self.quote("KWD")["list_minor"], 12345)
        self.assertEqual(self.quote("JPY")["list_minor"], 1234)
        self.assertEqual(self.quote()["list_minor"], 3011)
        self.assertEqual(CoursePrice.objects.get(course=self.row.course).tier.gbp_minor, 3086)
        self.assertEqual(cash.initial(self.row)["currency"], "KWD")
        # Explicit prices survive exchange-rate changes.
        FxRate.objects.filter(currency_id="KWD").update(rate=Decimal("0.5"))
        self.assertEqual(self.quote("KWD")["list_minor"], 12345)

    def test_region_only_applies_to_matching_country_and_currency_and_respects_master_switch(self):
        self.publish(
            {
                **self.spec,
                "currency_prices": [{"currency": "EGP", "amount_minor": 700000}],
                "regional_prices": [{"country": "EG", "currency": "EGP", "amount_minor": 500000}],
            }
        )
        self.assertEqual(self.quote("EGP", "EG")["list_minor"], 500000)
        self.assertEqual(self.quote("EGP", "GB")["list_minor"], 700000)
        self.assertEqual(self.quote("GBP", "EG")["list_minor"], 12345)
        try:
            platform.set_setting(key="pricing.regional_enabled", value=False, by=self.staff)
            self.assertEqual(self.quote("EGP", "EG")["list_minor"], 700000)
        finally:
            platform.set_setting(key="pricing.regional_enabled", value=True, by=self.staff)
        region = RegionalPrice.objects.get(course=self.row.course)
        self.publish()
        region.refresh_from_db()
        self.assertFalse(region.is_active)

    def test_legacy_locked_currency_and_inherited_country_survive_optional_edits(self):
        tier, _ = PriceTier.objects.get_or_create(name="Inherited price", defaults={"gbp_minor": 12345})
        CoursePrice.objects.create(course=self.row.course, tier=tier)
        PriceTierAmount.objects.create(tier=tier, currency_id="USD", amount_minor=13999, is_locked=True)
        PriceTierAmount.objects.create(tier=tier, currency_id="EGP", amount_minor=888888, is_locked=False)
        RegionalPrice.objects.create(tier=tier, country="EG", currency_id="EGP", amount_minor=444444)
        spec = cash.initial(self.row)
        self.assertEqual(spec["currency_prices"], [{"currency": "USD", "amount_minor": 13999}])
        self.publish(spec)
        self.assertEqual(self.quote("USD")["list_minor"], 13999)
        self.assertEqual(self.quote("EGP")["list_minor"], 888888)
        self.assertEqual(self.quote("EGP", "EG")["list_minor"], 444444)
        self.assertTrue(RegionalPrice.objects.filter(tier=tier, country="EG", is_active=True).exists())

    def test_offer_schedule_returns_to_regular_price_at_end_and_count(self):
        now = timezone.now()
        start, end = now + timedelta(days=1), now + timedelta(days=2)
        self.publish(
            {
                **self.spec,
                "offer": {
                    "percent_off": 20,
                    "starts_at": start.isoformat(),
                    "ends_at": end.isoformat(),
                    "max_redemptions": 2,
                },
            }
        )
        self.assertIsNone(self.quote(now=now)["sale_minor"])
        self.assertLess(self.quote(now=start)["sale_minor"], 12345)
        self.assertIsNone(self.quote(now=end)["sale_minor"])
        promo = cash.owned_promotion(self.row)
        Promotion.objects.filter(pk=promo.pk).update(redeemed_count=2)
        self.assertIsNone(self.quote(now=start)["sale_minor"])

    def test_count_only_offer_preserves_usage_and_purchases_do_not_stale_draft(self):
        spec = {
            **self.spec,
            "offer": {"percent_off": 25, "starts_at": None, "ends_at": None, "max_redemptions": 2},
        }
        self.publish(spec)
        self.assertIsNotNone(self.quote()["sale_minor"])
        state = self.save(cash_price="manual", pricing=cash.initial(self.row))
        promo = cash.owned_promotion(self.row)
        Promotion.objects.filter(pk=promo.pk).update(redeemed_count=1)
        self.assertEqual(state["base_signature"], lms_review.signature(self.row))
        self.publish(cash.initial(self.row))
        promo.refresh_from_db()
        self.assertEqual(promo.redeemed_count, 1)
        self.assertEqual(cash.initial(self.row)["offer"]["ends_at"], None)
        self.publish()
        promo.refresh_from_db()
        self.assertFalse(promo.is_active)
        self.assertIsNone(self.quote()["sale_minor"])

    @patch("apps.commerce.gateway.create_checkout_session", side_effect=fake_session)
    @patch("apps.catalog.lms_readiness.review", return_value=([], None))
    def test_pending_checkout_reserves_last_place_and_next_checkout_uses_regular_price(
        self, readiness, gateway
    ):
        self.publish(
            {
                **self.spec,
                "offer": {"percent_off": 20, "starts_at": None, "ends_at": None, "max_redemptions": 1},
            }
        )
        first = services.create_order(user=self.learner, course_ids=[self.row.course_id], currency="GBP")[
            "order"
        ]
        second = services.create_order(user=self.staff, course_ids=[self.row.course_id], currency="GBP")[
            "order"
        ]
        self.assertIsNotNone(first.promotion_id)
        self.assertLess(first.total_minor, 12345)
        self.assertIsNone(second.promotion_id)
        self.assertEqual(second.total_minor, 12345)
        # An abandoned checkout releases the reservation.
        services.expire_order(order_id=first.pk)
        services.expire_order(order_id=second.pk)
        third = services.create_order(user=self.staff, course_ids=[self.row.course_id], currency="GBP")[
            "order"
        ]
        self.assertEqual(third.promotion_id, first.promotion_id)
        self.assertEqual(Order.objects.filter(status="pending", promotion_id=first.promotion_id).count(), 1)
        self.assertEqual(gateway.call_count, 3)

    def test_price_configuration_changes_stale_the_review_but_unrelated_course_does_not(self):
        self.publish()
        state = self.save(cash_price="manual", pricing=cash.initial(self.row))
        other = catalogue.create_course(
            title="Other", slug="other", ownership="platform", created_by=self.staff
        )
        RegionalPrice.objects.create(course=other, country="EG", currency_id="EGP", amount_minor=20000)
        self.assertEqual(state["base_signature"], lms_review.signature(self.row))
        tier = CoursePrice.objects.get(course=self.row.course).tier
        PriceTierAmount.objects.filter(tier=tier, currency_id="GBP").update(amount_minor=14000)
        with self.assertRaises(ServiceError) as error:
            lms_review.publish(
                source_id=self.row.pk,
                expected_version=state["version"],
                actor=self.staff,
                reason="Stale price",
            )
        self.assertEqual(error.exception.code, "review_changed")

    def test_expanded_global_campaign_is_not_changed_by_course_editor(self):
        self.publish({**self.spec, "offer": {"percent_off": 20, "ends_at": None, "max_redemptions": 2}})
        promo = cash.owned_promotion(self.row)
        promo.targets.create(target_type="all")
        self.publish()
        promo.refresh_from_db()
        self.assertTrue(promo.is_active)
        self.assertEqual(promo.targets.count(), 2)

    def test_api_options_permissions_schema_and_optional_defaults(self):
        url = f"/api/v1/console/lms-sources/{self.row.pk}/review/pricing-options"
        self.client.force_login(self.learner)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.staff)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        codes = {c["code"]: c["exponent"] for c in response.json()["currencies"]}
        self.assertEqual(codes["KWD"], 3)
        self.assertIsNone(response.json()["initial"]["offer"])
        state = lms_review.workspace(self.row)
        data = deepcopy(state["data"])
        data.update(cash_price="manual", pricing={**self.spec, "amount_minor": 12.5})
        response = self.client.put(
            url.removesuffix("/pricing-options"),
            json.dumps(
                {
                    "expected_version": state["version"],
                    "base_signature": state["base_signature"],
                    "source_fingerprint": state["source_fingerprint"],
                    "data": data,
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 422)

    def test_invalid_duplicates_limits_and_naive_dates_are_rejected(self):
        invalid = [
            {**self.spec, "currency_prices": [{"currency": "GBP", "amount_minor": 100}]},
            {**self.spec, "regional_prices": [{"country": "eg", "currency": "EGP", "amount_minor": 100}]},
            {**self.spec, "offer": {"percent_off": 20, "ends_at": None, "max_redemptions": None}},
            {
                **self.spec,
                "offer": {"percent_off": 20, "ends_at": "2027-01-01T12:00:00", "max_redemptions": None},
            },
            {**self.spec, "offer": {"percent_off": 100, "ends_at": None, "max_redemptions": 1}},
        ]
        for spec in invalid:
            with self.subTest(spec=spec), self.assertRaises(ServiceError):
                cash.validate(spec)
