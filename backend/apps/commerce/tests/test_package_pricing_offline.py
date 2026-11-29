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

    def test_saved_percentage_quote_recalculates_from_public_prices(self):
        from apps.commerce import packages
        pkg = SimpleNamespace(pricing_mode="percentage", discount_bps=2500, price_tier=None)
        first = packages.quote_package(pkg, self.ids, "GBP")
        self.quotes[self.a]["sale_minor"] = 600
        second = packages.quote_package(pkg, self.ids, "GBP")
        self.assertEqual((first["amount_minor"], second["amount_minor"]), (1350, 1200))
        self.assertEqual(second["savings_minor"], 400)

    def test_percentage_creation_and_patch_validation_are_mutually_exclusive(self):
        from apps.platform.console import packages as admin
        existing = SimpleNamespace(pricing_mode="percentage", discount_bps=2000)
        self.assertEqual(admin._mode_config(admin.ConsolePackagePatch(name="Renamed"), existing=existing), ("percentage", 2000))
        self.assertEqual(admin._mode_config(admin.ConsolePackagePatch(pricing_mode="fixed", gbp_minor=500), existing=existing), ("fixed", None))
        invalid = [
            {"pricing_mode": "percentage"},
            {"pricing_mode": "percentage", "discount_bps": None},
            {"pricing_mode": "percentage", "discount_bps": 2000, "gbp_minor": 500},
            {"pricing_mode": "percentage", "discount_bps": 2000, "currency_prices": {"USD": 100}},
            {"pricing_mode": "percentage", "discount_bps": 2000, "price_tier_id": uuid4()},
            {"pricing_mode": "fixed", "discount_bps": 2000, "gbp_minor": 500},
        ]
        for fields in invalid:
            with self.subTest(fields=fields), self.assertRaises(ServiceError):
                admin._mode_config(admin.ConsolePackageIn(name="Bundle", **fields))
        with self.assertRaises(ServiceError):
            admin._mode_config(admin.ConsolePackagePatch(discount_bps=None), existing=existing)
        for value in (True, 0, 10000, 12.5, "2000"):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                admin.ConsolePackageIn(name="Bundle", pricing_mode="percentage", discount_bps=value)

    def test_percentage_admin_preview_ignores_existing_fixed_tier(self):
        from apps.platform.console import packages as admin
        body = admin.PackagePreviewIn(package_id=uuid4(), course_ids=self.ids, pricing_mode="percentage", discount_bps=2500, currency="GBP", country="EG")
        with (patch.object(admin, "staff"), patch.object(admin, "_validate_courses", return_value=(self.ids, {})),
              patch.object(admin, "_validate_overrides"), patch.object(admin.CashPackage, "objects"),
              patch.object(admin, "get_object_or_404", return_value=SimpleNamespace(price_tier=Mock()))):
            result = admin.preview_package(Mock(), body)
        self.assertEqual(result["amount_minor"], 1350)
        self.assertEqual(result["country"], "EG")

    def test_percentage_create_has_no_tier_and_does_not_write_fixed_prices(self):
        from apps.platform.console import packages as admin
        body = admin.ConsolePackageIn(name="Bundle", course_ids=self.ids, pricing_mode="percentage", discount_bps=2500)
        with (patch.object(admin, "staff"), patch.object(admin, "_validate_courses", return_value=(self.ids, {})),
              patch.object(admin, "_unique_slug", return_value="bundle"), patch.object(admin, "_set_courses"),
              patch.object(admin, "audit_request"), patch.object(admin.CashPackage, "objects") as manager,
              patch.object(admin, "_fixed_price") as fixed):
            admin.create_package.__wrapped__(Mock(), body)
        self.assertEqual(manager.create.call_args.kwargs["pricing_mode"], "percentage")
        self.assertEqual(manager.create.call_args.kwargs["discount_bps"], 2500)
        self.assertIsNone(manager.create.call_args.kwargs["price_tier"])
        fixed.assert_not_called()

    def test_checkout_reserves_percentage_quote_and_locks_only_package(self):
        from contextlib import nullcontext

        from apps.commerce import package_checkout, packages
        from apps.platform.console import packages as admin
        pkg = SimpleNamespace(id=uuid4(), name="Bundle", price_tier=None, pricing_mode="percentage",
                              discount_bps=2500, starts_at=None, ends_at=None)
        with (patch.object(pricing, "checkout_currency"), patch.object(pricing, "checkout_amount", side_effect=lambda amount, *a, **k: amount),
              patch.object(packages, "tenant_context", return_value=nullcontext()),
              patch.object(package_checkout, "lock_checkout"), patch.object(package_checkout, "existing_checkout", return_value=None),
              patch.object(packages.CashPackage, "objects") as manager, patch.object(packages.CashPackageCourse, "objects") as links,
              patch.object(admin, "_eligible") as eligible, patch.object(packages, "owned_course_ids", return_value=set()),
              patch.object(package_finance, "prepare_order", return_value=SimpleNamespace(id=uuid4())) as prepare,
              patch.object(package_checkout, "reserve", return_value={"pending": True, "url": None}) as reserve):
            manager.select_for_update.return_value.select_related.return_value.filter.return_value.first.return_value = pkg
            links.filter.return_value.values_list.return_value = self.ids
            eligible.return_value.filter.return_value.count.return_value = 2
            packages.create_package_checkout.__wrapped__(user=SimpleNamespace(id=uuid4(), email="buyer@example.test"),
                package_id=pkg.id, currency_code="GBP", success_url="/success", cancel_url="/cancel")
        manager.select_for_update.assert_called_once_with(of=("self",))
        self.assertEqual(prepare.call_args.kwargs["amount"], 1350)
        self.assertEqual(prepare.call_args.kwargs["quotes"][self.a]["list_minor"], 800)
        self.assertEqual(reserve.call_args.kwargs["request"]["line_items"][0]["price_data"]["unit_amount"], 1350)


    def test_mode_switches_and_fixed_edits_preserve_old_price_storage(self):
        from apps.platform.console import packages as admin
        for start, changes, expected_mode in (
            ("fixed", {"pricing_mode": "percentage", "discount_bps": 2500}, "percentage"),
            ("percentage", {"pricing_mode": "fixed", "gbp_minor": 1200}, "fixed"),
            ("fixed", {"gbp_minor": 1200}, "fixed"),
        ):
            old_tier = Mock(gbp_minor=1000) if start == "fixed" else None
            pkg = SimpleNamespace(id=uuid4(), price_tier=old_tier, pricing_mode=start,
                                  discount_bps=2500 if start == "percentage" else None, save=Mock())
            new_tier = Mock(gbp_minor=1200)
            with (self.subTest(start=start, changes=changes), patch.object(admin, "staff"),
                  patch.object(admin, "get_object_or_404", return_value=pkg), patch.object(admin.CashPackage, "objects") as manager,
                  patch.object(admin.CashPackageCourse, "objects") as links, patch.object(admin, "_fixed_price", return_value=new_tier) as fixed,
                  patch.object(admin, "_validate_courses", return_value=(set(self.ids), {})) as validate,
                  patch.object(admin, "_set_courses") as membership, patch.object(admin, "audit_request")):
                links.filter.return_value.values_list.return_value = self.ids
                admin.update_package.__wrapped__(Mock(), pkg.id, admin.ConsolePackagePatch(**changes))
            validate.assert_called_once_with(self.ids)
            self.assertEqual(pkg.pricing_mode, expected_mode)
            manager.select_for_update.assert_called_once_with(of=("self",))
            membership.assert_not_called()
            if expected_mode == "percentage":
                self.assertIsNone(pkg.price_tier)
                fixed.assert_not_called()
            else:
                self.assertIsNone(pkg.discount_bps)
                self.assertIs(pkg.price_tier, new_tier)
                self.assertIs(fixed.call_args.kwargs["source"], old_tier)
            if old_tier:
                old_tier.save.assert_not_called()
                old_tier.delete.assert_not_called()

    def test_public_cards_details_and_admin_rows_share_percentage_amount(self):
        from apps.catalog.models import Section
        from apps.commerce import packages
        from apps.platform.console import packages as admin
        pkg = SimpleNamespace(id=uuid4(), name="Bundle", slug="bundle", description="Description", is_active=True,
            price_tier=None, price_tier_id=None, pricing_mode="percentage", discount_bps=2500, starts_at=None, ends_at=None)
        courses = [SimpleNamespace(course_id=cid, course=SimpleNamespace(id=cid, title="Course", slug=str(cid),
            description="Course", thumbnail_url="", category=None, created_by=SimpleNamespace(full_name="Teacher"),
            level="beginner", lecture_count=1, total_duration_sec=60, access_days=None, live_version_id=uuid4())) for cid in self.ids]
        with (patch.object(packages.CashPackage, "objects") as manager, patch.object(packages.CashPackageCourse, "objects") as links,
              patch.object(admin, "_eligible") as eligible, patch.object(packages, "owned_course_ids", return_value=set()),
              patch.object(Section, "objects") as sections):
            manager.filter.return_value.select_related.return_value = [pkg]
            links.filter.return_value.select_related.return_value = courses
            eligible.return_value.filter.return_value.count.return_value = 2
            sections.filter.return_value.prefetch_related.return_value.order_by.return_value = []
            public = packages.list_active_packages("GBP")[0]
            editor = admin._row(pkg)
        self.assertEqual(public["amount_minor"], 1350)
        self.assertEqual(public["savings_minor"], 450)
        self.assertEqual(public["courses"][0]["list_minor"], 800)
        self.assertEqual(editor["price_gbp_minor"], public["amount_minor"])
        self.assertEqual(editor["currency_prices"], {})


