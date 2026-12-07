"""A saved review is private; publication is atomic and preview creates no attempts."""

import json
from copy import deepcopy
from datetime import datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

from apps.catalog import lms_review
from apps.catalog.lms_models import LmsContentRevision, LmsCourse
from apps.catalog.lms_offer_models import LmsTokenOffer
from apps.catalog.lms_registry import sync_registry
from apps.commerce.models import CoursePrice
from apps.identity.models import User
from apps.learning.lms_models import LmsAttempt
from core.errors import ServiceError
from core.tenancy import tenant_context
from core.tests.base import SchemaTransactionTestCase

from .test_lms_live import RegistrySource, metadata
from .test_lms_mirror import CONFIG, bundle


class LmsReviewTests(SchemaTransactionTestCase):
    def test_private_source_cover_uses_stable_staff_route_and_public_route_requires_visibility(self):
        from apps.catalog.lms_covers import image_url

        self.row.image_url = "https://files.blob.core.windows.net/course-cover-images/book.webp"
        self.row.source_metadata["cover_image_url"] = self.row.image_url
        self.row.save()
        self.assertEqual(
            image_url(self.row, console=True), f"/api/v1/console/lms-sources/{self.row.pk}/cover"
        )
        self.assertEqual(self.client.get(f"/api/v1/catalog/lms-covers/{self.row.pk}").status_code, 404)
        self.client.force_login(self.learner)
        self.assertEqual(self.client.get(f"/api/v1/console/lms-sources/{self.row.pk}/cover").status_code, 403)
        self.row.is_public = True
        self.row.save()
        with patch("apps.catalog.lms_covers.LiveSource") as reader:
            reader.return_value.__enter__.return_value.cover.return_value = {
                "url": "https://files.example.test/book.webp",
                "expires_at": (datetime.now(ZoneInfo("UTC")) + timedelta(minutes=5)).isoformat(),
                "kind": "image",
            }
            with patch("apps.catalog.lms_covers.SourceConfig.from_env", return_value=CONFIG):
                self.assertEqual(
                    self.client.get(f"/api/v1/catalog/lms-covers/{self.row.pk}").status_code, 302
                )

    def setUp(self):
        self.staff = User.objects.create_user("review-admin@example.test", "x", is_staff=True)
        self.learner = User.objects.create_user("review-learner@example.test", "x")
        self.context = tenant_context(staff=True)
        self.context.__enter__()
        self.addCleanup(lambda: self.context.__exit__(None, None, None))
        with patch("apps.catalog.lms_registry.SourceConfig.from_env", return_value=CONFIG):
            sync_registry(source_factory=lambda: RegistrySource([metadata()]), actor=self.staff)
        self.row = LmsCourse.objects.get(external_id="m1")
        self.row.mapping_info["bunny_verification"] = {
            "eligible": True,
            "collections": [
                {
                    "library_id": "798153",
                    "collection_id": "11111111-1111-1111-1111-111111111111",
                    "video_count": 1,
                }
            ],
        }
        self.row.save(update_fields=["mapping_info"])
        self.payload = bundle()["payload"]
        self.read = patch("apps.learning.lms_services.read_live", side_effect=self.source)
        self.read.start()
        self.addCleanup(self.read.stop)

    def source(self, course, component_id=None, **kwargs):
        if component_id:
            item = deepcopy(next(c for c in self.payload["components"] if c["id"] == component_id))
            if item["type"] == "quiz":
                item["quiz"] = deepcopy(self.payload["quizzes"][0])
            return {"payload": item}
        return {"payload": deepcopy(self.payload)}

    def save(self, **changes):
        state = lms_review.workspace(self.row)
        data = deepcopy(state["data"])
        data["presentation"]["title"] = "Reviewed title"
        data["cash_price"] = "free"
        data["full_course_tokens"] = 20
        data["components"][0]["token_price"] = 3
        data.update(changes)
        result = lms_review.save_draft(
            source_id=self.row.pk,
            expected_version=state["version"],
            base_signature=state["base_signature"],
            source_fingerprint=state["source_fingerprint"],
            data=data,
        )
        self.row.refresh_from_db()
        return result

    def test_draft_does_not_publish_or_change_prices_or_copy_curriculum(self):
        state = self.save()
        self.assertEqual(state["version"], 1)
        self.assertEqual(self.row.title, "Source course")
        self.assertFalse(self.row.is_public)
        self.assertFalse(CoursePrice.objects.filter(course=self.row.course).exists())
        self.assertFalse(LmsTokenOffer.objects.filter(source_course=self.row).exists())
        self.assertNotIn("Original lesson", json.dumps(self.row.mapping_info))
        self.assertEqual(set(LmsContentRevision.objects.get().payload), {"storage", "module_id"})

    def test_old_draft_version_cannot_overwrite_newer_save(self):
        state = self.save()
        with self.assertRaises(ServiceError) as rejected:
            lms_review.save_draft(
                source_id=self.row.pk,
                expected_version=0,
                base_signature=state["base_signature"],
                source_fingerprint=state["source_fingerprint"],
                data=state["data"],
            )
        self.assertEqual(rejected.exception.code, "draft_changed")

    def test_old_single_activity_offer_revisions_are_not_mistaken_for_stages(self):
        component = self.payload["components"][0]["id"]
        first = LmsTokenOffer.objects.create(
            source_course=self.row,
            course=self.row.course,
            title="Previous price",
            component_ids=[component],
            token_price=7,
            is_active=True,
        )
        latest = LmsTokenOffer.objects.create(
            source_course=self.row,
            course=self.row.course,
            title="Current price",
            component_ids=[component],
            token_price=9,
            is_active=True,
        )
        state = lms_review.workspace(self.row)
        self.assertEqual(state["data"]["bundles"], [])
        self.assertEqual(state["data"]["components"][0]["token_price"], 9)
        self.client.force_login(self.staff)
        self.assertEqual(
            self.client.get(f"/api/v1/console/lms-sources/{self.row.pk}/review").status_code, 200
        )
        state = self.save()
        with patch("apps.catalog.lms_readiness.review", return_value=([], None)):
            lms_review.publish(
                source_id=self.row.pk,
                expected_version=state["version"],
                actor=self.staff,
                reason="Reviewed the current activity price.",
            )
        first.refresh_from_db()
        latest.refresh_from_db()
        self.assertFalse(first.is_active)
        self.assertTrue(latest.is_active)
        self.assertEqual(latest.token_price, 3)
        self.assertEqual(first.component_ids, [component])

    def test_unedited_source_image_refresh_preserves_a_saved_local_title(self):
        self.save()
        self.row.image_url = "https://images.example.test/new-cover.webp"
        self.row.save(update_fields=["image_url"])
        state = lms_review.workspace(self.row)
        self.assertFalse(state["stale"])
        self.assertTrue(state["catalogue_changed"])
        self.assertEqual(state["data"]["presentation"]["title"], "Reviewed title")
        self.assertEqual(state["data"]["presentation"]["image_url"], self.row.image_url)
        lms_review.save_draft(
            source_id=self.row.pk,
            expected_version=state["version"],
            base_signature=state["base_signature"],
            source_fingerprint=state["source_fingerprint"],
            data=state["data"],
        )

    def test_conflicting_local_title_and_published_title_need_a_new_review(self):
        self.save()
        self.row.title = "Another admin's published title"
        self.row.manual_fields = ["title"]
        self.row.save(update_fields=["title", "manual_fields"])
        state = lms_review.workspace(self.row)
        self.assertTrue(state["stale"])
        self.assertEqual(state["data"]["presentation"]["title"], "Reviewed title")

    def test_editing_a_frozen_title_cannot_replace_its_frozen_quiz(self):
        from apps.catalog.lms_overrides import editor, frozen_component, save

        initial = editor(self.row, "c2")
        save(
            source_id=self.row.pk,
            expected_version=0,
            scope="component",
            target_id="c2",
            mode="freeze",
            source_fingerprint=initial["source_fingerprint"],
        )
        self.row.refresh_from_db()
        original = deepcopy(frozen_component(self.row, "c2", draft=True)["quiz"])
        self.payload["quizzes"][0]["questions"][0]["text"] = "New question authored in Source"
        latest = editor(self.row, "c2")
        save(
            source_id=self.row.pk,
            expected_version=1,
            scope="component",
            target_id="c2",
            mode="freeze",
            source_fingerprint=latest["source_fingerprint"],
            title="Our local quiz title",
        )
        self.row.refresh_from_db()
        self.assertEqual(frozen_component(self.row, "c2", draft=True)["quiz"], original)

    def test_publish_applies_settings_and_prices_together(self):
        state = self.save()
        with patch("apps.catalog.lms_readiness.review", return_value=([], None)):
            result = lms_review.publish(
                source_id=self.row.pk,
                expected_version=state["version"],
                actor=self.staff,
                reason="Reviewed course for publication",
            )
        self.row.refresh_from_db()
        self.assertTrue(result["is_public"])
        self.assertEqual(self.row.title, "Reviewed title")
        self.assertTrue(CoursePrice.objects.get(course=self.row.course).is_free)
        self.assertEqual(LmsTokenOffer.objects.get(source_course=self.row).token_price, 3)
        self.assertEqual(self.row.manual_fields, ["delivery_kind", "title"])
        from apps.commerce.conversion import course_token_price

        self.assertEqual(course_token_price(self.row.course), 20)

    def test_readiness_failure_rolls_back_settings_and_prices(self):
        state = self.save()
        with (
            patch("apps.catalog.lms_readiness.review", return_value=(["missing_media:c1"], None)),
            self.assertRaises(ServiceError),
        ):
            lms_review.publish(
                source_id=self.row.pk,
                expected_version=state["version"],
                actor=self.staff,
                reason="Reviewed course for publication",
            )
        self.row.refresh_from_db()
        self.assertEqual(self.row.title, "Source course")
        self.assertFalse(self.row.is_public)
        self.assertFalse(CoursePrice.objects.filter(course=self.row.course).exists())

    def test_explicit_unresolved_warning_acknowledgement_allows_publication(self):
        state = self.save()
        with patch("apps.catalog.lms_readiness.review", return_value=(["missing_media:c1"], None)):
            result = lms_review.publish(
                source_id=self.row.pk,
                expected_version=state["version"],
                actor=self.staff,
                reason="Reviewed course for publication",
                allow_unresolved_warnings=True,
            )
        self.row.refresh_from_db()
        self.assertTrue(result["is_public"])
        self.assertTrue(self.row.is_public)

    def test_a_cash_tier_change_after_review_cannot_silently_change_the_published_price(self):
        from apps.commerce.models import PriceTier

        tier = PriceTier.objects.filter(is_active=True, gbp_minor__gt=0).first()
        self.assertIsNotNone(tier)
        original = tier.gbp_minor
        state = self.save(cash_price=str(tier.pk), cash_price_minor=original)
        try:
            PriceTier.objects.filter(pk=tier.pk).update(gbp_minor=original + 100)
            with self.assertRaises(ServiceError) as rejected:
                lms_review.publish(
                    source_id=self.row.pk,
                    expected_version=state["version"],
                    actor=self.staff,
                    reason="Reviewed cash price selection",
                )
            self.assertEqual(rejected.exception.code, "price_changed")
            self.row.refresh_from_db()
            self.assertFalse(self.row.is_public)
            self.assertFalse(CoursePrice.objects.filter(course=self.row.course).exists())
        finally:
            PriceTier.objects.filter(pk=tier.pk).update(gbp_minor=original)

    def test_source_changes_block_publication_and_preserve_draft(self):
        state = self.save()
        self.payload["components"][0]["title"] = "A new source activity title"
        with self.assertRaises(ServiceError) as rejected:
            lms_review.publish(
                source_id=self.row.pk,
                expected_version=state["version"],
                actor=self.staff,
                reason="Reviewed course for publication",
            )
        self.assertEqual(rejected.exception.code, "curriculum_changed")
        self.row.refresh_from_db()
        self.assertEqual(self.row.mapping_info["review_workspace"]["version"], 1)

    def test_preview_quiz_is_real_and_stateless(self):
        self.client.force_login(self.staff)
        path = f"/api/v1/console/lms-sources/{self.row.pk}/review/activities/c2"
        result = self.client.get(path)
        self.assertEqual(result.status_code, 200, result.content)
        quiz = result.json()
        self.assertEqual(len(quiz["quiz"]["questions"]), 1)
        self.assertNotIn("isCorrect", result.content.decode())
        checked = self.client.post(
            path + "/try-quiz",
            json.dumps({"fingerprint": quiz["quiz_fingerprint"], "answers": {"1": 11}}),
            content_type="application/json",
        )
        self.assertEqual(checked.status_code, 200, checked.content)
        self.assertEqual(checked.json()["grade_pct"], 100)
        self.assertFalse(checked.json()["saved_attempt"])
        self.assertFalse(LmsAttempt.objects.exists())
        self.client.force_login(self.learner)
        self.assertEqual(self.client.get(path).status_code, 403)

    def test_filter_uses_source_relationship_not_our_placement(self):
        self.row.source_metadata = {
            **self.row.source_metadata,
            "cohort_id": "source-cohort",
            "group_id": "source-group",
        }
        self.row.save()
        self.client.force_login(self.staff)
        path = "/api/v1/console/lms-catalogue"
        self.assertEqual(
            self.client.get(
                path, {"programme": "p1", "cohort": "source-cohort", "group": "source-group"}
            ).json()["total"],
            1,
        )
        self.assertEqual(self.client.get(path, {"cohort": "a-different-cohort"}).json()["total"], 0)

    def test_ended_bunny_course_is_recorded_and_readiness_is_separate(self):
        from apps.platform.console.lms_catalogue import catalogue_row

        self.row.source_metadata.update(
            end_date="2000-01-01", ready_recording_count=1, unready_recording_count=1
        )
        # Delivery classification follows the owner's end-date + Bunny rule;
        # the separate publication readiness gate still reviews incomplete files.
        self.assertEqual(catalogue_row(self.row)["activity_status"], "recorded")
        self.row.source_metadata["unready_recording_count"] = 0
        self.assertEqual(catalogue_row(self.row)["activity_status"], "recorded")
        today = datetime.now(ZoneInfo("Europe/London")).date().isoformat()
        self.row.source_metadata.update(
            start_date=today,
            end_date=(datetime.now(ZoneInfo("Europe/London")) + timedelta(days=1)).date().isoformat(),
            last_live_date=today,
            future_occurrence_count=1,
        )
        self.assertTrue(catalogue_row(self.row)["teaching_active"])
        self.assertEqual(catalogue_row(self.row)["activity_status"], "mix")

    def test_local_edit_is_private_and_unedited_fields_follow_source(self):
        from types import SimpleNamespace

        from apps.catalog.lms_overrides import editor, save
        from apps.learning.lms_services import activity_body, component_for

        initial = editor(self.row, "c1")
        state = save(
            source_id=self.row.pk,
            expected_version=0,
            scope="component",
            target_id="c1",
            mode="protect",
            source_fingerprint=initial["source_fingerprint"],
            title="Local activity title",
            body=initial["body"],
        )
        self.row.refresh_from_db()
        normal = SimpleNamespace(source_course=self.row, revision=self.row.latest_revision)
        preview = SimpleNamespace(**vars(normal), review_workspace=True)
        self.assertEqual(component_for(normal, "c1")["title"], "Read this")
        self.assertEqual(component_for(preview, "c1")["title"], "Local activity title")
        state["data"]["cash_price"] = "free"
        lms_review.save_draft(
            source_id=self.row.pk,
            expected_version=state["version"],
            base_signature=state["base_signature"],
            source_fingerprint=state["source_fingerprint"],
            data=state["data"],
        )
        with patch("apps.catalog.lms_readiness.review", return_value=([], None)):
            lms_review.publish(
                source_id=self.row.pk,
                expected_version=2,
                actor=self.staff,
                reason="Reviewed local activity edit",
            )
        self.row.refresh_from_db()
        self.payload["components"][0]["settings"]["readingContent"] = "<p>New source text</p>"
        self.assertIn("New source text", activity_body(component_for(normal, "c1")))
        self.assertEqual(component_for(normal, "c1")["title"], "Local activity title")
        self.assertNotIn("snapshot", self.row.mapping_info["content_overrides"]["component:c1"])

    def test_frozen_week_retains_structure_and_quiz_but_no_attempts(self):
        from apps.catalog.lms_overrides import apply_outline, frozen_component, save

        save(source_id=self.row.pk, expected_version=0, scope="week", target_id="w1", mode="freeze")
        self.row.refresh_from_db()
        current = deepcopy(self.payload)
        current["components"] = []
        self.assertEqual(len(apply_outline(self.row, current, draft=True)["components"]), 2)
        self.assertEqual(len(apply_outline(self.row, current)["components"]), 0)
        self.assertEqual(frozen_component(self.row, "c2", draft=True)["quiz"]["questions"][0]["id"], 1)
        self.assertFalse(LmsAttempt.objects.exists())

    def test_frozen_quiz_answers_are_not_in_review_output(self):
        from apps.catalog.lms_overrides import editor, save

        quiz = editor(self.row, "c2")
        save(
            source_id=self.row.pk,
            expected_version=0,
            scope="component",
            target_id="c2",
            mode="freeze",
            source_fingerprint=quiz["source_fingerprint"],
        )
        self.client.force_login(self.staff)
        result = self.client.get(f"/api/v1/console/lms-sources/{self.row.pk}/review")
        self.assertEqual(result.status_code, 200, result.content)
        self.assertNotIn("isCorrect", result.content.decode())
        self.assertNotIn("snapshot", result.content.decode())
        save(source_id=self.row.pk, expected_version=1, scope="component", target_id="c2", mode="follow")
        self.row.refresh_from_db()
        self.assertEqual(self.row.mapping_info["review_workspace"]["pending_content"], {})

    def test_activity_edit_conflict_cannot_freeze_another_source_revision(self):
        from apps.catalog.lms_overrides import editor, save

        initial = editor(self.row, "c1")
        self.payload["components"][0]["title"] = "Changed in LMS"
        with self.assertRaises(ServiceError) as rejected:
            save(
                source_id=self.row.pk,
                expected_version=0,
                scope="component",
                target_id="c1",
                mode="freeze",
                source_fingerprint=initial["source_fingerprint"],
            )
        self.assertEqual(rejected.exception.code, "activity_changed")

    def test_add_local_course_creates_weeks_and_excludes_source_references(self):
        self.client.force_login(self.staff)
        result = self.client.post(
            "/api/v1/console/courses/company",
            json.dumps({"title": "Our weekly course", "initial_weeks": 3}),
            content_type="application/json",
        )
        self.assertEqual(result.status_code, 200, result.content)
        from apps.catalog.models import Course

        created = Course.objects.get(pk=result.json()["id"])
        self.assertEqual(
            list(
                created.versions.get(number=1).sections.order_by("position").values_list("title", flat=True)
            ),
            ["Week 1", "Week 2", "Week 3"],
        )
        rows = self.client.get("/api/v1/console/courses", {"origin": "local"}).json()
        self.assertEqual([r["id"] for r in rows["items"]], [str(created.pk)])

    def test_course_setup_draft_preserves_public_details_and_permissions(self):
        from apps.catalog import lms_course_setup
        from apps.catalog.models import CourseInstructor
        from apps.identity.models import InstructorProfile

        teacher = User.objects.create_user("setup-coach@example.test", "x", full_name="Course Coach")
        InstructorProfile.objects.create(user=teacher, status="approved", public_slug="setup-coach")
        state = lms_review.workspace(self.row)
        data = deepcopy(state["data"])
        data["cash_price"] = "free"
        data["presentation"]["setup"].update(
            level="beginner",
            language="ar",
            outcomes=["Apply the method"],
            access_days=90,
            coach_required=True,
            team=[{"user_id": str(teacher.pk), "role": "coach", "can_edit": False}],
        )
        previous = self.row.course.language
        saved = self.save(presentation=data["presentation"])
        self.row.course.refresh_from_db()
        self.assertEqual(self.row.course.language, previous)
        self.assertFalse(CourseInstructor.objects.filter(course=self.row.course, user=teacher).exists())
        with patch("apps.catalog.lms_readiness.review", return_value=([], None)):
            lms_review.publish(
                source_id=self.row.pk,
                expected_version=saved["version"],
                actor=self.staff,
                reason="Reviewed details",
            )
        self.row.refresh_from_db()
        self.row.course.refresh_from_db()
        self.assertEqual(self.row.course.language, "ar")
        self.assertEqual(self.row.course.outcomes, ["Apply the method"])
        self.assertEqual(self.row.course.access_days, 90)
        link = CourseInstructor.objects.get(course=self.row.course, user=teacher)
        self.assertTrue(link.is_visible)
        self.assertFalse(link.can_edit)
        self.assertEqual(lms_course_setup.public_team(self.row)[0]["role"], "coach")

    def test_home_publication_blocks_missing_setup_without_partial_changes(self):
        state = lms_review.workspace(self.row)
        presentation = {**state["data"]["presentation"], "featured": True}
        saved = self.save(presentation=presentation)
        with self.assertRaises(ServiceError) as error:
            lms_review.publish(
                source_id=self.row.pk, expected_version=saved["version"], actor=self.staff, reason="Review"
            )
        self.assertEqual(error.exception.code, "home_setup_incomplete")
        self.row.refresh_from_db()
        self.assertFalse(self.row.is_public)
        self.assertFalse(self.row.featured)

    def test_promoting_and_removing_managed_team_restores_original_link_permissions(self):
        from apps.catalog import lms_course_setup, lms_tutors
        from apps.catalog.models import CourseInstructor
        from apps.identity.models import InstructorProfile

        teacher = User.objects.create_user("promoted-coach@example.test", "x")
        InstructorProfile.objects.create(user=teacher, status="approved")
        link = CourseInstructor.objects.create(
            course=self.row.course, user=teacher, can_edit=False, is_visible=False, revenue_share_bps=2400
        )
        details = lms_course_setup.current(self.row)
        details["team"] = [{"user_id": str(teacher.pk), "role": "coach", "can_edit": False}]
        lms_course_setup.apply(self.row, details)
        lms_tutors.assign(self.row, str(teacher.pk))
        details["team"] = []
        lms_course_setup.apply(self.row, details)
        link.refresh_from_db()
        self.assertTrue(link.can_edit)
        self.assertTrue(link.is_visible)
        lms_tutors.assign(self.row, None)
        link.refresh_from_db()
        self.assertFalse(link.can_edit)
        self.assertFalse(link.is_visible)
        self.assertEqual(link.revenue_share_bps, 2400)

    def test_review_listing_loads_content_relations_without_follow_up_queries(self):
        with self.assertNumQueries(1):
            row = lms_review.listing(self.row.pk)
            self.assertIsNotNone(row.connection.source_id)
            self.assertIsNotNone(row.latest_revision.fingerprint)
            self.assertIsNotNone(row.course.title)
