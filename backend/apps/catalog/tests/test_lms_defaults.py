"""Source suggestions stay private and do not erase reviewed values or teaching decisions."""

from copy import deepcopy

from apps.catalog import lms_course_setup, lms_defaults, lms_registry, lms_review
from apps.catalog.models import CourseInstructor
from apps.commerce.models import CoursePrice
from apps.identity.models import InstructorProfile, User
from core.errors import ServiceError
from core.tests.base import SchemaTransactionTestCase

from . import test_lms_cash_pricing as cash_tests
from . import test_lms_review as review_tests


class SourceDefaultTests(SchemaTransactionTestCase):
    source = review_tests.LmsReviewTests.source
    save = review_tests.LmsReviewTests.save

    def setUp(self):
        review_tests.LmsReviewTests.setUp(self)
        self.teacher = User.objects.create_user(
            "source-teacher@example.test",
            "x",
            full_name="Ray Mead",
            avatar_url="https://example.test/teacher.png",
        )
        self.coach = User.objects.create_user("source-coach@example.test", "x", full_name="Source Coach")
        for person in (self.teacher, self.coach):
            InstructorProfile.objects.create(user=person, status="approved")
        self.row.source_metadata.update(
            tutor_name="Dr. Ray Mead",
            coach_name="Source Coach",
            programme_level="6",
            presentation_details={
                "learner_benefit": "Learn the method",
                "background": "<p>Authored source overview</p>",
                "learning_outcomes": ["Plan the work", "Review the result"],
            },
        )
        self.row.save(update_fields=["source_metadata"])

    def test_source_defaults_fill_an_unreviewed_draft_without_publishing_or_creating_links(self):
        before = deepcopy(self.row.mapping_info)
        state = lms_review.workspace(self.row)
        p = state["data"]["presentation"]
        self.assertEqual(p["tutor_id"], str(self.teacher.pk))
        self.assertEqual(p["caption"], "Learn the method")
        self.assertEqual(p["setup"]["outcomes"], ["Plan the work", "Review the result"])
        self.assertEqual(p["setup"]["team"][0]["user_id"], str(self.coach.pk))
        self.assertTrue(p["setup"]["coach_included"])
        self.assertEqual(p["setup"]["level"], "all")  # Qualification level is not guessed as difficulty.
        self.row.refresh_from_db()
        self.assertEqual(self.row.mapping_info, before)
        self.assertFalse(self.row.is_public)
        self.assertFalse(CourseInstructor.objects.filter(course=self.row.course).exists())
        self.assertFalse(CoursePrice.objects.filter(course=self.row.course).exists())

    def test_saved_edits_survive_source_changes_and_source_missing_fields_are_not_invented(self):
        p = lms_review.workspace(self.row)["data"]["presentation"]
        p["caption"] = "My reviewed caption"
        self.save(presentation=p)
        self.row.source_metadata["presentation_details"]["learner_benefit"] = "Changed source caption"
        self.row.save(update_fields=["source_metadata"])
        self.assertEqual(
            lms_review.workspace(self.row)["data"]["presentation"]["caption"], "My reviewed caption"
        )
        self.row.source_metadata = {"title": "Source title"}
        proposal = lms_defaults.proposals(
            self.row, lms_review.current_data(self.row, self.payload, []), self.payload
        )
        self.assertIn("setup.outcomes", proposal["missing"])
        self.assertNotIn("cash_price", proposal["fields"])
        self.assertEqual(proposal["staff"], [])

    def test_ambiguous_names_are_never_assigned_to_the_first_account(self):
        person = User.objects.create_user("same-name@example.test", "x", full_name="Dr Ray Mead")
        InstructorProfile.objects.create(user=person, status="approved")
        result = lms_defaults.proposals(
            self.row, lms_review.current_data(self.row, self.payload, []), self.payload
        )
        self.assertNotIn("tutor_id", result["fields"])
        self.assertIsNone(next(p for p in result["staff"] if p["role"] == "instructor")["matched_user_id"])

    def test_unlinked_source_coach_requires_review_and_source_price_is_only_a_draft(self):
        from apps.commerce.models import Currency

        Currency.objects.get_or_create(code="GBP", defaults={"name": "Pound", "exponent": 2})
        self.row.source_metadata.update(
            coach_name="Not Yet Linked", is_for_sale=True, currency="GBP", price="49.99"
        )
        self.row.save(update_fields=["source_metadata"])
        data = lms_review.workspace(self.row)["data"]
        self.assertEqual(data["cash_price"], "manual")
        self.assertEqual(data["pricing"]["amount_minor"], 4999)
        self.assertTrue(data["presentation"]["setup"]["coach_included"])
        self.assertEqual(data["presentation"]["setup"]["team"], [])
        self.assertIn("course_coach_required", lms_course_setup.publication_issues(data["presentation"]))
        self.assertFalse(CoursePrice.objects.filter(course=self.row.course).exists())

    def test_sync_does_not_replace_a_published_presentation(self):
        self.row.published_revision = self.row.latest_revision
        self.row.title = "Published reviewed title"
        self.row.source_title = "New source title"
        self.row.save()
        lms_registry.initial_mapping(
            self.row, actor=self.staff, products=[], programmes=[], categories=[], origins={}
        )
        self.assertEqual(self.row.title, "Published reviewed title")

    def test_source_staff_email_links_an_approved_profile_when_display_names_differ(self):
        self.row.source_metadata.update(coach_name="Source Coach Alias", coach_email=self.coach.email)
        data = lms_review.workspace(self.row)["data"]
        self.assertEqual(data["presentation"]["setup"]["team"][0]["user_id"], str(self.coach.pk))

    def test_defaults_endpoint_is_staff_only_and_reports_real_programme_level(self):
        url = f"/api/v1/console/lms-sources/{self.row.pk}/review/defaults"
        self.client.force_login(self.learner)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.staff)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["programme_level"], "6")
        self.assertNotIn("components", response.json()["data"])
        self.assertNotIn("bundles", response.json()["data"])