class PackageModeSchemaTests(SimpleTestCase):
    def test_migration_state_matches_model_without_executing_migrations(self):
        from django.db.migrations.loader import MigrationLoader

        from apps.commerce.models import CashPackage
        loader = MigrationLoader(None, ignore_no_migrations=True)
        migration = loader.get_migration("commerce", "0015_cash_package_pricing_modes")
        self.assertEqual(migration.dependencies, [("commerce", "0014_course_price_templates")])
        self.assertEqual([type(op).__name__ for op in migration.operations], ["AddField", "AddField", "AlterField", "AddConstraint"])
        state = loader.project_state(("commerce", "0015_cash_package_pricing_modes"))
        historical = state.apps.get_model("commerce", "CashPackage")
        for name in ("pricing_mode", "discount_bps", "price_tier"):
            self.assertEqual(historical._meta.get_field(name).deconstruct(), CashPackage._meta.get_field(name).deconstruct())
        self.assertEqual(historical._meta.constraints, CashPackage._meta.constraints)
        self.assertEqual(CashPackage().pricing_mode, "fixed")
        self.assertIsNone(CashPackage().discount_bps)

    def test_postgres_constraint_and_nullable_join_sql_compile_offline(self):
        from django.db.backends.postgresql.base import DatabaseWrapper

        from apps.commerce.models import CashPackage
        connection = DatabaseWrapper({"NAME": "offline", "TIME_ZONE": None}, alias="offline")
        with (patch.object(connection, "ensure_connection", side_effect=AssertionError("No database access")),
              patch.object(connection, "get_autocommit", return_value=False)):
            query = CashPackage.objects.select_related("price_tier").select_for_update(of=("self",)).query
            sql, _ = query.get_compiler(connection=connection).as_sql()
            constraint_sql = CashPackage._meta.constraints[0]._get_check_sql(CashPackage, connection.schema_editor())
        self.assertIn('LEFT OUTER JOIN', sql)
        self.assertIn('FOR UPDATE OF', sql)
        self.assertNotIn('price_tiers', sql.split('FOR UPDATE OF')[1])
        self.assertIn('"discount_bps" IS NOT NULL', constraint_sql)
        self.assertIn('"discount_bps" >= 1', constraint_sql)
        self.assertIn('"discount_bps" <= 9999', constraint_sql)
