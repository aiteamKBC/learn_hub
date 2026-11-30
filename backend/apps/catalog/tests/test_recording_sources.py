"""Imported editions: draft-only, reviewed identity, private images, real catalog reads."""

import base64
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from apps.catalog import recordings, services
from apps.catalog.models import Course, CourseInstructor, Lecture, RecordingSource
from apps.commerce.models import CoursePrice
from apps.identity.models import User
from core.errors import ServiceError
from core.tenancy import tenant_context

from .test_catalog import CatalogTestBase

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aZ1sAAAAASUVORK5CYII="
)


def edition(key="lms-recording:012345abcdef"):
    return {
        "source_key": key,
        "title": "Project planning",
        "description": "<p>A source overview.</p>",
        "module_id": "source-module-1",
        "presenter_name": "Example Lecturer",
        "suggested_year": 2026,
        "year_evidence": "module_start",
        "file_count": 5,
        "ready_count": 4,
        "flags": ["unready_files"],
        "references": [
            {
                "name": "Original collection",
                "library_id": "7",
                "collection_id": "source-collection",
                "kind": "materials",
            }
        ],
        "cover_image": PNG,
        "cover_mime": "image/png",
        "presenter_image": PNG,
        "presenter_mime": "image/png",
    }


class RecordingBundleTest(SimpleTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "cover.png").write_bytes(PNG)
        self.row = {
            "id": "012345abcdef",
            "title": "A real edition",
            "instructor": "Tutor 1",
            "year": "2026",
            "year_confidence": "module_start",
            "files": 2,
            "ready": 1,
            "description": "<script>bad()</script><p>Overview</p>",
            "collections": [],
            "videos": [{"credential": "not part of marketing data"}],
        }
        self.manifest = {
            "covers": {"012345abcdef": {"selected": {"ok": True, "file": "cover.png", "mime": "image/png"}}}
        }

    def read(self):
        (self.root / "recorded-review.json").write_text(
            json.dumps({"versions": [self.row]}), encoding="utf-8"
        )
        (self.root / "image-manifest.json").write_text(json.dumps(self.manifest), encoding="utf-8")
        return recordings.read_bundle(self.root)

    def test_whitelist_images_and_sanitised_text(self):
        row = self.read()[0]
        self.assertEqual(row["presenter_name"], "")
        self.assertEqual(row["suggested_year"], 2026)
        self.assertNotIn("recording_year", row)
        self.assertNotIn("videos", row)
        self.assertNotIn("script", row["description"])
        self.assertEqual(row["cover_image"], PNG)

    def test_image_cannot_escape_review_folder(self):
        self.manifest["covers"]["012345abcdef"]["selected"]["file"] = "../private.png"
        with self.assertRaises(ServiceError):
            self.read()

    def test_html_disguised_as_image_is_rejected(self):
        (self.root / "cover.png").write_bytes(b"<svg onload='bad()'/>")
        with self.assertRaises(ServiceError):
            self.read()

    def test_invalid_file_counts_are_rejected(self):
        self.row["ready"] = 3
        with self.assertRaises(ServiceError):
            self.read()

    def test_portrait_must_match_the_full_lecturer_name(self):
        self.row["instructor"] = "Example Lecturer"
        self.row["instructor_photo"] = {"kind": "public_expert", "name": "Different Lecturer"}
        self.manifest["experts"] = {
            "Different Lecturer": {"ok": True, "file": "cover.png", "mime": "image/png"}
        }
        self.assertEqual(self.read()[0]["presenter_image"], b"")

    def test_import_is_dry_run_without_apply(self):
        self.read()
        with patch("apps.catalog.management.commands.import_lms_recordings.import_editions") as importer:
            call_command("import_lms_recordings", review_dir=self.root)
        importer.assert_not_called()

    def test_apply_requires_exact_target_before_reading_actor(self):
        self.read()
        with self.assertRaises(CommandError):
            call_command("import_lms_recordings", review_dir=self.root, apply=True, expected_database="wrong")


