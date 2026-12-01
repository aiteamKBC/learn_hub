"""Information catalogue and programme relationships without invented learning access."""

import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.catalog import programmes
from apps.catalog.kbc_import import import_catalogue, read_manifest
from apps.catalog.models import CatalogueEntry, CatalogueImage, Category, Course, LearningPathItem
from apps.commerce import services as shop
from apps.commerce.models import CoursePrice
from apps.learning import services as learning
from apps.learning.models import Enrollment
from apps.platform.services import set_setting
from core.errors import ServiceError
from core.tenancy import tenant_context
from core.tests import factories as f
from core.tests.base import SchemaTransactionTestCase


class KbcCatalogueTests(SchemaTransactionTestCase):
    def setUp(self):
        self.staff, self.teacher, self.learner, _ = f.users()
        self.category = Category.objects.create(name="Marketing", slug="marketing", in_catalogue=True)
        self.client.force_login(self.staff)

    def entry(self, **values):
        fields = {
            "title": "Practical marketing",
            "description": "<p>Learn useful marketing skills.</p>",
            "category_id": self.category.id,
            "provider": "Kent Business College",
            "is_public": True,
            "outline": [{"title": "Audience research", "description": "Understand your audience."}],
            "outcomes": ["Build an audience brief."],
        }
        fields.update(values)
        with tenant_context(user_id=self.staff.id, staff=True):
            return programmes.save_entry(by=self.staff, values=fields)

    def programme(self, entry, **changes):
        fields = {
            "title": "Marketing Executive Level 4",
            "category_id": self.category.id,
            "caption": "Build practical marketing capability.",
            "provider": "Kent Business College",
            "status": "published",
            "featured": True,
            "modules": [
                {
                    "course_id": entry.course_id,
                    "display_title": "Marketing Impact & Planning",
                    "caption": "Plan purposeful activity.",
                    "pathways": ["Operational", "Strategic"],
                    "required": False,
                }
            ],
            "pathways": [
                {"name": "Operational", "description": "Practical work."},
                {"name": "Strategic", "description": "Wider decisions."},
            ],
        }
        fields.update(changes)
        with tenant_context(user_id=self.staff.id, staff=True):
            return programmes.save_programme(by=self.staff, values=fields)

    def test_information_course_browses_without_price_or_approved_lessons(self):
        entry = self.entry()
        response = self.client.get("/api/v1/catalog/courses")
        self.assertEqual(response.status_code, 200, response.content)
        card = response.json()["items"][0]
        self.assertTrue(card["catalogue_only"])
        self.assertIsNone(card["price"])
        detail = self.client.get(f"/api/v1/catalog/courses/{entry.course.slug}").json()
        self.assertEqual(detail["sections"], [])
        self.assertEqual(detail["outline"][0]["title"], "Audience research")
        self.assertEqual(detail["outcomes"], ["Build an audience brief."])
        self.assertEqual(detail["instructors"], [])
        with tenant_context(staff=True):
            entry.course.refresh_from_db()
            self.assertEqual(entry.course.status, "draft")
            self.assertIsNone(entry.course.live_version_id)
            self.assertFalse(CoursePrice.objects.filter(course=entry.course).exists())
            self.assertFalse(Enrollment.objects.filter(course=entry.course).exists())

    def test_draft_entry_is_hidden_and_staff_edits_invalidate_the_public_cache(self):
        entry = self.entry(is_public=False)
        self.assertEqual(self.client.get("/api/v1/catalog/courses").json()["items"], [])
        self.assertEqual(self.client.get(f"/api/v1/catalog/courses/{entry.course.slug}").status_code, 404)
        response = self.client.patch(
            f"/api/v1/console/catalogue-entries/{entry.id}",
            data={"is_public": True, "subtitle": "A caption edited by staff."},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(
            self.client.get("/api/v1/catalog/courses").json()["items"][0]["subtitle"],
            "A caption edited by staff.",
        )

    def test_information_entry_cannot_be_bought_or_enrolled_even_if_free_is_forged(self):
        entry = self.entry()
        self.client.force_login(self.learner)
        with tenant_context(user_id=self.learner.id):
            with self.assertRaises(ServiceError):
                shop.add_to_cart(user=self.learner, course_id=entry.course_id)
            with self.assertRaises(ServiceError):
                learning.enrol(user=self.learner, course=entry.course, source="free")
        with tenant_context(staff=True):
            self.assertEqual(Enrollment.objects.filter(course=entry.course).count(), 0)

    def test_programme_groups_share_one_course_and_filter_catalogue(self):
        entry = self.entry()
        other = self.entry(title="Other learning")
        programme = self.programme(entry)
        data = self.client.get(f"/api/v1/catalog/programmes/{programme.path.slug}").json()
        self.assertEqual(data["course_count"], 1)
        self.assertEqual(data["modules"][0]["pathways"], ["Operational", "Strategic"])
        self.assertTrue(data["modules"][0]["listed"])
        self.assertFalse(data["modules"][0]["learning_available"])
        rows = self.client.get("/api/v1/catalog/courses", {"programme": programme.path.slug}).json()["items"]
        self.assertEqual([row["id"] for row in rows], [str(entry.course_id)])
        self.assertNotEqual(other.course_id, entry.course_id)
        self.assertEqual(
            self.client.get(f"/api/v1/catalog/categories/{self.category.slug}").json()["programmes"][0][
                "title"
            ],
            programme.path.title,
        )

    def test_staff_programme_edits_refresh_pages_without_changing_course_content(self):
        entry = self.entry()
        programme = self.programme(entry)
        url = f"/api/v1/catalog/programmes/{programme.path.slug}"
        self.client.get(url)
        response = self.client.patch(
            f"/api/v1/console/programmes/{programme.id}",
            data={"caption": "An updated programme caption."},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.client.get(url).json()["caption"], "An updated programme caption.")
        with tenant_context(staff=True):
            entry.course.refresh_from_db()
            self.assertEqual(entry.course.description, "<p>Learn useful marketing skills.</p>")

    def test_archived_programmes_and_course_information_disappear_independently(self):
        entry = self.entry()
        programme = self.programme(entry)
        self.client.patch(
            f"/api/v1/console/programmes/{programme.id}",
            data={"status": "archived"},
            content_type="application/json",
        )
        self.assertEqual(self.client.get("/api/v1/catalog/programmes").json()["items"], [])
        self.assertEqual(len(self.client.get("/api/v1/catalog/courses").json()["items"]), 1)
        with tenant_context(staff=True):
            from apps.catalog import services

            services.staff_archive(course=entry.course)
        self.assertEqual(self.client.get("/api/v1/catalog/courses").json()["items"], [])

    def test_nonstaff_cannot_create_edit_or_upload_catalogue_information(self):
        entry = self.entry()
        programme = self.programme(entry)
        self.client.force_login(self.learner)
        for method, path, body in [
            ("get", "/api/v1/console/catalogue-entries", None),
            ("post", "/api/v1/console/catalogue-entries", {"title": "New course"}),
            ("patch", f"/api/v1/console/catalogue-entries/{entry.id}", {"is_public": True}),
            ("post", "/api/v1/console/programmes", {"title": "New programme"}),
            ("patch", f"/api/v1/console/programmes/{programme.id}", {"status": "published"}),
        ]:
            response = getattr(self.client, method)(path, data=body or {}, content_type="application/json")
            self.assertEqual(response.status_code, 403, (path, response.content))
        self.assertEqual(self.client.post("/api/v1/console/catalogue-images").status_code, 403)

    def test_archiving_an_existing_course_preserves_its_learners_access(self):
        old = f.course(
            staff=self.staff,
            owner=self.staff,
            slug="existing-learning",
            title="Existing learning",
            category=self.category,
            ownership="platform",
            free=True,
        )
        with tenant_context(user_id=self.learner.id):
            enrollment = learning.enrol(user=self.learner, course=old, source="free")
        with tenant_context(user_id=self.staff.id, staff=True):
            from apps.catalog import services

            services.staff_archive(course=old)
        self.client.force_login(self.learner)
        response = self.client.get(f"/api/v1/learning/enrollments/{enrollment.id}")
        self.assertEqual(response.status_code, 200, response.content)
        with tenant_context(user_id=self.learner.id):
            enrollment.refresh_from_db()
            self.assertEqual(enrollment.status, "active")

    def test_empty_programme_cannot_publish_and_duplicate_course_links_are_rejected(self):
        entry = self.entry()
        with tenant_context(staff=True):
            with self.assertRaises(ServiceError):
                programmes.save_programme(
                    by=self.staff,
                    values={
                        "title": "Empty programme",
                        "category_id": self.category.id,
                        "status": "published",
                    },
                )
            with self.assertRaises(ServiceError):
                self.programme(
                    entry, modules=[{"course_id": entry.course_id}, {"course_id": entry.course_id}]
                )

    def test_kbc_scope_changes_public_choices_without_modifying_existing_records(self):
        legacy = Category.objects.create(name="Legacy", slug="legacy")
        entry = self.entry()
        self.client.get("/api/v1/catalog/categories")
        with tenant_context(staff=True):
            set_setting(key="catalogue.source", value="kbc", by=self.staff, is_public=True)
            from apps.catalog.cache import bump

            bump()
        rows = self.client.get("/api/v1/catalog/categories").json()
        self.assertEqual([row["id"] for row in rows], [str(self.category.id)])
        legacy.refresh_from_db()
        self.assertIsNone(legacy.archived_at)
        self.assertEqual(len(self.client.get("/api/v1/catalog/courses").json()["items"]), 1)
        self.assertTrue(entry.is_public)

    def test_public_cover_upload_is_validated_and_served_as_an_image(self):
        raw = io.BytesIO()
        Image.new("RGB", (64, 36), "orange").save(raw, format="PNG")
        response = self.client.post(
            "/api/v1/console/catalogue-images",
            {"file": SimpleUploadedFile("cover.png", raw.getvalue(), content_type="image/png")},
        )
        self.assertEqual(response.status_code, 200, response.content)
        url = response.json()["url"]
        self.client.logout()
        image = self.client.get(url)
        self.assertEqual(image.status_code, 200)
        self.assertEqual(image["Content-Type"], "image/webp")
        self.assertEqual(image["X-Content-Type-Options"], "nosniff")
        self.client.force_login(self.staff)
        self.assertEqual(
            self.client.post(
                "/api/v1/console/catalogue-images",
                {"file": SimpleUploadedFile("bad.png", b"not an image", content_type="image/png")},
            ).status_code,
            400,
        )

    def test_import_is_idempotent_and_preserves_manual_edits_and_learning_state(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "images").mkdir()
            Image.new("RGB", (32, 18), "orange").save(root / "images/test-cover.webp", format="WEBP")
            course_url = "https://kentbusinesscollege.com/short-courses/test-subject/"
            programme_url = "https://kentbusinesscollege.com/programmes/test-programme/"
            base = {"image_key": "test-cover", "provider": "Kent Business College"}
            data = {
                "version": 1,
                "source": "https://kentbusinesscollege.com",
                "categories": [
                    {
                        **base,
                        "key": "test-area",
                        "name": "KBC area",
                        "slug": "kbc-area",
                        "url": "https://kentbusinesscollege.com/colleges/test-area/",
                        "caption": "Explore this area.",
                        "overview": "<p>Area overview.</p>",
                    }
                ],
                "courses": [
                    {
                        **base,
                        "key": course_url,
                        "source_url": course_url,
                        "title": "KBC subject",
                        "category_key": "test-area",
                        "caption": "Original caption.",
                        "description": "<p>Original overview.</p>",
                    }
                ],
                "programmes": [
                    {
                        **base,
                        "key": programme_url,
                        "source_url": programme_url,
                        "title": "KBC programme",
                        "category_key": "test-area",
                        "description": "<p>Programme overview.</p>",
                        "modules": [
                            {
                                "course_key": course_url,
                                "display_title": "KBC subject",
                                "caption": "Within this programme.",
                                "pathways": [],
                                "required": True,
                            }
                        ],
                    }
                ],
            }
            path = root / "manifest.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            bundle = read_manifest(path)
            with tenant_context(user_id=self.staff.id, staff=True):
                first = import_catalogue(bundle=bundle, by=self.staff, publish=True, activate=True)
                entry = CatalogueEntry.objects.get(source_key=course_url)
                programmes.save_entry(
                    by=self.staff,
                    entry=entry,
                    values={"subtitle": "Edited in the admin.", "is_public": False},
                )
                second = import_catalogue(bundle=bundle, by=self.staff, publish=True, activate=True)
                entry.course.refresh_from_db()
                self.assertEqual(entry.course.subtitle, "Edited in the admin.")
                entry.refresh_from_db()
                self.assertFalse(entry.is_public)
                self.assertEqual(first["courses_created"], 1)
                self.assertEqual(second["courses_created"], 0)
                self.assertEqual(second["existing_entries_preserved"], 3)
                self.assertEqual(CatalogueImage.objects.count(), 1)
                self.assertEqual(LearningPathItem.objects.count(), 1)
                self.assertEqual(CoursePrice.objects.filter(course=entry.course).count(), 0)
                self.assertEqual(Enrollment.objects.filter(course=entry.course).count(), 0)
                self.assertEqual(Course.objects.get(pk=entry.course_id).status, "draft")
