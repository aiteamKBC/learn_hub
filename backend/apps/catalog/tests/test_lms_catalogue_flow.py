"""Upcoming discovery, exact cover recovery and selection-driven learner reads."""

from copy import deepcopy
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.test import SimpleTestCase
from django.utils import timezone

from apps.catalog.lms_bunny import require_eligible
from apps.catalog.lms_catalogue_rules import is_test_reference
from apps.catalog.lms_covers import image_url, recovered_covers
from apps.catalog.lms_timing import teaching_status
from apps.learning.lms_models import LmsAccess, LmsProgress
from core.errors import ServiceError
from core.tests.base import SchemaTransactionTestCase

from . import test_lms_review as fixture


class TeachingDatesTests(SimpleTestCase):
    def test_future_needs_start_date_but_no_session_or_bunny(self):
        day = datetime(2026, 12, 3).date()
        self.assertEqual(
            teaching_status({"start_date": "2026-12-04"}, has_videos=False, today=day)["activity_status"],
            "future",
        )
        self.assertEqual(
            teaching_status({"start_date": "invalid"}, has_videos=False, today=day)["activity_status"],
            "review",
        )
        self.assertEqual(
            teaching_status(
                {"start_date": "2026-12-04", "end_date": "2026-12-01"}, has_videos=False, today=day
            )["activity_status"],
            "future",
        )

    def test_dates_use_source_london_day_instead_of_browser_day(self):
        data = {"start_date": "2026-12-03", "end_date": "2026-12-10"}
        with patch("django.utils.timezone.now", return_value=datetime(2026, 12, 2, 23, 30, tzinfo=UTC)):
            self.assertEqual(teaching_status(data, has_videos=False)["activity_status"], "future")
        with patch("django.utils.timezone.now", return_value=datetime(2026, 12, 3, 0, 0, tzinfo=UTC)):
            self.assertEqual(teaching_status(data, has_videos=False)["activity_status"], "live")

    def test_recorded_requires_arrived_end_and_videos(self):
        day = datetime(2026, 12, 3).date()
        data = {"start_date": "2026-11-01", "end_date": "2026-12-02", "unready_recording_count": 2}
        self.assertEqual(teaching_status(data, has_videos=True, today=day)["activity_status"], "recorded")
        self.assertEqual(teaching_status(data, has_videos=False, today=day)["activity_status"], "review")
        data["end_date"] = "2026-12-03"
        self.assertEqual(teaching_status(data, has_videos=True, today=day)["activity_status"], "recorded")
        self.assertFalse(teaching_status(data, has_videos=True, today=day)["teaching_active"])
        data.update(end_date="2026-12-10", last_live_date="2026-12-01")
        self.assertEqual(teaching_status(data, has_videos=True, today=day)["activity_status"], "mix")


