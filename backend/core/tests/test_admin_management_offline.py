"""Admin management regressions with database/network access disabled by the runner."""

from datetime import UTC, datetime
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import MagicMock, patch
from uuid import uuid4

from django.core.exceptions import PermissionDenied

from apps.catalog import services as catalog
from apps.catalog.models import Course
from apps.commerce.models import Plan
from apps.commerce.services import plan_covers
from apps.platform.console import courses, dashboard, pricing, report_data, reports, sales
from core.errors import ServiceError


class CourseManagementTests(TestCase):
    def test_ownership_is_not_inferred_from_title(self):
        for tab, owner in (("platform", "platform"), ("company", "platform"),
                           ("organization", "organization"), ("instructor", "instructor")):
            with self.subTest(tab=tab):
                where = str(courses._filtered(tab, "", None, "").query.where)
                self.assertIn(f"'{owner}'", where)
                self.assertNotIn("title", where)

    def test_deleted_and_archived_filters_are_distinct(self):
        deleted = str(courses._filtered("platform", "deleted", None, "").query.where)
        archived = str(courses._filtered("platform", "archived", None, "").query.where)
        self.assertIn("deleted_at", deleted)
        self.assertIn("False", deleted)
        self.assertIn("'archived'", archived)
        self.assertIn("True", archived)

    def test_subscription_configuration_is_not_effective_eligibility(self):
        plan = Plan(audience="personal", kind="unlimited_b2c")
        course = Course(ownership="platform", status="published", in_subscription=True,
                        live_version_id=uuid4(), owner_org_id=None)
        self.assertTrue(plan_covers(plan, course))
        for field, value in (("owner_org_id", uuid4()), ("deleted_at", datetime.now(UTC)),
                             ("status", "draft"), ("status", "archived"),
                             ("status", "unlisted"), ("live_version_id", None),
                             ("in_subscription", False)):
            previous = getattr(course, field)
            setattr(course, field, value)
            self.assertFalse(plan_covers(plan, course), field)
            setattr(course, field, previous)

    def test_actions_delegate_to_existing_rights_preserving_services(self):
        course = NS(id=uuid4(), deleted_at=None)
        for action, service in (("publish", "staff_publish"), ("relist", "staff_publish"),
                                ("unpublish", "staff_unpublish"), ("archive", "staff_archive"),
                                ("delete", "staff_delete")):
            with self.subTest(action=action), patch.object(catalog, service) as operation, patch.object(courses, "audit_request"):
                courses._apply.__wrapped__(NS(), course, action, "Reason")
                self.assertEqual(operation.call_args.kwargs["course"], course)
                if action == "unpublish":
                    self.assertEqual(operation.call_args.kwargs["reason"], "Reason")

    def test_deleted_course_actions_fail_before_mutation(self):
        for action in ("publish", "relist", "unpublish", "archive", "delete", "duplicate", "category"):
            with self.subTest(action=action), self.assertRaises(ServiceError):
                courses._apply.__wrapped__(NS(), NS(deleted_at=datetime.now(UTC)), action)

    def test_publish_requires_approved_live_content(self):
        course = NS(pk=uuid4(), title="Draft", live_version_id=None)
        with patch.object(Course.objects, "select_for_update") as lock:
            lock.return_value.get.return_value = course
            with self.assertRaises(ServiceError):
                catalog.staff_publish.__wrapped__(course=course)

    def test_delete_rejects_existing_learner_rights(self):
        from apps.learning.models import Enrollment

        course = NS(pk=uuid4(), title="Owned course", save=MagicMock())
        with patch.object(Course.objects, "select_for_update") as lock, patch.object(Enrollment.objects, "filter") as enrolments:
            lock.return_value.get.return_value = course
            enrolments.return_value.exclude.return_value.exists.return_value = True
            with self.assertRaises(ServiceError):
                catalog.staff_delete.__wrapped__(course=course)
            course.save.assert_not_called()

    def test_bulk_reports_missing_ids_and_deduplicates(self):
        found, missing = uuid4(), uuid4()
        course = NS(id=found, title="Found")
        with patch.object(courses, "staff"), patch.object(Course.objects, "filter") as manager, patch.object(courses, "_apply") as apply:
            manager.return_value.select_related.return_value.order_by.return_value = [course]
            result = courses.bulk(NS(), courses.ConsoleBulkIn(ids=[found, found, missing], action="archive"))
        self.assertEqual(result["done"], 1)
        self.assertEqual(result["failed"][0]["id"], missing)
        apply.assert_called_once()

    def test_duplicate_uses_existing_copy_and_copies_price(self):
        course, copy = NS(id=uuid4(), deleted_at=None), NS(id=uuid4())
        with patch.object(catalog, "duplicate", return_value=copy), patch.object(courses, "_copy_price") as price, patch.object(courses, "audit_request"):
            self.assertEqual(courses._apply.__wrapped__(NS(), course, "duplicate"), copy.id)
            price.assert_called_once_with(course, copy)

    def test_new_reads_enforce_staff_before_queries(self):
        for module, function, args in ((dashboard, dashboard.management, ()),
                                      (pricing, pricing.course_price_detail, (uuid4(),))):
            with patch.object(module, "staff", side_effect=PermissionDenied), self.assertRaises(PermissionDenied):
                function(NS(), *args)


class DashboardReconciliationTests(TestCase):
    def test_course_filter_is_shared_by_allocations_and_learning(self):
        course_id = uuid4()
        filters = reports.Filters("30d", None, None, None, None, course=course_id)
        self.assertTrue(filters.filtered)
        self.assertEqual(filters.courses("course__").children, [("course__id", course_id)])

    def test_sales_uses_reporting_receipts_without_double_refunds(self):
        financial = dict(gbp=900, order_gbp=600, orders=2, purchasers=1, subscription_gbp=200,
                         refunds=100, gross=700, discounts=100, exponents={}, daily=[], notices=[],
                         by_product={"order": 600, "subscription": 200, "instalment": 100})
        items = MagicMock()
        items.values.return_value.annotate.return_value.order_by.return_value.__getitem__.return_value = []
        with patch.object(sales, "staff"), patch.object(report_data, "financials", return_value=financial) as project, patch.object(reports, "_items", return_value=items):
            result = sales.sales_overview(NS(), customer_type="personal")
        self.assertEqual(result["kpis"]["net_collected"]["value"], 800)
        self.assertEqual(result["kpis"]["gross_list_value"]["value"], 700)
        self.assertEqual(result["kpis"]["purchasers"]["value"], 1)
        self.assertEqual(sum(row["value"] for row in result["by_type"]), 900)
        self.assertEqual(project.call_args_list[0].args[0].scope, "personal")
