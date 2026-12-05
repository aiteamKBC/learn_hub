"""Bunny eligibility, incremental reads and destination-only editing boundaries."""

import json
import os
from copy import deepcopy
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from django.http import Http404
from django.utils import timezone

from apps.catalog import (
    lms_bunny,
    lms_component_edits,
    lms_overrides,
    lms_review,
    lms_review_preview,
    lms_tutors,
)
from apps.catalog.lms_offer_models import LmsTokenOffer
from apps.catalog.models import CourseInstructor
from apps.identity.models import InstructorProfile, User
from apps.learning.lms_models import LmsAttempt
from apps.learning.lms_services import _check_local_removal
from core.errors import ServiceError
from core.tests.base import SchemaTransactionTestCase

from . import test_lms_review as fixture

GUID = "11111111-1111-1111-1111-111111111111"


class BunnyAdminTests(SchemaTransactionTestCase):
    setUp = fixture.LmsReviewTests.setUp
    source = fixture.LmsReviewTests.source

    def test_provider_verification_uses_exact_marker_and_nonempty_collection(self):
        self.row.mapping_info["unrelated"] = {"keep": True}
        self.row.save(update_fields=["mapping_info"])
        items = [
            {
                "library_id": "798153",
                "collection_id": GUID,
                "video_count": 5,
                "name": "Different title [Module:" + lms_bunny.marker("m1") + "]",
            },
            {
                "library_id": "796471",
                "collection_id": GUID,
                "video_count": 0,
                "name": "Empty [Module:" + lms_bunny.marker("m1") + "]",
            },
        ]
        with patch.object(lms_bunny, "read_collections", return_value=items):
            result = lms_bunny.refresh(source_id=self.row.connection.source_id)
        self.row.refresh_from_db()
        self.assertEqual(result["bunny_qualified_courses"], 1)
        self.assertEqual(self.row.mapping_info["unrelated"], {"keep": True})
        self.assertEqual(len(self.row.mapping_info["bunny_verification"]["collections"]), 1)
        with patch.object(
            lms_bunny, "read_collections", return_value=[{**items[0], "name": "Source course"}]
        ):
            lms_bunny.refresh(source_id=self.row.connection.source_id)
        self.row.refresh_from_db()
        self.assertFalse(lms_bunny.eligible(self.row))

    def test_provider_failure_preserves_last_proof_and_never_writes_to_bunny(self):
        old = deepcopy(self.row.mapping_info)
        requests = []

        def handler(request):
            requests.append(request)
            return httpx.Response(401)

        with patch.dict(
            os.environ,
            {"BUNNY_STREAM_API_KEY": "synthetic-api", "BUNNY_LIVE_STREAM_API_KEY": "synthetic-live"},
        ):
            with httpx.Client(transport=httpx.MockTransport(handler)) as client:
                with self.assertRaises(ServiceError):
                    lms_bunny.refresh(source_id=self.row.connection.source_id, client=client)
        self.row.refresh_from_db()
        self.assertEqual(self.row.mapping_info, old)
        self.assertEqual([r.method for r in requests], ["GET"])

    def test_catalogue_and_facets_exclude_unqualified_and_placeholder_records(self):
        self.row.source_metadata.update(
            programme_name="text",
            cohort_id="co1",
            cohort_name="Nov 2026",
            group_id="g1",
            group_name="Group A",
        )
        self.row.save(update_fields=["source_metadata"])
        self.client.force_login(self.staff)
        base = "/api/v1/console/lms-catalogue"
        with patch(
            "apps.learning.lms_services.read_live", side_effect=AssertionError("Catalogue read content")
        ):
            response = self.client.get(base)
            self.assertEqual(response.status_code, 200, response.content)
            self.assertEqual(response.json()["total"], 1)
            facets = self.client.get(base + "/facets").json()
        self.assertEqual(facets["programmes"], [])
        self.assertEqual(facets["cohorts"][0]["label"], "Nov 2026")
        self.row.mapping_info["bunny_verification"]["eligible"] = False
        self.row.save(update_fields=["mapping_info"])
        self.assertEqual(self.client.get(base).json()["total"], 0)
        self.assertEqual(self.client.get(base + "/facets").json()["groups"], [])

    def test_summary_week_reads_do_not_fetch_components_or_private_answers(self):
        def headers_only(row, component_id=None, **kwargs):
            self.assertIsNone(component_id, "A header opened a full activity")
            return {"payload": deepcopy(self.payload)}

        self.client.force_login(self.staff)
        base = f"/api/v1/console/lms-sources/{self.row.pk}/review"
        with patch("apps.learning.lms_services.read_live", side_effect=headers_only):
            summary = self.client.get(base + "/summary")
            self.assertEqual(summary.status_code, 200, summary.content)
            self.assertEqual(summary.json()["activities"], [])
            self.assertEqual(summary.json()["data"]["components"], [])
            self.assertEqual(summary.json()["weeks"][0]["component_count"], 2)
            week = self.client.get(base + "/weeks/w1")
            self.assertEqual(week.status_code, 200, week.content)
            self.assertEqual(len(week.json()["activities"]), 2)
            self.assertNotIn("isCorrect", week.content.decode())
            self.assertNotIn("Original lesson", week.content.decode())

    def test_partial_price_edit_retains_unopened_activity_prices_and_stages(self):
        LmsTokenOffer.objects.create(
            source_course=self.row,
            course=self.row.course,
            title="Quiz",
            component_ids=["c2"],
            token_price=9,
            is_active=True,
        )
        stage = LmsTokenOffer.objects.create(
            source_course=self.row,
            course=self.row.course,
            title="Stage",
            component_ids=["c1", "c2"],
            token_price=15,
            is_active=True,
        )
        state = lms_review.workspace(self.row)
        data = lms_review.compact(state)["data"]
        data["components"] = [{"component_id": "c1", "token_price": 3, "estimated_minutes": 7}]
        saved = lms_review.save_draft(
            source_id=self.row.pk,
            expected_version=state["version"],
            base_signature=state["base_signature"],
            source_fingerprint=state["source_fingerprint"],
            data=data,
            partial_prices=True,
        )
        prices = {p["component_id"]: p for p in saved["data"]["components"]}
        self.assertEqual(prices["c2"]["token_price"], 9)
        self.assertEqual(prices["c1"]["token_price"], 3)
        self.assertEqual(saved["data"]["bundles"][0]["offer_id"], str(stage.pk))
        self.assertEqual(LmsTokenOffer.objects.get(pk=stage.pk).token_price, 15)

    def test_visibility_is_private_and_needs_no_activity_fetch(self):
        def headers_only(row, component_id=None, **kwargs):
            self.assertIsNone(component_id)
            return {"payload": deepcopy(self.payload)}

        with patch("apps.learning.lms_services.read_live", side_effect=headers_only):
            result = lms_overrides.save(
                source_id=self.row.pk,
                expected_version=0,
                scope="component",
                target_id="c1",
                mode="protect",
                hidden=True,
            )
        self.row.refresh_from_db()
        self.assertTrue(result["activities"][0]["hidden"])
        self.assertFalse(
            lms_overrides.apply_component(self.row, self.payload["components"][0])["local_hidden"]
        )
        self.assertTrue(
            lms_overrides.apply_component(self.row, self.payload["components"][0], draft=True)["local_hidden"]
        )

    def test_quiz_edit_grades_locally_and_source_object_remains_unchanged(self):
        original = deepcopy(self.payload)
        editor = lms_overrides.editor(self.row, "c2")
        question = editor["questions"][0]
        question["text"] = "<p>Our question</p>"
        question["answers"][0]["is_correct"] = False
        question["answers"][1]["is_correct"] = True
        lms_overrides.save(
            source_id=self.row.pk,
            expected_version=0,
            scope="component",
            target_id="c2",
            mode="protect",
            source_fingerprint=editor["source_fingerprint"],
            question_edits=[question],
            settings={"passMarkPercentage": 80},
        )
        self.row.refresh_from_db()
        view = lms_review_preview.component(self.row.pk, "c2")
        self.assertNotIn("isCorrect", json.dumps(view, default=str))
        result = lms_review_preview.try_quiz(
            self.row.pk, "c2", answers={"1": 12}, fingerprint=view["quiz_fingerprint"]
        )
        self.assertTrue(result["passed"])
        self.assertFalse(result["saved_attempt"])
        self.assertEqual(LmsAttempt.objects.count(), 0)
        later = lms_overrides.editor(self.row, "c2")
        lms_overrides.save(
            source_id=self.row.pk,
            expected_version=1,
            scope="component",
            target_id="c2",
            mode="protect",
            source_fingerprint=later["source_fingerprint"],
            title="Renamed quiz",
        )
        self.row.refresh_from_db()
        self.assertEqual(lms_overrides.editor(self.row, "c2")["questions"][0]["text"], "<p>Our question</p>")
        self.assertEqual(self.payload, original)

    def test_unchanged_duplicate_quiz_ids_are_rejected(self):
        quiz = self.payload["quizzes"][0]
        questions = lms_overrides.editor(self.row, "c2")["questions"]
        with self.assertRaises(ServiceError):
            lms_component_edits.quiz_patches(quiz, questions * 2)
        question = deepcopy(questions[0])
        question["answers"].append(question["answers"][0])
        with self.assertRaises(ServiceError):
            lms_component_edits.quiz_patches(quiz, [question])

    def test_local_remove_keeps_old_access_and_blocks_new_access(self):
        now = timezone.now()
        item = {"local_removed": True, "local_removed_at": now.isoformat()}
        self.assertEqual(
            _check_local_removal(SimpleNamespace(granted_at=now - timedelta(days=1)), item), item
        )
        with self.assertRaises(ServiceError):
            _check_local_removal(SimpleNamespace(granted_at=now + timedelta(seconds=1)), item)
        self.assertEqual(_check_local_removal(SimpleNamespace(review_workspace=True), item), item)

    def test_tutor_assignment_uses_real_permissions_and_preserves_financial_links(self):
        first = User.objects.create_user("tutor-a@example.test", "x", full_name="Tutor A")
        second = User.objects.create_user("tutor-b@example.test", "x", full_name="Tutor B")
        for user in (first, second):
            InstructorProfile.objects.create(user=user, status="approved", public_slug=str(user.pk))
        existing = CourseInstructor.objects.create(
            course=self.row.course, user=second, revenue_share_bps=4000, is_visible=True, can_edit=False
        )
        lms_tutors.assign(self.row, str(first.pk))
        owned = CourseInstructor.objects.get(course=self.row.course, user=first)
        self.assertTrue(owned.can_edit)
        self.assertTrue(owned.is_visible)
        lms_tutors.assign(self.row, str(second.pk))
        owned.refresh_from_db()
        existing.refresh_from_db()
        self.assertFalse(owned.can_edit)
        self.assertFalse(owned.is_visible)
        self.assertEqual(existing.revenue_share_bps, 4000)
        self.assertTrue(existing.can_edit)
        self.assertTrue(existing.is_visible)
        lms_tutors.assign(self.row, None)
        existing.refresh_from_db()
        self.assertFalse(existing.can_edit)
        self.assertTrue(existing.is_visible)
        self.assertEqual(existing.revenue_share_bps, 4000)

    def test_unapproved_tutor_and_nonstaff_editor_are_rejected(self):
        InstructorProfile.objects.create(user=self.learner, status="pending")
        with self.assertRaises(Http404):
            lms_tutors.validate(self.learner.pk)
        self.client.force_login(self.learner)
        for suffix in ("summary", "weeks/w1", "activities/c2/edit", "delivery?component=c1"):
            self.assertEqual(
                self.client.get(f"/api/v1/console/lms-sources/{self.row.pk}/review/{suffix}").status_code, 403
            )
        self.assertEqual(self.client.get("/api/v1/console/lms-tutors").status_code, 403)

    def test_teams_links_accept_only_real_https_hosts(self):
        safe = "https://teams.microsoft.com/l/meetup-join/session"
        self.assertEqual(lms_review_preview.safe_join_url(safe), safe)
        for uri in (
            "https://teams.microsoft.com.evil.test/x",
            "javascript:alert(1)",
            "https://user:pass@teams.microsoft.com/x",
            "http://teams.microsoft.com/x",
        ):
            self.assertIsNone(lms_review_preview.safe_join_url(uri))

    def test_bunny_signer_is_scoped_get_only_and_does_not_leak_keys(self):
        requests = []

        def handler(request):
            requests.append(request)
            return httpx.Response(200, json={"guid": GUID, "videoLibraryId": 798153, "status": 4})

        client = httpx.Client(transport=httpx.MockTransport(handler))
        with patch.dict(
            os.environ,
            {"BUNNY_STREAM_API_KEY": "synthetic-api", "BUNNY_STREAM_TOKEN_KEY": "synthetic-private-token"},
        ):
            with patch.object(lms_bunny.httpx, "Client", return_value=client):
                result = lms_bunny.playback(f"https://iframe.mediadelivery.net/embed/798153/{GUID}")
        self.assertEqual(result["kind"], "bunny_embed")
        self.assertIn("token=", result["url"])
        self.assertNotIn("synthetic", json.dumps(result))
        self.assertEqual([r.method for r in requests], ["GET"])
        self.assertIsNone(lms_bunny.playback(f"https://evil.test/embed/798153/{GUID}"))
        self.assertIsNone(lms_bunny.playback(f"https://iframe.mediadelivery.net/embed/123/{GUID}"))

    def test_unqualified_course_cannot_publish_even_if_source_material_is_ready(self):
        from apps.catalog.lms_management import publish

        self.row.mapping_info["bunny_verification"]["eligible"] = False
        self.row.save(update_fields=["mapping_info"])
        with patch("apps.catalog.lms_readiness.review", return_value=([], None)):
            with self.assertRaises(ServiceError) as blocked:
                publish(self.row, visible=True, actor=self.staff)
        self.assertEqual(blocked.exception.code, "bunny_course_required")

    def test_four_categories_follow_actual_dates_and_recording_facts(self):
        from datetime import datetime
        from zoneinfo import ZoneInfo

        from apps.platform.console.lms_catalogue import catalogue_row

        today = datetime.now(ZoneInfo("Europe/London")).date()

        def iso(days):
            return (today + timedelta(days=days)).isoformat()

        common = {"component_count": 2, "unready_recording_count": 0}
        for fields, expected in [
            ({"teaching_start_date": iso(3), "last_live_date": iso(30), "end_date": iso(31)}, "future"),
            ({"teaching_start_date": iso(-10), "last_live_date": iso(5), "end_date": iso(8)}, "mix"),
            ({"teaching_start_date": iso(-30), "last_live_date": iso(-8), "end_date": iso(-1)}, "recorded"),
            ({"teaching_start_date": "", "last_live_date": "", "end_date": ""}, "review"),
        ]:
            self.row.source_metadata = {**common, **fields}
            self.assertEqual(catalogue_row(self.row)["activity_status"], expected)
        self.row.source_metadata = {**common, "end_date": iso(-1), "unready_recording_count": 1}
        self.assertEqual(catalogue_row(self.row)["activity_status"], "recorded")

    def test_delivery_only_returns_requested_component_and_safe_join_link(self):
        payload = {
            "module": {"id": "m1", "group_id": "g1", "cohort_id": "co1"},
            "schedule_module_id": "m1",
            "occurrences": [],
        }
        for component, number in [("c1", 1), ("c2", 2)]:
            payload["occurrences"].append(
                {
                    "id": f"session-{number}",
                    "series_id": "series",
                    "session_number": number,
                    "start_at": (timezone.now() + timedelta(days=2)).isoformat(),
                    "end_at": (timezone.now() + timedelta(days=2, hours=1)).isoformat(),
                    "timezone": "GMT Standard Time",
                    "status": "scheduled",
                    "join_url": "https://teams.microsoft.com/l/meeting",
                    "component_ids": [component],
                    "recordings": [],
                }
            )
        with patch("apps.learning.lms_delivery.source_delivery", return_value=payload):
            result = lms_review_preview.delivery(self.row.pk, "mix", "c1")
        self.assertEqual(len(result["sessions"]), 1)
        self.assertEqual(result["sessions"][0]["component_ids"], ["c1"])
        self.assertTrue(result["sessions"][0]["can_join"])
        self.assertEqual(result["sessions"][0]["join_url"], "https://teams.microsoft.com/l/meeting")

    def test_structured_source_overview_never_displays_raw_dictionary(self):
        from apps.catalog.lms_metadata import overview

        self.assertEqual(
            overview(
                {
                    "module_overview": "{'summary': '', 'instructor': {'bio': ''}}",
                    "description": "<p>A readable course.</p>",
                }
            ),
            "<p>A readable course.</p>",
        )
        self.assertIn(
            "Our summary",
            overview(
                {
                    "module_overview": {
                        "summary": "<p>Our summary</p>",
                        "descriptionSections": [{"heading": "Topics", "content": "<p>Content</p>"}],
                    }
                }
            ),
        )
        self.assertEqual(overview({"module_overview": "{'schemaVersion': 2}"}), "")

    def test_hidden_or_removed_activities_cannot_be_sold_through_old_offer_api(self):
        from apps.catalog.lms_selection import validate_ids

        for flag in ("local_hidden", "local_removed"):
            outline = deepcopy(self.payload)
            outline["components"][0][flag] = True
            with self.assertRaises(ServiceError):
                validate_ids(["c1"], outline)

    def test_file_grant_reuses_selected_activity_and_signs_only_selected_resource(self):
        from .test_lms_mirror import CONFIG

        self.payload["components"][0]["assets"] = [
            {"id": "a1", "kind": "reading", "uri": "https://source.test/one.pdf"},
            {"id": "a2", "kind": "reading", "uri": "https://source.test/two.pdf"},
        ]
        with patch("apps.catalog.lms_review_preview.SourceConfig.from_env", return_value=CONFIG):
            with patch("apps.catalog.lms_review_preview.LiveSource") as reader:
                selected = reader.return_value.__enter__.return_value
                selected.media.return_value = {
                    "url": "https://source.test/signed-one.pdf",
                    "kind": "reading",
                    "expires_at": "2030-01-01",
                }
                result = lms_review_preview.media(self.row.pk, "c1", "a1")
        selected.media.assert_called_once_with("m1", "c1", "a1")
        self.assertEqual(result["url"], "https://source.test/signed-one.pdf")

    def test_bunny_grant_rechecks_current_source_file_before_signing(self):
        current = {
            "assets": [
                {"id": "a1", "kind": "video", "uri": f"https://iframe.mediadelivery.net/embed/798153/{GUID}"}
            ]
        }
        with patch(
            "apps.catalog.lms_review_preview.lms_services.component_for",
            side_effect=[current, {"assets": []}],
        ) as fetch:
            with patch("apps.catalog.lms_bunny.playback") as signer:
                with self.assertRaises(ServiceError):
                    lms_review_preview.media(self.row.pk, "c1", "a1")
        signer.assert_not_called()
        self.assertEqual(fetch.call_args.kwargs, {"refresh": True})

    def test_removed_activity_stays_in_old_paid_learning_but_not_new_learning(self):
        from apps.learning import lms_services
        from apps.learning.lms_models import LmsAccess

        now = timezone.now()
        self.row.mapping_info["content_overrides"] = {
            "component:c1": {"mode": "protect", "removed": True, "removed_at": now.isoformat()}
        }
        self.row.save(update_fields=["mapping_info"])
        old = LmsAccess.objects.create(
            user=self.learner,
            source_course=self.row,
            revision=self.row.latest_revision,
            grant_key="old-paid",
            granted_at=now - timedelta(days=1),
        )
        fresh = LmsAccess.objects.create(
            user=self.staff,
            source_course=self.row,
            revision=self.row.latest_revision,
            grant_key="new-paid",
            granted_at=now + timedelta(seconds=1),
        )
        old_ids = {c["id"] for w in lms_services.player(old)["weeks"] for c in w["components"]}
        fresh_ids = {c["id"] for w in lms_services.player(fresh)["weeks"] for c in w["components"]}
        self.assertIn("c1", old_ids)
        self.assertNotIn("c1", fresh_ids)

    def test_resaving_quiz_inside_frozen_week_retains_earlier_local_questions(self):
        lms_overrides.save(
            source_id=self.row.pk, expected_version=0, scope="week", target_id="w1", mode="freeze"
        )
        self.row.refresh_from_db()
        edit = lms_overrides.editor(self.row, "c2")
        questions = edit["questions"]
        questions[0]["text"] = "Our frozen-week question"
        lms_overrides.save(
            source_id=self.row.pk,
            expected_version=1,
            scope="component",
            target_id="c2",
            mode="protect",
            source_fingerprint=edit["source_fingerprint"],
            question_edits=questions,
        )
        self.row.refresh_from_db()
        edit = lms_overrides.editor(self.row, "c2")
        lms_overrides.save(
            source_id=self.row.pk,
            expected_version=2,
            scope="component",
            target_id="c2",
            mode="protect",
            source_fingerprint=edit["source_fingerprint"],
            title="Renamed frozen-week quiz",
            question_edits=edit["questions"],
        )
        self.row.refresh_from_db()
        self.assertEqual(
            lms_overrides.editor(self.row, "c2")["questions"][0]["text"], "Our frozen-week question"
        )

    def test_local_duration_in_minutes_overrides_source_seconds_without_rounding_to_zero(self):
        item = {"settings": {"durationSeconds": 900}, "quiz": deepcopy(self.payload["quizzes"][0])}
        patched = lms_component_edits.apply(item, {"settings": {"durationMinutes": 0.5}})
        self.assertEqual(lms_review.duration(patched), 30)
        from apps.learning.lms_services import _duration

        self.assertEqual(_duration(patched["quiz"]), 30)
        self.assertEqual(item["settings"]["durationSeconds"], 900)

    def test_readiness_ignores_excluded_activities_without_fetching_their_bodies(self):
        from apps.catalog.lms_readiness import review

        payload = deepcopy(self.payload)
        payload["components"][0]["has_body"] = True
        payload["components"][1].update(type="assignment", local_hidden=True)
        with patch("apps.learning.lms_services.content_outline", return_value=payload):
            with patch(
                "apps.catalog.lms_live.read_live", side_effect=AssertionError("Hidden activity was fetched")
            ):
                errors, _ = review(self.row, self.row.latest_revision)
        self.assertEqual(errors, [])
        self.assertEqual(len(payload["components"]), 2)
        payload["components"][0]["local_removed"] = True
        with patch("apps.learning.lms_services.content_outline", return_value=payload):
            errors, _ = review(self.row, self.row.latest_revision)
        self.assertIn("empty_curriculum", errors)

    def test_native_bunny_assets_pass_publication_checks_only_for_known_valid_libraries(self):
        from core.lms_content import bunny_reference, media_supported

        good = f"https://iframe.mediadelivery.net/embed/798153/{GUID}"
        self.assertTrue(media_supported(good, "video"))
        self.assertEqual(bunny_reference(good), ("798153", GUID))
        for uri in [
            good.replace("798153", "123"),
            good.replace("iframe.mediadelivery.net", "evil.test"),
            good.replace(GUID, "-" * 36),
            good.replace("https:", "http:"),
            good.replace(".net/", ".net:9000/"),
        ]:
            self.assertFalse(media_supported(uri, "video"))

    def test_document_preview_cache_remains_scoped_and_does_not_copy_curriculum(self):
        from django.core.cache import cache

        from apps.catalog import lms_documents

        from .test_lms_mirror import CONFIG

        self.payload["components"][0]["assets"] = [
            {
                "id": "ppt-a",
                "kind": "powerpoint",
                "uri": "https://files.blob.core.windows.net/materials/presentation.pptx",
            }
        ]
        before = deepcopy(self.row.mapping_info)
        with (
            patch("apps.catalog.lms_review_preview.SourceConfig.from_env", return_value=CONFIG),
            patch("apps.catalog.lms_review_preview.LiveSource") as reader,
        ):
            reader.return_value.__enter__.return_value.media.return_value = {
                "url": "https://files.blob.core.windows.net/materials/signed.pptx",
                "kind": "powerpoint",
                "expires_at": "2030-01-01",
            }
            with patch.object(
                lms_documents, "read_file", return_value=(b"%PDF-content", "application/pdf")
            ) as download:
                first = lms_documents.prepare(self.row.pk, "c1", "ppt-a")
                second = lms_documents.prepare(self.row.pk, "c1", "ppt-a")
        self.assertEqual(first["url"], second["url"])
        download.assert_called_once()
        self.assertEqual(lms_documents.pdf(self.row.pk, "c1", "ppt-a"), b"%PDF-content")
        self.row.refresh_from_db()
        self.assertEqual(self.row.mapping_info, before)
        self.payload["components"][0]["assets"][0]["uri"] = (
            "https://files.blob.core.windows.net/materials/new-version.pptx"
        )
        _, _, new_key = lms_documents.selected(self.row.pk, "c1", "ppt-a")
        self.assertIsNone(cache.get(new_key))
        with self.assertRaises(ServiceError):
            lms_documents.prepare(self.row.pk, "c2", "ppt-a")

    def test_office_previews_reject_arbitrary_hosts_and_encrypted_or_macro_archives(self):
        import io
        from zipfile import ZipFile

        from apps.catalog import lms_documents

        self.assertTrue(
            lms_documents.safe_storage_url("https://course-files.s3.eu-west-2.amazonaws.com/slide.pptx")
        )
        for uri in (
            "http://localhost/private",
            "https://127.0.0.1/a",
            "https://source.test/a",
            "https://files.blob.core.windows.net.evil.test/a",
            "https://user:password@files.blob.core.windows.net/a",
            "https://files.blob.core.windows.net:9000/a",
        ):
            self.assertFalse(lms_documents.safe_storage_url(uri))
        data = io.BytesIO()
        with ZipFile(data, "w") as package:
            package.writestr("ppt/presentation.xml", "<presentation />")
            package.writestr("ppt/vbaProject.bin", b"blocked")
        with self.assertRaises(ServiceError):
            lms_documents.extension(data.getvalue(), "application/zip", "powerpoint")

    def test_document_download_limit_is_checked_before_conversion(self):
        from apps.catalog import lms_documents

        with patch.object(lms_documents, "MAX_INPUT", 16):
            client = httpx.Client(
                transport=httpx.MockTransport(lambda request: httpx.Response(200, content=b"A" * 32))
            )
            with patch.object(lms_documents.httpx, "Client", return_value=client):
                with self.assertRaises(ServiceError) as blocked:
                    lms_documents.read_file("https://files.blob.core.windows.net/materials/a.pptx")
        self.assertEqual(blocked.exception.code, "document_too_large")

    def test_document_download_without_length_stays_bounded_and_closes_stream(self):
        from apps.catalog import lms_documents

        class UnknownLength(httpx.SyncByteStream):
            closed = False

            def __iter__(self):
                for _ in range(4):
                    yield b"A" * (64 * 1024)
                raise AssertionError("An oversized download must stop reading")

            def close(self):
                self.closed = True

        stream = UnknownLength()
        client = httpx.Client(
            transport=httpx.MockTransport(lambda request: httpx.Response(200, stream=stream))
        )
        with (
            patch.object(lms_documents, "MAX_INPUT", 128 * 1024),
            patch.object(lms_documents.httpx, "Client", return_value=client),
            self.assertRaises(ServiceError) as blocked,
        ):
            lms_documents.read_file("https://files.blob.core.windows.net/materials/a.pptx")
        self.assertEqual(blocked.exception.code, "document_too_large")
        self.assertTrue(stream.closed)

    def test_authenticated_pdf_preview_supports_ranges_and_rejects_nonstaff(self):
        base = f"/api/v1/console/lms-sources/{self.row.pk}/review/activities/c1/assets/a1"
        self.client.force_login(self.staff)
        with patch("apps.catalog.lms_documents.pdf", return_value=b"%PDF-test-payload"):
            response = self.client.get(base + "/preview.pdf", HTTP_RANGE="bytes=0-4")
            self.assertEqual(response.status_code, 206, response.content)
            self.assertEqual(response.content, b"%PDF-")
            self.assertEqual(response["Content-Type"], "application/pdf")
            self.assertEqual(response["X-Frame-Options"], "SAMEORIGIN")
            self.assertEqual(
                self.client.get(base + "/preview.pdf", HTTP_RANGE="bytes=999-1000").status_code, 416
            )
        self.client.force_login(self.learner)
        with patch("apps.catalog.lms_documents.pdf") as file_access:
            self.assertEqual(self.client.get(base + "/preview.pdf").status_code, 403)
            self.assertEqual(self.client.get(base + "/document-preview").status_code, 403)
        file_access.assert_not_called()

    def test_learner_pdf_rechecks_owner_revocation_and_current_asset_on_cache_hits(self):
        from django.utils import timezone

        from apps.learning.lms_models import LmsAccess, LmsProgress

        access = LmsAccess.objects.create(
            user=self.learner,
            source_course=self.row,
            revision=self.row.latest_revision,
            granted_at=timezone.now(),
            grant_key="document-test",
        )
        self.payload["components"][0]["assets"] = [
            {"id": "ppt-a", "kind": "powerpoint", "uri": "/curriculum_api/curriculum/uploads/slides.pptx"}
        ]
        base = f"/api/v1/learning/lms/{access.pk}/components/c1/assets/ppt-a"
        self.client.force_login(self.learner)
        with (
            patch("apps.learning.lms_services.authorised_media", return_value={"url": "https://source.test"}),
            patch(
                "apps.catalog.lms_documents.read_file", return_value=(b"%PDF-test", "application/pdf")
            ) as read,
        ):
            prepared = self.client.get(base + "/document-preview")
            self.assertEqual(prepared.status_code, 200, prepared.content)
            self.assertEqual(prepared.json()["url"], base + "/preview.pdf")
            for requested, expected in (("bytes=0-4", b"%PDF-"), ("bytes=-4", b"test")):
                response = self.client.get(base + "/preview.pdf", HTTP_RANGE=requested)
                self.assertEqual(response.status_code, 206)
                self.assertEqual(response.content, expected)
                self.assertEqual(response["X-Frame-Options"], "SAMEORIGIN")
            self.assertEqual(read.call_count, 1)
            self.client.force_login(self.staff)
            self.assertEqual(self.client.get(base + "/preview.pdf").status_code, 404)
            self.client.force_login(self.learner)
            self.payload["components"][0]["assets"] = []
            self.assertEqual(self.client.get(base + "/preview.pdf").status_code, 404)
            access.status = "revoked"
            access.save(update_fields=["status"])
            self.assertEqual(self.client.get(base + "/preview.pdf").status_code, 403)
            self.assertEqual(read.call_count, 1)
        self.assertFalse(LmsProgress.objects.filter(access=access).exists())
        self.assertFalse(LmsAttempt.objects.filter(access=access).exists())

    def test_incomplete_provider_file_references_block_publication_and_preview(self):
        from apps.catalog.lms_live import inspect_outline
        from apps.catalog.lms_review_preview import media
        from core.lms_content import media_supported

        for uri in (
            "https://view.officeapps.live.com/op/embed.aspx",
            "https://kentbusinesscollege.org/wp-json/kbc-lms/v1/material/123/embed",
        ):
            self.payload["components"][0]["assets"] = [{"id": "broken", "kind": "external_link", "uri": uri}]
            self.assertFalse(media_supported(uri, "external_link"))
            self.assertIn("source_reference_incomplete:c1", inspect_outline(self.payload))
            with self.assertRaises(ServiceError) as blocked:
                media(self.row.pk, "c1", "broken")
            self.assertEqual(blocked.exception.code, "source_reference_incomplete")
        self.assertTrue(media_supported("https://www.pmi.org/learning", "external_link"))

    def test_typed_legacy_office_file_uses_the_granted_type_and_rejects_other_external_urls(self):
        from apps.catalog import lms_documents

        self.payload["components"][0]["assets"] = [
            {
                "id": "legacy-file",
                "kind": "external_link",
                "uri": "https://kentbusinesscollege.org/wp-json/kbc-lms/v1/material/12/view?attachment_id=34",
            }
        ]
        with (
            patch(
                "apps.catalog.lms_review_preview.media",
                return_value={
                    "url": "https://kentbusinesscollege.org/wp-content/uploads/slides.ppt",
                    "kind": "powerpoint",
                },
            ),
            patch.object(
                lms_documents,
                "read_file",
                return_value=(bytes.fromhex("d0cf11e0a1b11ae1"), "application/octet-stream"),
            ),
            patch.object(lms_documents, "convert", return_value=b"%PDF-preview") as converter,
        ):
            lms_documents.prepare(self.row.pk, "c1", "legacy-file")
            self.assertEqual(converter.call_args.args[1], ".ppt")
        self.payload["components"][0]["assets"][0]["uri"] = "https://example.test/notes.docx"
        with self.assertRaises(ServiceError):
            lms_documents.selected(self.row.pk, "c1", "legacy-file")
        self.assertTrue(
            lms_documents.safe_storage_url("https://kentbusinesscollege.org/wp-content/uploads/slides.ppt")
        )
        self.assertFalse(
            lms_documents.safe_storage_url(
                "https://kentbusinesscollege.org/wp-content/uploads/%2e%2e/private"
            )
        )
