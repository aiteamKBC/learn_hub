"""Study-time previews, explicit teaching readiness and manually selected stage definitions."""

import json
from copy import deepcopy
from datetime import date
from unittest.mock import patch

from django.test import SimpleTestCase

from apps.catalog import lms_review
from apps.catalog.lms_offer_models import LmsTokenOffer
from apps.catalog.lms_token_allocation import allocate, study_time
from apps.commerce import instalments
from apps.commerce.models import CourseInstalmentPlan, Currency
from apps.identity.models import InstructorProfile, User
from core.errors import ServiceError
from core.tests.base import SchemaTransactionTestCase

from . import test_lms_review as review_tests


def component(identity, minutes=None, kind="video", **extra):
    return {
        "id": identity,
        "type": kind,
        "settings": {"durationMinutes": minutes} if minutes else {},
        **extra,
    }


class AllocationMathTests(SimpleTestCase):
    def test_cash_instalments_use_the_course_currency_and_include_coaching(self):
        self.assertEqual(
            lms_review.cash_total(
                {
                    "cash_price": "manual",
                    "pricing": {"currency": "USD", "amount_minor": 10000, "coaching_extra_minor": 1500},
                }
            ),
            ("USD", 11500),
        )
        self.assertEqual(
            lms_review.cash_total(
                {"cash_price": "manual", "pricing": {"currency": "GBP", "amount_minor": None}}
            ),
            ("GBP", None),
        )

    def test_time_weights_preserve_exact_total(self):
        result = allocate([component("a", 60), component("b", 30), component("c", 10)], 1000)
        self.assertEqual([p["token_price"] for p in result["items"]], [600, 300, 100])
        self.assertEqual(result["total_seconds"], 6000)

    def test_rounding_is_positive_deterministic_and_exact_for_small_and_large_budgets(self):
        for size in [1, 2, 3, 17, 101]:
            rows = [component(str(i), i + 1) for i in range(size)]
            for budget in [size, size + 1, 1000, 10**9]:
                first = allocate(rows, budget)
                self.assertEqual(sum(p["token_price"] for p in first["items"]), budget)
                self.assertTrue(all(p["token_price"] >= 1 for p in first["items"]))
                self.assertEqual(first, allocate(rows, budget))

    def test_suggested_reading_quiz_and_other_times_are_labelled(self):
        reading = component(
            "read", kind="reading", settings={"readingContent": "<p>" + "word " * 180 + "</p>"}
        )
        quiz = component("quiz", kind="quiz", quiz_summary={"question_count": 10})
        self.assertEqual(study_time(reading), (60, "reading"))
        self.assertEqual(study_time(quiz), (1200, "questions"))
        self.assertEqual(study_time(component("reflection", kind="reflection")), (900, "estimate"))
        self.assertEqual(study_time(quiz, 5), (300, "reviewed"))

    def test_hidden_removed_and_invalid_budgets(self):
        rows = [
            component("a", 10),
            component("b", 20, local_hidden=True),
            component("c", 20, local_removed=True),
        ]
        self.assertEqual(allocate(rows, 15)["items"][0]["token_price"], 15)
        for budget in [True, 1.5, 0, 10**9 + 1]:
            with self.subTest(budget=budget), self.assertRaises(ServiceError):
                allocate(rows, budget)
        with self.assertRaises(ServiceError):
            allocate([component("a"), component("b")], 1)