class CatalogueFlowTests(SchemaTransactionTestCase):
    setUp = fixture.LmsReviewTests.setUp
    source = fixture.LmsReviewTests.source

    def test_test_names_are_excluded_from_courses_facets_and_counts(self):
        self.client.force_login(self.staff)
        initial = self.client.get("/api/v1/console/lms-catalogue").json()
        self.assertEqual(initial["counts"]["all"], 1)
        original = dict(self.row.source_metadata)
        for field in ("programme_name", "cohort_name", "group_name"):
            with self.subTest(field=field):
                self.row.source_metadata = {**original, field: "Group test2"}
                self.row.save(update_fields=["source_metadata"])
                result = self.client.get("/api/v1/console/lms-catalogue").json()
                self.assertEqual(result["items"], [])
                self.assertEqual(result["counts"], {"all": 0, "future": 0, "mix": 0, "recorded": 0})
                self.assertEqual(
                    self.client.get("/api/v1/console/lms-catalogue/facets").json()["courses"], []
                )
        self.row.source_metadata = original
        self.row.source_title = "Khaled cover"
        self.assertTrue(is_test_reference(self.row))
        self.row.source_title = "Strategic Marketing"
        self.row.source_metadata["tutor_name"] = "Khaled"
        self.assertFalse(is_test_reference(self.row))
        self.row.source_title = "Latest Project Controls"
        self.assertFalse(is_test_reference(self.row))

    def test_counts_share_other_filters_but_not_selected_delivery_category(self):
        self.client.force_login(self.staff)
        future = (timezone.localdate(timezone=ZoneInfo("Europe/London")) + timedelta(days=1)).isoformat()
        self.unqualified(future)
        self.row.source_metadata.update(programme_id="prog-clean", programme_name="Marketing")
        self.row.save(update_fields=["source_metadata"])
        for selected in ("", "future", "mix", "recorded"):
            result = self.client.get("/api/v1/console/lms-catalogue", {"activity": selected}).json()
            self.assertEqual(result["counts"], {"all": 1, "future": 1, "mix": 0, "recorded": 0})
            self.assertEqual(result["total"], 1 if selected in ("", "future") else 0)
        result = self.client.get("/api/v1/console/lms-catalogue", {"programme": "other"}).json()
        self.assertEqual(result["counts"]["all"], 0)
        result = self.client.get("/api/v1/console/lms-catalogue", {"q": "no title matches"}).json()
        self.assertEqual(result["counts"]["future"], 0)

    def test_empty_bunny_proof_does_not_admit_finished_material(self):
        self.row.source_metadata.update(
            start_date="2000-01-01", teaching_start_date="", end_date="2000-02-01"
        )
        self.row.mapping_info["bunny_verification"] = {"eligible": True, "collections": [{"video_count": 0}]}
        self.row.save(update_fields=["source_metadata", "mapping_info"])
        self.client.force_login(self.staff)
        result = self.client.get("/api/v1/console/lms-catalogue").json()
        self.assertEqual(result["total"], 0)
        self.assertEqual(result["counts"]["recorded"], 0)

    def unqualified(self, start):
        self.row.mapping_info["bunny_verification"] = {"eligible": False, "collections": []}
        self.row.source_metadata.update(
            start_date=start, teaching_start_date="", last_live_date="", end_date="", component_count=0
        )
        self.row.save(update_fields=["mapping_info", "source_metadata"])

    def test_empty_upcoming_course_and_its_facets_are_listed_without_opening_content(self):
        tomorrow = (timezone.localdate(timezone=ZoneInfo("Europe/London")) + timedelta(days=1)).isoformat()
        self.unqualified(tomorrow)
        self.row.latest_revision.component_count = 0
        self.row.latest_revision.supported = False
        self.row.latest_revision.save(update_fields=["component_count", "supported"])
        self.client.force_login(self.staff)
        with patch(
            "apps.learning.lms_services.read_live", side_effect=AssertionError("Catalogue opened an activity")
        ):
            result = self.client.get("/api/v1/console/lms-catalogue", {"activity": "future"})
            self.assertEqual(result.status_code, 200, result.content)
            self.assertEqual(result.json()["total"], 1)
            self.assertEqual(result.json()["items"][0]["bunny_video_count"], 0)
            self.assertEqual(result.json()["items"][0]["activity_status"], "future")
            facets = self.client.get("/api/v1/console/lms-catalogue/facets").json()
            self.assertTrue(facets["courses"])
        with self.assertRaises(ServiceError):
            require_eligible(self.row)  # Discovery does not authorise unready content for sale.

    def test_nonfuture_unqualified_courses_remain_excluded(self):
        self.unqualified("2000-01-01")
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get("/api/v1/console/lms-catalogue").json()["total"], 0)
        self.assertEqual(self.client.get("/api/v1/console/lms-catalogue/facets").json()["courses"], [])

    def test_exact_recovered_cover_follows_source_identity_and_preserves_custom_image(self):
        identity, cover = next(iter(recovered_covers().items()))
        self.row.external_id = identity
        self.row.image_url = cover["source_uri"]
        self.row.source_metadata["cover_image_url"] = cover["source_uri"]
        self.assertEqual(image_url(self.row, console=True), cover["image_url"])
        self.row.image_url = "https://images.example.test/my-custom-cover.webp"
        self.assertEqual(image_url(self.row, console=True), self.row.image_url)
        self.row.image_url = "https://files.blob.core.windows.net/course-cover-images/new.webp"
        self.row.source_metadata["cover_image_url"] = self.row.image_url
        self.assertEqual(
            image_url(self.row, console=True), f"/api/v1/console/lms-sources/{self.row.pk}/cover"
        )

    def access(self):
        return LmsAccess.objects.create(
            user=self.learner,
            source_course=self.row,
            revision=self.row.latest_revision,
            granted_at=timezone.now(),
            grant_key="lazy-week-test",
        )

    def test_course_summary_has_week_counts_but_no_activity_content_or_arrays(self):
        access = self.access()
        self.client.force_login(self.learner)
        with patch(
            "apps.learning.lms_services.component_for",
            side_effect=AssertionError("Summary fetched activity content"),
        ):
            result = self.client.get(f"/api/v1/learning/lms/{access.pk}", {"summary": "true"})
        self.assertEqual(result.status_code, 200, result.content)
        data = result.json()
        self.assertEqual(data["weeks"][0]["components"], [])
        self.assertEqual(data["weeks"][0]["component_count"], 2)
        self.assertEqual(data["resume_week_id"], "w1")
        self.assertNotIn("Original lesson", result.content.decode())
        legacy = self.client.get(f"/api/v1/learning/lms/{access.pk}").json()
        self.assertEqual(len(legacy["weeks"][0]["components"]), 2)

    def test_week_reads_are_paged_metadata_only_and_do_not_touch_learner_progress(self):
        access = self.access()
        template = self.payload["components"][0]
        self.payload["components"] = [{**deepcopy(template), "id": f"page-{i:03}"} for i in range(205)]
        before = access.updated_at
        self.client.force_login(self.learner)
        url = f"/api/v1/learning/lms/{access.pk}/weeks/w1"
        with patch(
            "apps.learning.lms_services.component_for",
            side_effect=AssertionError("Week fetched activity content"),
        ):
            first = self.client.get(url)
            self.assertEqual(first.status_code, 200, first.content)
            data = first.json()
            self.assertEqual(len(data["week"]["components"]), 100)
            self.assertEqual(data["week"]["component_count"], 205)
            second = self.client.get(url, {"cursor": data["next_cursor"]}).json()
            self.assertEqual(second["week"]["components"][0]["id"], "page-100")
            third = self.client.get(url, {"cursor": second["next_cursor"]}).json()
            self.assertEqual(len(third["week"]["components"]), 5)
            self.assertIsNone(third["next_cursor"])
        access.refresh_from_db()
        self.assertEqual(access.updated_at, before)
        self.assertEqual(LmsProgress.objects.count(), 0)
        self.assertEqual(self.client.get(url, {"cursor": "unknown"}).status_code, 409)
        self.assertEqual(self.client.get(url.replace("w1", "other-week")).status_code, 404)

    def test_week_metadata_respects_owner_and_locked_selections(self):
        access = self.access()
        self.client.force_login(self.learner)
        url = f"/api/v1/learning/lms/{access.pk}/weeks/w1"
        with patch("apps.learning.lms_sale_access.selection", return_value={"c1"}):
            rows = self.client.get(url).json()["week"]["components"]
            self.assertFalse(rows[0]["locked"])
            self.assertTrue(rows[1]["locked"])
            blocked = self.client.get(f"/api/v1/learning/lms/{access.pk}/components/c2")
            self.assertEqual(blocked.status_code, 404)
            self.assertNotIn("questions", blocked.json())
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(url).status_code, 404)