class CoachingPriceTests(SchemaTransactionTestCase):
    source = cash_tests.LmsCashPricingTests.source
    save = cash_tests.LmsCashPricingTests.save
    publish = cash_tests.LmsCashPricingTests.publish
    quote = cash_tests.LmsCashPricingTests.quote

    def setUp(self):
        cash_tests.LmsCashPricingTests.setUp(self)
        self.coach = User.objects.create_user("priced-coach@example.test", "x", full_name="Included Coach")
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
                    "booking_url": "https://outlook.office.com/book/coach@example.test/s/support",
                }
            ],
        )

    def test_additional_charge_roundtrips_without_compounding_and_can_be_removed(self):
        spec = {
            **self.spec,
            "amount_minor": 10000,
            "coaching_extra_minor": 2000,
            "currency_prices": [{"currency": "USD", "amount_minor": 14000}],
        }
        result = self.publish(spec, presentation=self.p)
        self.assertEqual(self.quote()["list_minor"], 12000)
        self.assertEqual(self.quote("USD")["list_minor"], 14000)  # Explicit prices are inclusive totals.
        self.assertEqual(result["data"]["pricing"]["amount_minor"], 10000)
        self.assertEqual(result["data"]["pricing"]["coaching_extra_minor"], 2000)
        self.assertEqual(lms_course_setup.public_team(self.row), [])
        self.publish(result["data"]["pricing"], presentation=self.p)
        self.assertEqual(self.quote()["list_minor"], 12000)
        self.p["setup"].update(coach_included=False, coach_required=False)
        self.publish({**spec, "coaching_extra_minor": None}, presentation=self.p)
        self.assertEqual(self.quote()["list_minor"], 10000)

    def test_charge_requires_inclusion_and_positive_amount_and_hiding_does_not_remove_service(self):
        self.p["setup"].update(coach_included=False, coach_required=False)
        with self.assertRaises(ServiceError) as error:
            self.save(
                cash_price="manual", pricing={**self.spec, "coaching_extra_minor": 100}, presentation=self.p
            )
        self.assertEqual(error.exception.code, "coaching_not_included")
        self.p["setup"].update(coach_included=True, coach_required=True)
        with self.assertRaises(ServiceError):
            self.save(
                cash_price="manual", pricing={**self.spec, "coaching_extra_minor": 0}, presentation=self.p
            )
        result = self.publish({**self.spec, "coaching_extra_minor": None}, presentation=self.p)
        self.assertEqual(self.quote()["list_minor"], self.spec["amount_minor"])
        self.assertTrue(result["data"]["presentation"]["setup"]["coach_included"])
        self.assertFalse(CourseInstructor.objects.get(course=self.row.course, user=self.coach).is_visible)