class TokenStageReviewTests(SchemaTransactionTestCase):
    setUp = review_tests.LmsReviewTests.setUp
    source = review_tests.LmsReviewTests.source
    save = review_tests.LmsReviewTests.save

    def preview(self, **changes):
        state = lms_review.workspace(self.row)
        body = {
            "expected_version": state["version"],
            "base_signature": state["base_signature"],
            "source_fingerprint": state["source_fingerprint"],
            "total_tokens": 1000,
            "components": state["data"]["components"],
            **changes,
        }
        return self.client.post(
            f"/api/v1/console/lms-sources/{self.row.pk}/review/token-allocation",
            json.dumps(body),
            content_type="application/json",
        )

    def publish(self, state):
        with patch("apps.catalog.lms_readiness.review", return_value=([], None)):
            result = lms_review.publish(
                source_id=self.row.pk,
                expected_version=state["version"],
                actor=self.staff,
                reason="Reviewed stages",
            )
        self.row.refresh_from_db()
        return result

    def test_preview_is_staff_only_read_only_and_guards_stale_or_incomplete_content(self):
        self.client.force_login(self.learner)
        self.assertEqual(self.preview().status_code, 403)
        self.client.force_login(self.staff)
        previous = deepcopy(self.row.mapping_info)
        response = self.preview()
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(sum(p["token_price"] for p in response.json()["items"]), 1000)
        self.row.refresh_from_db()
        self.assertEqual(self.row.mapping_info, previous)
        self.assertFalse(LmsTokenOffer.objects.exists())
        self.assertEqual(self.preview(expected_version=999).status_code, 409)
        self.assertEqual(self.preview(base_signature="stale").status_code, 409)
        self.assertEqual(self.preview(components=[]).status_code, 409)
        self.assertEqual(self.preview(total_tokens=1.5).status_code, 422)

    def test_preview_uses_reviewed_minutes_without_persisting_estimates(self):
        self.client.force_login(self.staff)
        rows = lms_review.workspace(self.row)["data"]["components"]
        rows[0]["estimated_minutes"], rows[1]["estimated_minutes"] = 60, 40
        response = self.preview(components=rows)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([p["token_price"] for p in response.json()["items"]], [600, 400])
        self.assertNotIn("review_estimates", self.row.mapping_info)

    def test_required_coach_accepts_legacy_role_and_optional_coach_does_not_block(self):
        teacher = User.objects.create_user("stages-coach@example.test", "x", full_name="Stage Coach")
        InstructorProfile.objects.create(user=teacher, status="approved")
        p = deepcopy(lms_review.workspace(self.row)["data"]["presentation"])
        p["setup"].update(
            coach_required=True,
            team=[],
        )
        state = self.save(presentation=p)
        url = f"/api/v1/console/lms-sources/{self.row.pk}/review/readiness"
        self.client.force_login(self.staff)
        with patch("apps.catalog.lms_readiness.review", return_value=([], None)):
            response = self.client.get(url)
        self.assertEqual(response.json()["issues"], ["course_coach_required"])
        with self.assertRaises(ServiceError) as error:
            self.publish(state)
        self.assertEqual(error.exception.code, "teaching_team_incomplete")
        p["setup"].update(
            coach_included=True,
            team=[
                {
                    "user_id": str(teacher.pk),
                    "role": "co_instructor",
                    "can_edit": False,
                    "booking_url": "https://outlook.office.com/book/stages-coach@example.test/s/support",
                }
            ],
        )
        saved = self.save(presentation=p)
        self.assertEqual(saved["data"]["presentation"]["setup"]["team"][0]["role"], "coach")
        with patch("apps.catalog.lms_readiness.review", return_value=([], None)):
            self.assertTrue(self.client.get(url).json()["ready"])
        p["setup"].update(coach_required=False, coach_included=False, team=[])
        self.save(presentation=p)
        with patch("apps.catalog.lms_readiness.review", return_value=([], None)):
            self.assertTrue(self.client.get(url).json()["ready"])

    def test_unpriced_manual_stages_preserve_cross_section_selection_and_order_without_token_sales(self):
        self.payload["weeks"].append({**self.payload["weeks"][0], "id": "w2", "title": "Week 2"})
        self.payload["components"] += [
            {**self.payload["components"][0], "id": "c3", "week_id": "w2"},
            {**self.payload["components"][1], "id": "c4", "week_id": "w2"},
        ]
        bundles = [
            {
                "offer_id": None,
                "version": 0,
                "title": "Practice",
                "component_ids": ["c2", "c4"],
                "token_price": 0,
                "enabled": False,
            },
            {
                "offer_id": None,
                "version": 0,
                "title": "Foundations",
                "component_ids": ["c1", "c3"],
                "token_price": 0,
                "enabled": False,
            },
        ]
        state = self.save(bundles=bundles)
        self.assertFalse(LmsTokenOffer.objects.exists())
        result = self.publish(state)
        self.assertEqual([b["title"] for b in result["current"]["bundles"]], ["Practice", "Foundations"])
        self.assertEqual(result["current"]["bundles"][0]["component_ids"], ["c2", "c4"])
        self.assertFalse(LmsTokenOffer.objects.filter(is_active=True, token_price=0).exists())
        bundles = deepcopy(result["data"]["bundles"])
        bundles[0]["enabled"] = True
        with self.assertRaises(ServiceError) as error:
            self.save(bundles=bundles)
        self.assertEqual(error.exception.code, "stage_price_required")

    def test_instalment_mapping_excludes_hidden_content_and_preserves_prior_plan_versions(self):
        self.publish(self.save())
        Currency.objects.update_or_create(code="GBP", defaults={"name": "GBP", "is_active": True})
        payload = deepcopy(self.payload)
        payload["components"][1]["local_hidden"] = True
        args = {
            "course": self.row.course,
            "currency": "GBP",
            "total_minor": 10000,
            "count": 1,
            "schedule_start": date(2027, 1, 1),
            "early_release": "immediate",
            "retry_count": 0,
            "retry_interval_days": 1,
            "enabled": False,
            "stages": [
                {
                    "title": "Visible learning",
                    "lecture_keys": ["c1"],
                    "instalment_numbers": [1],
                    "release_month": 1,
                }
            ],
        }
        with (
            patch("apps.catalog.lms_selection.references", return_value=(self.row, payload)),
            patch("apps.catalog.lms_selection.approved_scope", return_value={}),
        ):
            first = instalments.configure_plan(**args)
            second = instalments.configure_plan(**{**args, "total_minor": 12000})
        first.refresh_from_db()
        self.assertFalse(first.is_current)
        self.assertEqual(first.total_minor, 10000)
        self.assertEqual(first.stages.get().lecture_keys, ["c1"])
        self.assertEqual(second.total_minor, 12000)
        self.assertEqual(CourseInstalmentPlan.objects.filter(course=self.row.course).count(), 2)
