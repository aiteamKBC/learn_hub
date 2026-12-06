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
