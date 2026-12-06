from copy import deepcopy
from io import BytesIO
from unittest.mock import patch
from zipfile import ZipFile

from pypdf import PdfWriter

from apps.catalog import lms_review, lms_tariffs
from apps.catalog.lms_offer_models import LmsTokenOffer
from core.errors import ServiceError
from core.tests.base import SchemaTransactionTestCase

from . import test_lms_review as fixtures


class ActivityRateTests(SchemaTransactionTestCase):
    setUp = fixtures.LmsReviewTests.setUp
    source = fixtures.LmsReviewTests.source
    save = fixtures.LmsReviewTests.save

    def policy(self, rules, **options):
        return lms_tariffs.CourseTokenPolicy(rules=rules, **options).model_dump(mode="json")

    def test_assignment_hours_tasks_and_reviewed_fractional_time_use_saved_definitions(self):
        assignment = {
            "id": "assignment",
            "week_id": "w",
            "type": "assignment",
            "title": "Saved work",
            "settings": {"durationMinutes": 1},
            "work_requirements": {
                "expected_otjh": "3.5",
                "topics": [
                    {"id": "1", "question": "Explain the result"},
                    {"id": "2", "instructions": "Compare evidence"},
                    {"id": "2", "instructions": "Same task"},
                    {"id": "3", "name": "Empty placeholder"},
                ],
            },
            "response": {"hours": 100},
        }
        original = deepcopy(assignment)
        payload = {"components": [assignment]}
        policy = self.policy({"assignment": {"unit": "hour", "rate": "4", "charging": "proportional"}})
        result = lms_tariffs.preview(self.row, payload, policy)
        self.assertEqual(result["total"], 14)
        self.assertEqual(result["items"][0]["quantity"], 3.5)
        self.assertEqual(result["items"][0]["measurement_source"], "LMS expected assignment study hours")
        policy["quantities"] = {"assignment": 0.5}
        self.assertEqual(lms_tariffs.preview(self.row, payload, policy)["total"], 2)
        policy = self.policy({"assignment": {"unit": "task", "rate": "4"}})
        self.assertEqual(lms_tariffs.preview(self.row, payload, policy)["total"], 8)
        assignment["work_requirements"] = {}
        assignment["settings"] = {}
        assignment["expected_otjh"] = "2.25"
        policy = self.policy({"assignment": {"unit": "hour", "rate": "4", "charging": "proportional"}})
        self.assertEqual(lms_tariffs.preview(self.row, payload, policy)["total"], 9)
        del assignment["expected_otjh"]
        result = lms_tariffs.preview(self.row, payload, policy)
        self.assertIsNone(result["items"][0]["token_price"])
        self.assertIn("Expected assignment hours", result["items"][0]["missing_reason"])
        self.assertEqual(original["work_requirements"]["expected_otjh"], "3.5")
        self.assertEqual(assignment["response"], original["response"])

    def test_quiz_groups_of_ten_and_missing_text_reasons(self):
        quizzes = [
            {
                "id": str(count),
                "week_id": "w",
                "type": "quiz",
                "title": "Quiz",
                "quiz_summary": {"question_count": count},
            }
            for count in (20, 25)
        ]
        policy = self.policy({"quiz": {"unit": "question", "block_size": 10, "rate": "5"}})
        result = lms_tariffs.preview(self.row, {"components": quizzes}, policy)
        self.assertEqual([item["token_price"] for item in result["items"]], [10, 15])
        policy["rules"]["quiz"]["charging"] = "proportional"
        result = lms_tariffs.preview(self.row, {"components": quizzes}, policy)
        self.assertEqual([item["token_price"] for item in result["items"]], [10, 13])
        policy["quantities"] = {"20": 2.5}
        with self.assertRaisesMessage(ServiceError, "whole-number count"):
            lms_tariffs.preview(self.row, {"components": quizzes}, policy)
        text = {
            "id": "text",
            "week_id": "w",
            "type": "reading",
            "title": "Text",
            "settings": {"lessonContent": "<p>one two</p><p>three</p>"},
        }
        policy = self.policy({"reading": {"unit": "word", "block_size": 2, "rate": "3"}})
        self.assertEqual(lms_tariffs.preview(self.row, {"components": [text]}, policy)["total"], 6)
        text["settings"] = {}
        result = lms_tariffs.preview(self.row, {"components": [text]}, policy)
        self.assertIn("text is unavailable", result["items"][0]["missing_reason"])

    def test_pdf_rule_prices_original_once_and_preserves_legacy_reading_rule(self):
        pdf = {
            "id": "pdf",
            "title": "Saved PDF",
            "week_id": "w",
            "type": "reading",
            "settings": {"pageCount": 3, "readingContent": "<p>one two</p>"},
            "assets": [{"kind": "reading", "uri": "saved/BOOK.PDF?version=1"}],
        }
        text = {
            "id": "text",
            "title": "Saved text",
            "week_id": "w",
            "type": "reading",
            "settings": {"readingContent": "<p>one two three</p>"},
        }
        payload = {"components": [pdf, text]}
        original = deepcopy(payload)
        policy = self.policy({"reading": {"unit": "word", "rate": "1"}, "pdf": {"unit": "page", "rate": "2"}})
        result = lms_tariffs.preview(self.row, payload, policy)
        self.assertEqual(
            [(item["kind"], item["token_price"]) for item in result["items"]], [("pdf", 6), ("reading", 3)]
        )
        self.assertEqual(result["total"], 9)
        legacy = self.policy({"reading": {"unit": "page", "rate": "2"}})
        self.assertEqual(lms_tariffs.preview(self.row, {"components": [pdf]}, legacy)["total"], 6)
        self.assertEqual(payload, original)

    def test_round_once_units_hidden_and_missing(self):
        def item(key, kind, **data):
            return {"id": key, "title": key, "week_id": "w", "type": kind, **data}

        outline = {
            "components": [
                item("v", "video", settings={"durationSeconds": 1}),
                item("a", "podcast", settings={"durationSeconds": 900}),
                item("q", "quiz", quiz_summary={"question_count": 3}),
                item("d", "reading"),
                item("x", "video", local_hidden=True),
                item("gone", "reading", local_removed=True),
            ]
        }
        policy = self.policy(
            {
                "video": {"rate": "60", "unit": "minute", "charging": "proportional"},
                "podcast": {"rate": "81", "unit": "hour", "charging": "proportional"},
                "quiz": {"rate": "2", "unit": "page"},
                "reading": {"rate": "2", "unit": "page"},
            }
        )
        result = lms_tariffs.preview(self.row, outline, policy)
        self.assertEqual([r["token_price"] for r in result["items"]], [1, 21, 6, None])
        self.assertEqual(result["sections"], {"w": {"total": 28, "missing": 1}})
        policy["overrides"] = {"d": 0}
        next_result = lms_tariffs.preview(self.row, outline, policy)
        self.assertEqual(next_result["missing"], 0)
        self.assertNotEqual(result["review_hash"], next_result["review_hash"])

    def test_manual_price_override_resolves_missing_measurement_and_updates_activity_total(self):
        outline = {
            "components": [{"id": "read", "title": "Unmeasured reading", "week_id": "w", "type": "reading"}]
        }
        policy = self.policy(
            {"reading": {"unit": "word", "rate": "2"}},
            overrides={"read": 3},
            review_reason="Admin checked the material.",
            use_activity_total=True,
        )
        preview = lms_tariffs.preview(self.row, outline, policy)
        self.assertEqual(preview["items"][0]["token_price"], 3)
        self.assertEqual(preview["items"][0]["basis"], "reviewed")
        self.assertEqual(preview["missing"], 0)
        policy["review_hash"] = preview["review_hash"]
        data = {
            "token_policy": policy,
            "components": [{"component_id": "read", "token_price": None}],
            "full_course_tokens": 99,
        }
        lms_tariffs.apply_review(self.row, data, outline, publishing=True)
        self.assertEqual(data["components"][0]["token_price"], 3)
        self.assertEqual(data["full_course_tokens"], 3)

    def test_missing_measurement_can_publish_only_after_explicit_acknowledgement(self):
        outline = {
            "components": [{"id": "read", "title": "Unmeasured reading", "week_id": "w", "type": "reading"}]
        }
        policy = self.policy({"reading": {"unit": "word", "rate": "2"}})
        preview = lms_tariffs.preview(self.row, outline, policy)
        policy["review_hash"] = preview["review_hash"]
        data = {"token_policy": policy, "components": [{"component_id": "read", "token_price": None}]}
        with self.assertRaises(ServiceError) as rejected:
            lms_tariffs.apply_review(self.row, deepcopy(data), outline, publishing=True)
        self.assertEqual(rejected.exception.code, "token_review_required")
        lms_tariffs.apply_review(self.row, data, outline, publishing=True, allow_unreviewed=True)
        self.assertIsNone(data["components"][0]["token_price"])

    def test_started_blocks_count_once_per_activity_and_ignore_learner_responses(self):
        from apps.catalog.lms_tariffs import quantity

        item = {
            "id": "video",
            "title": "Video",
            "week_id": "w",
            "type": "video",
            "settings": {"durationSeconds": 61},
        }
        policy = self.policy({"video": {"unit": "minute", "rate": "5"}})
        preview = lms_tariffs.preview(self.row, {"components": [item]}, policy)
        self.assertEqual(preview["total"], 10)
        policy["rules"]["video"]["rate"] = "0.2"
        self.assertEqual(lms_tariffs.preview(self.row, {"components": [item]}, policy)["total"], 1)
        policy["rules"]["video"]["rate"] = "1.2"
        self.assertEqual(lms_tariffs.preview(self.row, {"components": [item]}, policy)["total"], 3)
        policy["rules"]["video"]["rate"] = "5"
        text = {
            "type": "reading",
            "settings": {"readingContent": "<p>one two</p><p>three</p>"},
            "response": "not authored",
        }
        self.assertEqual(quantity(text, "word", {}), 3)
        policy["quantities"] = {"video": 3}
        self.assertEqual(lms_tariffs.preview(self.row, {"components": [item]}, policy)["total"], 15)

    def test_counts_actual_pdf_and_authored_slides_and_reuses_only_current_file(self):
        pdf = BytesIO()
        writer = PdfWriter()
        for _ in range(3):
            writer.add_blank_page(width=300, height=400)
        writer.write(pdf)
        ppt = BytesIO()
        with ZipFile(ppt, "w") as archive:
            archive.writestr(
                "ppt/presentation.xml", "<presentation><sldIdLst><sldId/><sldId/></sldIdLst></presentation>"
            )
            archive.writestr("ppt/slides/slide99.xml", "<unreferenced/>")
        activity = {
            "id": "a",
            "title": "Read",
            "type": "reading",
            "week_id": "w",
            "assets": [{"id": "one", "kind": "reading", "uri": "legacy-materials/original.pdf"}],
        }
        outline = {"components": [activity]}
        candidate = lms_tariffs.preview(
            self.row,
            outline,
            self.policy({"reading": {"rate": "0.2", "unit": "page", "charging": "proportional"}}),
        )
        self.assertTrue(candidate["items"][0]["can_measure"])
        with (
            patch.object(lms_review, "outline", return_value=outline),
            patch("apps.catalog.lms_review_preview.media", return_value={"url": "mock-file"}),
            patch(
                "apps.catalog.lms_documents.read_file",
                side_effect=[
                    (pdf.getvalue(), "application/pdf"),
                    (ppt.getvalue(), ""),
                    (bytes.fromhex("d0cf11e0a1b11ae1"), "application/vnd.ms-powerpoint"),
                ],
            ) as read,
        ):
            self.assertEqual(lms_tariffs.measure_file(self.row, "a"), {"page": 3})
            self.assertEqual(lms_tariffs.measure_file(self.row, "a"), {"page": 3})
            activity["assets"] = [{"id": "two", "kind": "powerpoint", "uri": "fixture:v2"}]
            old = lms_tariffs.preview(
                self.row, outline, self.policy({"reading": {"rate": "2", "unit": "page"}})
            )
            self.assertEqual(old["missing"], 1)
            self.assertEqual(lms_tariffs.measure_file(self.row, "a"), {"slide": 2})
            activity["assets"] = [{"id": "legacy", "kind": "powerpoint", "uri": "fixture:v3"}]
            with patch("apps.catalog.lms_documents.convert", return_value=ppt.getvalue()) as convert:
                self.assertEqual(lms_tariffs.measure_file(self.row, "a"), {"slide": 2})
                convert.assert_called_once_with(bytes.fromhex("d0cf11e0a1b11ae1"), ".ppt", presentation=True)
            self.assertEqual(read.call_count, 3)

    def test_staff_preview_defaults_and_publication_use_the_same_reviewed_prices(self):
        endpoint = f"/api/v1/console/lms-sources/{self.row.pk}/review/activity-rates"
        rules = {"reading": {"unit": "activity", "rate": "8"}}
        policy = self.policy(rules, use_activity_total=True)
        self.client.force_login(self.learner)
        self.assertEqual(self.client.post(endpoint, policy, content_type="application/json").status_code, 403)
        self.client.force_login(self.staff)
        response = self.client.put(
            "/api/v1/console/lms-token-rates",
            {"rules": rules, "reason": "Reviewed rates"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.client.get("/api/v1/console/lms-token-rates").json()["rules"], policy["rules"])
        response = self.client.post(endpoint, policy, content_type="application/json")
        self.assertEqual(response.status_code, 200, response.content)
        policy["review_hash"] = response.json()["review_hash"]
        state = self.save(token_policy=policy)
        self.assertEqual(state["data"]["full_course_tokens"], 8)
        self.assertFalse(LmsTokenOffer.objects.filter(source_course=self.row).exists())
        with patch("apps.catalog.lms_readiness.review", return_value=([], None)):
            published = lms_review.publish(
                source_id=self.row.pk,
                expected_version=state["version"],
                actor=self.staff,
                reason="Publish reviewed rates",
            )
        self.assertEqual(published["current"]["full_course_tokens"], 8)
        self.assertEqual(LmsTokenOffer.objects.get(source_course=self.row, is_active=True).token_price, 8)

        edited = deepcopy(policy)
        edited["rules"]["reading"]["rate"] = "9"
        self.row.refresh_from_db()
        state = self.save(token_policy=edited)
        with self.assertRaisesMessage(ServiceError, "Review measured prices"):
            lms_review.publish(
                source_id=self.row.pk,
                expected_version=state["version"],
                actor=self.staff,
                reason="Unreviewed change",
            )
        self.assertEqual(LmsTokenOffer.objects.get(source_course=self.row, is_active=True).token_price, 8)

    def test_partial_calculation_replaces_old_prices_in_draft_and_blocks_publication(self):
        policy = self.policy(
            {"reading": {"unit": "page", "rate": "2"}, "quiz": {"unit": "activity", "rate": "7"}},
            use_activity_total=True,
        )
        state = self.save(token_policy=policy)
        prices = {item["component_id"]: item["token_price"] for item in state["data"]["components"]}
        self.assertIsNone(prices["c1"])
        self.assertEqual(prices["c2"], 7)
        self.assertEqual(state["data"]["full_course_tokens"], 20)
        self.assertFalse(state["data"]["token_policy"]["review_hash"])
        reloaded = lms_review.workspace(self.row)
        self.assertEqual(reloaded["data"]["components"], state["data"]["components"])
        with self.assertRaisesMessage(ServiceError, "Review measured prices"):
            lms_review.publish(
                source_id=self.row.pk,
                expected_version=state["version"],
                actor=self.staff,
                reason="Cannot publish missing quantities",
            )
        self.assertFalse(LmsTokenOffer.objects.filter(source_course=self.row).exists())