class RecordingSourcesTest(CatalogTestBase):
    def imported(self):
        with tenant_context(user_id=self.staff.id, staff=True):
            recordings.import_editions(entries=[edition()], by=self.staff)
            return RecordingSource.objects.select_related("course").get()

    def ready_source(self, *, reviewed=True, publish=True):
        with tenant_context(user_id=self.staff.id, staff=True):
            course, version = self.full_course(ownership="platform", user=self.staff, slug="real-recording")
            services.update_course(course=course, description="<p>Verified course overview.</p>")
            CourseInstructor.objects.filter(course=course).update(is_visible=False)
            values = edition()
            values.pop("title")
            values.pop("description")
            source = RecordingSource.objects.create(course=course, **values)
            if reviewed:
                recordings.review_source(
                    source_id=source.id,
                    by=self.staff,
                    presenter_name=source.presenter_name,
                    recording_year=2024,
                    confirm=True,
                )
            if publish:
                services.submit(version=version, by=self.staff)
            return source, course, version

    def test_import_drafts_without_fake_users_prices_or_lectures(self):
        before = User.objects.count()
        source = self.imported()
        self.assertEqual(User.objects.count(), before)
        self.assertEqual(source.course.status, "draft")
        self.assertIsNone(source.course.live_version_id)
        self.assertIsNone(source.recording_year)
        self.assertEqual(source.suggested_year, 2026)
        self.assertFalse(source.course.in_subscription or source.course.in_business)
        self.assertFalse(CoursePrice.objects.filter(course=source.course).exists())
        self.assertFalse(Lecture.objects.filter(version__course=source.course).exists())
        self.assertFalse(CourseInstructor.objects.filter(course=source.course, is_visible=True).exists())

    def test_reimport_preserves_staff_edits_and_does_not_duplicate(self):
        source = self.imported()
        with tenant_context(user_id=self.staff.id, staff=True):
            services.update_course(course=source.course, title="Staff corrected title")
            result = recordings.import_editions(entries=[edition()], by=self.staff)
        self.assertEqual(result, {"created": 0, "skipped": 1})
        self.assertEqual(Course.objects.get(pk=source.course_id).title, "Staff corrected title")
        self.assertEqual(RecordingSource.objects.count(), 1)

    def test_nonstaff_cannot_import(self):
        with self.assertRaises(PermissionDenied):
            recordings.import_editions(entries=[edition()], by=self.teacher)

    def test_draft_is_absent_from_public_pages_and_images(self):
        source = self.imported()
        self.assertEqual(self.client.get("/api/v1/catalog/courses").json()["items"], [])
        self.assertEqual(self.client.get(f"/api/v1/catalog/courses/{source.course.slug}").status_code, 404)
        self.assertEqual(
            self.client.get(f"/api/v1/catalog/courses/{source.course.slug}/source-images/cover").status_code,
            404,
        )

    def test_staff_can_review_and_see_private_images(self):
        source = self.imported()
        self.client.force_login(self.staff)
        listing = self.client.get("/api/v1/console/recording-sources").json()["items"]
        self.assertEqual(len(listing), 1)
        self.assertIsNone(listing[0]["recording_year"])
        response = self.client.get(listing[0]["cover_url"])
        self.assertEqual((response.status_code, response.content), (200, PNG))
        self.assertEqual(response["Cache-Control"], "private, no-store")
        reviewed = self.client.patch(
            f"/api/v1/console/recording-sources/{source.id}",
            data=json.dumps({"presenter_name": "Example Lecturer", "recording_year": None, "confirm": True}),
            content_type="application/json",
        )
        self.assertEqual(reviewed.status_code, 200)
        source.refresh_from_db()
        source.course.refresh_from_db()
        self.assertIsNotNone(source.reviewed_at)
        self.assertEqual(source.course.status, "draft")

    def test_learner_cannot_read_or_review_source(self):
        source = self.imported()
        self.client.force_login(self.hr)
        for path in [
            "/api/v1/console/recording-sources",
            f"/api/v1/console/recording-sources/{source.id}",
            f"/api/v1/console/recording-sources/{source.id}/images/cover",
        ]:
            self.assertEqual(self.client.get(path).status_code, 403)
        response = self.client.patch(
            f"/api/v1/console/recording-sources/{source.id}",
            data=json.dumps({"presenter_name": "Someone", "confirm": True}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)

    def test_pending_source_blocks_otherwise_publishable_course(self):
        _, _, version = self.ready_source(reviewed=False, publish=False)
        with tenant_context(user_id=self.staff.id, staff=True), self.assertRaises(ServiceError):
            services.submit(version=version, by=self.staff)

    def test_review_does_not_make_an_empty_draft_publishable(self):
        source = self.imported()
        with tenant_context(user_id=self.staff.id, staff=True):
            recordings.review_source(
                source_id=source.id,
                by=self.staff,
                presenter_name="Example Lecturer",
                recording_year=None,
                confirm=True,
            )
            with self.assertRaises(ServiceError):
                services.submit(version=source.course.versions.get(), by=self.staff)

    def test_public_catalog_uses_approved_year_portrait_and_recorded_delivery(self):
        source, course, _ = self.ready_source()
        response = self.client.get(f"/api/v1/catalog/courses/{course.slug}")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["recording_year"], 2024)
        self.assertEqual(data["instructors"], ["Example Lecturer"])
        self.assertEqual(data["delivery"], ["recorded"])
        self.assertEqual(data["instructor_profiles"][0]["name"], "Example Lecturer")
        image = self.client.get(data["instructor_profiles"][0]["avatar_url"])
        self.assertEqual((image.status_code, image.content), (200, PNG))
        self.assertEqual(len(self.client.get("/api/v1/catalog/courses?delivery=recorded").json()["items"]), 1)
        self.assertEqual(self.client.get("/api/v1/catalog/courses?delivery=live").json()["items"], [])
        self.assertEqual(self.client.get("/api/v1/catalog/stats").json()["instructors"], 1)
        self.assertNotIn(source.module_id, json.dumps(data))
        self.assertNotIn("references", data)

    def test_lecturer_search_works_without_login_account(self):
        self.ready_source()
        for query in ["q=Example+Lecturer", "q=Example&search_in=instructors"]:
            response = self.client.get("/api/v1/catalog/courses?" + query)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(len(response.json()["items"]), 1)

    def test_name_change_removes_old_photo_and_invalid_year_is_rejected(self):
        source = self.imported()
        with tenant_context(user_id=self.staff.id, staff=True):
            changed = recordings.review_source(
                source_id=source.id,
                by=self.staff,
                presenter_name="Different Lecturer",
                recording_year=None,
                confirm=False,
            )
            self.assertEqual(bytes(changed.presenter_image), b"")
            with self.assertRaises(ServiceError):
                recordings.review_source(
                    source_id=source.id,
                    by=self.staff,
                    presenter_name="Different Lecturer",
                    recording_year=3000,
                    confirm=True,
                )

    def test_published_source_requires_unpublish_before_identity_changes(self):
        source, _, _ = self.ready_source()
        with tenant_context(user_id=self.staff.id, staff=True), self.assertRaises(ServiceError):
            recordings.review_source(
                source_id=source.id,
                by=self.staff,
                presenter_name="Different Lecturer",
                recording_year=2024,
                confirm=True,
            )

    def test_public_images_follow_unpublish(self):
        _, course, _ = self.ready_source()
        with tenant_context(user_id=self.staff.id, staff=True):
            services.staff_unpublish(course=course, reason="Review recording")
        self.assertEqual(
            self.client.get(f"/api/v1/catalog/courses/{course.slug}/source-images/cover").status_code, 404
        )

    def test_duplicate_retains_source_and_requires_another_review(self):
        _, course, _ = self.ready_source()
        with tenant_context(user_id=self.staff.id, staff=True):
            copied = services.duplicate(course=course)
            source = RecordingSource.objects.get(course=copied)
            self.assertIsNone(source.reviewed_at)
            self.assertEqual(source.presenter_name, "Example Lecturer")
            self.assertEqual(bytes(source.cover_image), PNG)
            self.assertTrue(recordings.publication_problems(copied))

    def test_recording_overview_is_required(self):
        _, course, version = self.ready_source(publish=False)
        with tenant_context(user_id=self.staff.id, staff=True):
            services.update_course(course=course, description="")
            with self.assertRaises(ServiceError):
                services.submit(version=version, by=self.staff)

    def test_source_list_paginates_without_losing_equal_titles(self):
        self.imported()
        with tenant_context(user_id=self.staff.id, staff=True):
            recordings.import_editions(entries=[edition("lms-recording:fedcba654321")], by=self.staff)
        self.client.force_login(self.staff)
        first = self.client.get("/api/v1/console/recording-sources?limit=1").json()
        second = self.client.get(
            "/api/v1/console/recording-sources", {"limit": 1, "after": first["next_cursor"]}
        ).json()
        self.assertNotEqual(first["items"][0]["id"], second["items"][0]["id"])
        self.assertIsNone(second["next_cursor"])

    def test_managed_cover_is_separate_from_the_editable_url(self):
        source = self.imported()
        self.client.force_login(self.staff)
        detail = self.client.get(f"/api/v1/console/courses/{source.course_id}").json()
        self.assertIn("/console/recording-sources/", detail["thumbnail_url"])
        self.assertEqual(detail["thumbnail_override_url"], "")
        response = self.client.patch(
            f"/api/v1/console/courses/{source.course_id}",
            data=json.dumps(
                {"subtitle": "Reviewed listing", "thumbnail_url": detail["thumbnail_override_url"]}
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        source.course.refresh_from_db()
        self.assertEqual(source.course.thumbnail_url, "")

    def test_an_article_does_not_replace_recording_lessons(self):
        source = self.imported()
        with tenant_context(user_id=self.staff.id, staff=True):
            version = source.course.versions.get()
            section = services.add_section(version=version, title="Overview")
            services.add_lecture(section=section, title="About", kind="article", body="<p>Overview only.</p>")
            services.update_course(course=source.course, description="<p>Course overview.</p>")
            CoursePrice.objects.create(course=source.course, is_free=True)
            recordings.review_source(
                source_id=source.id,
                by=self.staff,
                presenter_name="Example Lecturer",
                recording_year=None,
                confirm=True,
            )
            with self.assertRaises(ServiceError) as error:
                services.submit(version=version, by=self.staff)
            self.assertIn("Add the reviewed recording lessons before publishing.", error.exception.details)
