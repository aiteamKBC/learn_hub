"""Combined checkout restrictions and reservation contracts after merging main."""
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch
from uuid import uuid4

from apps.commerce import packages, pricing, services, subscriptions, token_api
from apps.platform.console import packages as admin
from core.errors import ServiceError


class MergedCheckoutTests(TestCase):
    def test_company_restriction_precedes_package_reservation(self):
        request = NS(user=NS(id=uuid4()))
        body = token_api.PackageCheckoutIn(currency="GBP", success_url="/ok", cancel_url="/cancel")
        with patch.object(services, "personal_only", side_effect=ServiceError("company_account", "Personal only")), patch.object(packages, "create_package_checkout") as checkout:
            with self.assertRaises(ServiceError):
                token_api.package_checkout(request, uuid4(), body)
            checkout.assert_not_called()

    def test_pending_package_response_is_preserved(self):
        request = NS(user=NS(id=uuid4()))
        body = token_api.PackageCheckoutIn(currency="GBP", success_url="/ok", cancel_url="/cancel")
        pending = {"url": None, "pending": True}
        with patch.object(services, "personal_only") as guard, patch.object(token_api, "request_currency", return_value={"code": "GBP"}), patch.object(packages, "create_package_checkout", return_value=pending):
            self.assertEqual(token_api.package_checkout(request, uuid4(), body), pending)
            guard.assert_called_once_with(request.user)

    def test_subscription_service_retains_personal_account_guard(self):
        with patch.object(services, "personal_only", side_effect=ServiceError("company_account", "Personal only")), patch.object(pricing, "checkout_currency") as currency:
            with self.assertRaises(ServiceError):
                subscriptions.create_subscription_checkout(user=NS(id=uuid4()), plan_id=uuid4(), currency_code="GBP", success_url="/ok", cancel_url="/cancel")
            currency.assert_not_called()

    def test_personal_subscription_retains_requested_currency_validation(self):
        with patch.object(services, "personal_only") as guard, patch.object(pricing, "checkout_currency", side_effect=ServiceError("bad_currency", "Invalid currency")) as currency:
            with self.assertRaises(ServiceError) as caught:
                subscriptions.create_subscription_checkout(user=NS(id=uuid4()), plan_id=uuid4(), currency_code="ZZZ", success_url="/ok", cancel_url="/cancel")
            self.assertEqual(caught.exception.code, "bad_currency")
            guard.assert_called_once()
            currency.assert_called_once_with("ZZZ")

    def test_unavailable_package_can_still_be_deactivated_without_repricing(self):
        pkg = NS(id=uuid4(), price_tier=Mock(), pricing_mode="fixed", discount_bps=None, is_active=True, save=Mock())
        with patch.object(admin, "staff"), patch.object(admin, "get_object_or_404", return_value=pkg), patch.object(admin.CashPackage, "objects"), patch.object(admin, "_validate_courses") as validate, patch.object(pricing, "quote_package") as quote, patch.object(admin, "audit_request"):
            admin.update_package.__wrapped__(NS(), pkg.id, admin.ConsolePackagePatch(is_active=False))
            self.assertFalse(pkg.is_active)
            validate.assert_not_called()
            quote.assert_not_called()
            pkg.save.assert_called_once()