class CataloguePreviewTests(SchemaTransactionTestCase):
    """The console switch can show an unready LMS course as information only."""

    setUp = fixture.LmsReviewTests.setUp
    source = fixture.LmsReviewTests.source

    def publication(self, **body):
        return self.client.post(
            f"/api/v1/console/lms-sources/{self.row.pk}/publication", body, content_type="application/json"
        )

    def catalogue(self):
        from django.core.cache import cache

        cache.clear()  # the public list is cached for a minute
        return self.client.get("/api/v1/catalog/courses").json()["items"]

    def test_preview_lists_information_only_without_selling_and_hides_again(self):
        self.client.force_login(self.staff)
        slug = self.row.course.slug
        self.assertEqual(self.catalogue(), [])

        response = self.publication(visible=True, preview=True)
        self.assertEqual(response.status_code, 200, response.content)
        self.row.refresh_from_db()
        self.assertFalse(self.row.is_public)  # sale and access paths stay closed
        self.assertIsNone(self.row.published_revision_id)
        items = self.catalogue()
        self.assertEqual([item["slug"] for item in items], [slug])
        self.assertTrue(items[0]["catalogue_only"])
        self.assertIsNone(items[0]["price"])
        detail = self.client.get(f"/api/v1/catalog/courses/{slug}")
        self.assertEqual(detail.status_code, 200, detail.content)
        self.assertTrue(detail.json()["catalogue_only"])
        self.assertIsNone(detail.json()["price"])
        console = self.client.get("/api/v1/console/lms-catalogue").json()["items"][0]
        self.assertTrue(console["catalogue_preview"])
        self.assertFalse(console["is_public"])

        response = self.publication(visible=False)
        self.assertEqual(response.status_code, 200, response.content)
        self.row.refresh_from_db()
        self.assertNotIn("catalogue_preview", self.row.mapping_info)
        self.assertEqual(self.catalogue(), [])
        self.assertEqual(self.client.get(f"/api/v1/catalog/courses/{slug}").status_code, 404)

    def test_archived_course_cannot_be_previewed(self):
        self.client.force_login(self.staff)
        self.row.archived_at = timezone.now()
        self.row.save(update_fields=["archived_at"])
        self.assertEqual(self.publication(visible=True, preview=True).status_code, 409)
