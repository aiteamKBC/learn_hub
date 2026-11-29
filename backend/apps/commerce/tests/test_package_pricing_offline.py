"""Offline contract tests for package quotes and price reservation safeguards."""
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4

from django.test import SimpleTestCase
from pydantic import ValidationError

from apps.commerce import package_finance, pricing
from apps.commerce.models import CoursePrice
from apps.commerce.token_api import PackageCheckoutIn
from apps.platform.console.packages import ConsolePackageIn
from core.errors import ServiceError


class PackagePricingTests(SimpleTestCase):
    def setUp(self):
        self.a, self.b = uuid4(), uuid4()
        self.ids = [self.a, self.b]
        self.currency = SimpleNamespace(code="GBP", exponent=2, rounding="natural", stripe_supported=True)
        self.quotes = {self.a: {"free": False, "list_minor": 1000, "sale_minor": 800},
                       self.b: {"free": False, "list_minor": 1000, "sale_minor": None}}
        currencies = self.enterContext(patch.object(pricing.Currency, "objects"))
        currencies.filter.return_value.first.return_value = self.currency
        self.course_quote = self.enterContext(patch.object(pricing, "quote", return_value=self.quotes))
        prices = self.enterContext(patch.object(CoursePrice, "objects"))
        prices.filter.return_value.values_list.return_value = [(self.a, 1000), (self.b, 1000)]
        self.enterContext(patch.object(pricing, "checkout_amount"))
        self.enterContext(patch.object(pricing, "latest_rate", return_value=Decimal("1.5")))

    def test_fixed_savings_use_public_sale_and_same_region(self):
        result = pricing.quote_package(self.ids, "GBP", gbp_minor=1200, country="EG")
        self.assertEqual((result["full_minor"], result["savings_minor"], result["savings_bps"]), (1800, 600, 3333))
        self.assertEqual(self.course_quote.call_args.kwargs["country"], "EG")
        self.assertEqual(sum(result["allocation"].values()), 1200)
        self.assertTrue(result["available"])

    def test_comparison_without_entered_price(self):
        result = pricing.quote_package(self.ids, "GBP", comparison_only=True)
        self.assertEqual(result["full_minor"], 1800)
        self.assertIsNone(result["amount_minor"])
        self.assertIsNone(result["savings_minor"])

    def test_no_savings_is_not_advertised(self):
        result = pricing.quote_package(self.ids, "GBP", gbp_minor=2000)
        self.assertEqual(result["savings_minor"], 0)
        self.assertFalse(result["available"])
        self.assertIn("No savings", result["warning"])

    def test_existing_allocation_caps_are_preserved(self):
        result = pricing.quote_package(self.ids, "GBP", gbp_minor=1700)
        self.assertEqual(result["savings_minor"], 100)
        self.assertFalse(result["available"])
        self.assertIn("allocation limits", result["warning"])

    def test_currency_override_and_explicit_reset(self):
        tier = Mock(gbp_minor=600)
        tier.amounts.filter.return_value.first.return_value = SimpleNamespace(is_locked=True, amount_minor=750)
        self.assertEqual(pricing.quote_package(self.ids, "USD", tier=tier)["amount_minor"], 750)
        self.assertEqual(pricing.quote_package(self.ids, "USD", tier=tier, overrides={"USD": 700})["amount_minor"], 700)
        with patch.object(pricing, "converted_minor", return_value=900) as convert:
            self.assertEqual(pricing.quote_package(self.ids, "USD", tier=tier, overrides={"USD": None})["amount_minor"], 900)
        convert.assert_called_once_with(600, "USD", 2, Decimal("1.5"), "natural")

    def test_percentage_uses_current_currency_total_and_rounds_up(self):
        self.quotes[self.a]["sale_minor"] = 801
        result = pricing.quote_package(self.ids, "JPY", mode="percentage", discount_bps=2500)
        self.assertEqual(result["amount_minor"], 1351)
        self.assertEqual(result["savings_minor"], 450)
        self.assertLessEqual(result["savings_bps"], 2500)

    def test_percentage_cannot_stack_fixed_override(self):
        with self.assertRaises(ServiceError):
            pricing.quote_package(self.ids, "GBP", mode="percentage", discount_bps=2500, overrides={"USD": 50})
        for value in (True, 0, 10000, -1):
            with self.subTest(value=value), self.assertRaises(ServiceError):
                pricing.quote_package(self.ids, "GBP", mode="percentage", discount_bps=value)

    def test_missing_individual_price_is_rejected(self):
        del self.quotes[self.a]
        with self.assertRaises(ServiceError):
            pricing.quote_package(self.ids, "GBP", gbp_minor=500)

    def test_client_cannot_submit_checkout_prices_or_discounts(self):
        valid = {"success_url": "/success", "cancel_url": "/cancel", "currency": "GBP"}
        PackageCheckoutIn.model_validate(valid)
        for extra in ({"amount_minor": 1}, {"coupon": "FREE"}, {"discount_bps": 9999}):
            with self.subTest(extra=extra), self.assertRaises(ValidationError):
                PackageCheckoutIn.model_validate({**valid, **extra})

    def test_direct_create_needs_no_tier_and_rejects_boolean_price(self):
        body = ConsolePackageIn(name="Bundle", gbp_minor=500, course_ids=self.ids)
        self.assertIsNone(body.price_tier_id)
        with self.assertRaises(ValidationError):
            ConsolePackageIn(name="Bundle", gbp_minor=True)

    def test_reservation_uses_frozen_weights_and_region(self):
        items = [SimpleNamespace(course_id=cid) for cid in self.ids]
        order = Mock(id=uuid4())
        order.items.all.return_value = items
        with (patch.object(package_finance.Currency, "objects") as currencies,
              patch.object(package_finance.services, "_build_pending_order", return_value=order) as build,
              patch.object(package_finance.PriceSnapshot, "objects") as snapshots,
              patch.object(package_finance.OrderItem, "objects"),
              patch.object(pricing, "latest_rate", return_value=Decimal(1)),
              patch.object(CoursePrice, "objects") as prices):
            currencies.get.return_value = self.currency
            package_finance.prepare_order.__wrapped__(user=Mock(), course_ids=self.ids, currency_code="GBP",
                amount=1201, quotes={cid: {"list_minor": 1000} for cid in self.ids},
                country="EG", gbp_weights={self.a: 1000, self.b: 1000})
        prices.filter.assert_not_called()
        self.assertEqual(build.call_args.kwargs["priced"]["country"], "EG")
        self.assertEqual(sum(item.gbp_gross_minor for item in items), 1201)
        self.assertEqual(len(snapshots.bulk_create.call_args.args[0]), 2)

    def test_percentage_minor_units_for_zero_and_three_decimal_currencies(self):
        for code, exponent in (("JPY", 0), ("KWD", 3)):
            self.currency.exponent = exponent
            with self.subTest(code=code):
                result = pricing.quote_package(self.ids, code, mode="percentage", discount_bps=3333)
                self.assertEqual(result["exponent"], exponent)
                self.assertEqual(result["amount_minor"], 1201)
                self.assertEqual(sum(result["allocation"].values()), 1201)

    def test_retained_membership_snapshot_is_not_rewritten(self):
        from apps.platform.console import packages as admin
        pkg = admin.CashPackage()
        retained = SimpleNamespace(course_id=self.a, snapshot_gbp_minor=100)
        with patch.object(admin.CashPackageCourse, "objects") as links:
            links.filter.return_value.__iter__.return_value = iter([retained])
            admin._set_courses(pkg, {self.a, self.b}, {self.a: 999, self.b: 600})
        self.assertEqual(retained.snapshot_gbp_minor, 100)
        links.bulk_update.assert_not_called()
        created = links.bulk_create.call_args.args[0]
        self.assertEqual([(row.course_id, row.snapshot_gbp_minor) for row in created], [(self.b, 600)])

    def test_preview_requires_staff_before_reading_prices(self):
        from apps.platform.console import packages as admin
        body = admin.PackagePreviewIn(course_ids=self.ids)
        with (patch.object(admin, "staff", side_effect=ServiceError("forbidden", "Staff only")),
              patch.object(admin, "_validate_courses") as courses):
            with self.assertRaises(ServiceError):
                admin.preview_package(Mock(), body)
        courses.assert_not_called()
