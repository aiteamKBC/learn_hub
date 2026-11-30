"""Focused regressions; the runner forbids database and network access."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import MagicMock, Mock, patch
from uuid import uuid4

from django.db.models import Q
from django.http import Http404

from apps.catalog import api as catalog
from apps.catalog.models import Course
from apps.commerce.models import CoursePrice, Plan
from apps.commerce.services import plan_covers
from apps.learning import api as learning
from apps.learning import certificate_pdf


class PersonalCatalogueTests(TestCase):
    def test_personal_availability_includes_free_and_paid_without_corporate_switches(self):
        with patch.object(CoursePrice.objects, "filter") as query:
            catalog._personal_delivery()
        self.assertEqual(query.call_args.args, (Q(is_free=True) | Q(tier__isnull=False),))
        # No CorporateOffering subquery can exclude free courses or company-switched-off courses.
        self.assertEqual(query.call_args.kwargs, {})

    def test_cards_share_personal_availability_and_preserve_quotes(self):
        course = Course(id=uuid4(), title="Personal", slug="personal")
        quote = {"free": True, "list_minor": 0, "sale_minor": None}
        available = Mock()
        available.filter.return_value.values_list.return_value = [course.id]
        with patch.object(catalog, "_personal_delivery", return_value=available):
            card = catalog._cards([course], {"code": "GBP", "exponent": 2}, {course.id: quote})[0]
        self.assertEqual(card["delivery"], ["recorded"])
        self.assertEqual(card["price"], {"currency": "GBP", "exponent": 2, **quote})
        available.filter.return_value.values_list.return_value = []
        with patch.object(catalog, "_personal_delivery", return_value=available):
            self.assertEqual(catalog._cards([course], {"code": "GBP", "exponent": 2}, {})[0]["delivery"], [])

    def test_company_live_inventory_never_enters_personal_tabs(self):
        for delivery in ("live", "both"):
            with self.subTest(delivery=delivery):
                qs = MagicMock()
                qs.select_related.return_value.prefetch_related.return_value = qs
                qs.none.return_value = qs
                qs.__getitem__.return_value = []
                qs.order_by.return_value = qs
                with (
                    patch.object(catalog, "_public", return_value=qs),
                    patch.object(catalog, "_instructor_names"),
                    patch.object(catalog, "request_currency", return_value={"code": "GBP", "exponent": 2}),
                    patch.object(catalog, "_personal_delivery") as prices,
                ):
                    catalog.list_courses.__wrapped__(NS(), catalog.CourseFilters(delivery=delivery))
                qs.none.assert_called_once()
                prices.assert_not_called()

    def test_expired_plan_does_not_advertise_enrolment(self):
        with patch("apps.commerce.models.Subscription.objects.filter") as query:
            query.return_value.select_related.return_value.order_by.return_value.first.return_value = None
            self.assertFalse(catalog._plan_covers(NS(id=uuid4()), NS()))
        kwargs = query.call_args.kwargs
        self.assertIn("current_period_end__gt", kwargs)
        self.assertEqual(kwargs["plan__kind"], "unlimited_b2c")
        self.assertEqual(kwargs["status__in"], ["trialing", "active"])
        self.assertTrue(kwargs["org__isnull"])

    def test_canonical_subscription_eligibility_not_just_flag(self):
        course = Course(status="published", live_version_id=uuid4(), in_subscription=True)
        plan = Plan(audience="personal", kind="unlimited_b2c")
        self.assertTrue(plan_covers(plan, course))
        for key, value in (
            ("in_subscription", False),
            ("owner_org_id", uuid4()),
            ("deleted_at", datetime.now(UTC)),
            ("status", "draft"),
            ("live_version_id", None),
        ):
            with self.subTest(key=key):
                old = getattr(course, key)
                setattr(course, key, value)
                self.assertFalse(plan_covers(plan, course))
                setattr(course, key, old)
        plan.kind = "standard"
        self.assertFalse(plan_covers(plan, course))


class CertificatePreviewTests(TestCase):
    def test_preview_uses_owned_enrolment_and_current_template_without_issuance(self):
        course = NS(title="Real course", cpd_hours=None)
        enrollment = NS(course=course)
        request = NS(user=NS(id=uuid4(), full_name="Real learner"))
        template = NS(name="Configured template")
        with (
            patch.object(learning, "_mine", return_value=enrollment) as mine,
            patch("apps.catalog.certificates.template_for", return_value=template),
            patch.object(learning.CourseInstructor.objects, "filter") as instructors,
            patch.object(certificate_pdf, "render", return_value=b"%PDF") as render,
            patch.object(learning.services, "issue_certificate") as issue,
        ):
            instructors.return_value.values_list.return_value = ["Real instructor"]
            response = learning.certificate_preview(request, "owned-id")
        mine.assert_called_once_with(request, "owned-id")
        sample = render.call_args.args[0]
        self.assertEqual(sample.course_title, "Real course")
        self.assertEqual(sample.recipient_name, "Real learner")
        self.assertIsNone(sample.issued_at)
        self.assertEqual(sample.verification_code, "")
        self.assertIs(render.call_args.args[1], template)
        self.assertTrue(render.call_args.kwargs["preview"])
        issue.assert_not_called()
        self.assertEqual(response["Cache-Control"], "private, no-store")
        self.assertEqual(response["X-Frame-Options"], "SAMEORIGIN")

    def test_other_users_enrolments_cannot_be_previewed(self):
        with (
            patch.object(learning, "_mine", side_effect=Http404),
            patch.object(certificate_pdf, "render") as render,
        ):
            with self.assertRaises(Http404):
                learning.certificate_preview(NS(user=NS(id=uuid4())), "someone-elses")
            render.assert_not_called()

    def test_preview_renderer_keeps_template_but_has_no_issue_date_or_verification(self):
        sample = NS(
            verification_code="",
            recipient_name="Learner",
            course_title="Course",
            issued_at=None,
            cpd_hours=None,
            instructor_names="",
        )
        template = NS(
            layout={"style": "modern", "heading": "Configured award"},
            signatory_name="Trainer",
            signatory_title="Tutor",
            signature_image_url="",
            show_qr_code=True,
        )
        with (
            patch("apps.platform.services.get_setting", return_value="Configured brand"),
            patch.object(certificate_pdf.canvas, "Canvas") as canvas,
            patch.object(certificate_pdf, "_border") as border,
            patch.object(certificate_pdf, "_fit", return_value=20),
            patch.object(certificate_pdf, "_signature_image", return_value=None),
            patch.object(certificate_pdf.qr, "QrCodeWidget") as qr,
        ):
            certificate_pdf.render(sample, template, preview=True)
        texts = [str(call.args[-1]) for call in canvas.return_value.drawCentredString.call_args_list]
        self.assertIn("Configured award", texts)
        self.assertIn("CONFIGURED BRAND", texts)
        self.assertIn("PREVIEW - NOT ISSUED", texts)
        self.assertIn("Preview only - not issued", texts)
        self.assertFalse(any(text.startswith("Issued ") for text in texts))
        self.assertEqual(border.call_args.args[1], "modern")
        qr.assert_not_called()

    def test_issued_renderer_still_has_date_and_verification(self):
        cert = NS(
            verification_code="REAL-CODE",
            recipient_name="Learner",
            course_title="Course",
            issued_at=datetime(2026, 11, 30, tzinfo=UTC),
            cpd_hours=3,
            instructor_names="Tutor",
            expires_at=datetime.now(UTC) + timedelta(days=30),
        )
        with (
            patch("apps.platform.services.get_setting", return_value="Brand"),
            patch.object(certificate_pdf.canvas, "Canvas") as canvas,
            patch.object(certificate_pdf, "_fit", return_value=20),
            patch.object(certificate_pdf.renderPDF, "draw") as draw,
        ):
            certificate_pdf.render(cert)
        texts = [str(call.args[-1]) for call in canvas.return_value.drawCentredString.call_args_list]
        self.assertTrue(any("Issued 30 November 2026" in text for text in texts))
        self.assertNotIn("PREVIEW - NOT ISSUED", texts)
        draw.assert_called_once()
        self.assertEqual(canvas.return_value.drawRightString.call_args.args[-1], "Verify: REAL-CODE")


class SubscriptionPlanDisplayTests(TestCase):
    def test_only_unlimited_personal_plans_with_real_currency_precision_are_listed(self):
        from apps.commerce import subscriptions

        plan = NS(
            id=uuid4(),
            code="yearly",
            name="Published plan",
            interval="year",
            trial_days=0,
            description="Real description",
        )
        price = NS(
            amount_minor=1234, currency_id="KWD", currency=NS(exponent=3), stripe_price_id="configured"
        )
        with (
            patch.object(subscriptions.Plan.objects, "filter") as plans,
            patch.object(subscriptions.PlanPrice.objects, "filter") as prices,
        ):
            plans.return_value.order_by.return_value = [plan]
            prices.return_value.select_related.return_value.first.return_value = price
            result = subscriptions.list_unlimited_plans("KWD")
        plans.assert_called_once_with(kind="unlimited_b2c", audience="personal", is_active=True)
        self.assertEqual(result[0]["amount_minor"], 1234)
        self.assertEqual(result[0]["currency"], "KWD")
        self.assertEqual(result[0]["exponent"], 3)

    def test_missing_plan_prices_remain_an_empty_list(self):
        from apps.commerce import subscriptions

        with (
            patch.object(subscriptions.Plan.objects, "filter") as plans,
            patch.object(subscriptions.PlanPrice.objects, "filter") as prices,
        ):
            plans.return_value.order_by.return_value = [NS()]
            prices.return_value.select_related.return_value.first.return_value = None
            self.assertEqual(subscriptions.list_unlimited_plans("GBP"), [])
