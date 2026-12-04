import io
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image

from apps.catalog import faculty
from apps.catalog.models import Course, CourseInstructor, CourseVersion, RecordingSource
from apps.identity.models import InstructorProfile, User
from core.tenancy import tenant_context
from core.tests.base import SchemaTransactionTestCase

ROOT = "/api/v1/console/instructor-profiles"
VALUES = {
    "name": "Dr Profile Tutor",
    "headline": "Research methods",
    "bio": "Teaches research in practice.",
    "photo_url": "https://example.test/photo.jpg",
    "show_on_home": False,
    "show_in_directory": False,
}


class InstructorProfileTests(SchemaTransactionTestCase):
    def setUp(self):
        self.admin = User.objects.create_user("profile-admin@example.test", "x", is_staff=True)
        self.client.force_login(self.admin)

    def create(self, **patches):
        response = self.client.post(ROOT, {**VALUES, **patches}, content_type="application/json")
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def update(self, row, **patches):
        keys = [
            "name",
            "headline",
            "bio",
            "photo_url",
            "website_url",
            "linkedin_url",
            "expertise",
            "show_on_home",
            "show_in_directory",
            "home_order",
        ]
        return self.client.patch(
            f"{ROOT}/{row['id']}",
            {**{k: row[k] for k in keys}, "expected_version": row["version"], **patches},
            content_type="application/json",
        )

    def course(self, *, public=False):
        with tenant_context(staff=True):
            course = Course.objects.create(
                title="Profile course", slug="profile-course", created_by=self.admin
            )
            if public:
                version = CourseVersion.objects.create(course=course, number=1, status="published")
                course.status = "published"
                course.live_version = version
                course.save()
            return course

    def test_profile_creation_does_not_email_grant_course_or_expose_home(self):
        with patch("apps.identity.invites.send_invite") as send:
            row = self.create()
        self.assertFalse(send.called)
        self.assertFalse(User.objects.get(pk=row["id"]).has_usable_password())
        self.assertEqual(CourseInstructor.objects.filter(user_id=row["id"]).count(), 0)
        self.assertEqual(self.client.get("/api/v1/catalog/instructors?placement=home").json(), [])

    def test_home_and_directory_are_independent_both_directions(self):
        row = self.create(show_on_home=True)
        self.assertEqual(len(self.client.get("/api/v1/catalog/instructors?placement=home").json()), 1)
        self.assertEqual(self.client.get("/api/v1/catalog/instructors").json(), [])
        response = self.update(row, show_on_home=False, show_in_directory=True)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.client.get("/api/v1/catalog/instructors?placement=home").json(), [])
        self.assertEqual(len(self.client.get("/api/v1/catalog/instructors").json()), 1)
        self.assertEqual(CourseInstructor.objects.filter(user_id=row["id"]).count(), 0)

    def test_incomplete_profile_can_stay_private_but_cannot_be_featured(self):
        row = self.create(photo_url="", bio="")
        self.assertEqual(row["missing"], ["Biography", "Photo"])
        response = self.update(row, show_on_home=True)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "profile_incomplete")
        self.assertFalse(InstructorProfile.objects.get(user_id=row["id"]).social_links["show_on_home"])

    def test_course_assignment_does_not_enable_home_or_grant_editing_and_shares(self):
        row = self.create()
        course = self.course(public=True)
        response = self.client.post(
            f"{ROOT}/{row['id']}/courses", {"course_id": str(course.pk)}, content_type="application/json"
        )
        self.assertEqual(response.status_code, 200, response.content)
        with tenant_context(staff=True):
            link = CourseInstructor.objects.get(user_id=row["id"], course=course)
            self.assertFalse(link.can_edit)
            self.assertEqual(link.revenue_share_bps, 0)
        self.assertEqual(self.client.get("/api/v1/catalog/instructors?placement=home").json(), [])
        detail = self.client.get(f"/api/v1/catalog/instructors/{row['slug']}")
        self.assertEqual(detail.status_code, 200, detail.content)
        self.assertEqual(detail.json()["bio"], VALUES["bio"])

    def test_visibility_edit_preserves_existing_financial_and_studio_rights(self):
        row = self.create()
        course = self.course()
        with tenant_context(staff=True):
            link = CourseInstructor.objects.create(
                user_id=row["id"], course=course, can_edit=True, revenue_share_bps=3500, position=3
            )
        response = self.client.post(
            f"{ROOT}/{row['id']}/courses",
            {"course_id": str(course.pk), "is_visible": False},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        with tenant_context(staff=True):
            link.refresh_from_db()
        self.assertEqual(
            (link.can_edit, link.revenue_share_bps, link.position, link.is_visible), (True, 3500, 3, False)
        )

    def test_suspended_teacher_can_be_hidden_without_reactivation(self):
        row = self.create()
        course = self.course()
        with tenant_context(staff=True):
            CourseInstructor.objects.create(
                user_id=row["id"], course=course, is_visible=True, revenue_share_bps=1200
            )
        InstructorProfile.objects.filter(user_id=row["id"]).update(status="suspended")
        url = f"{ROOT}/{row['id']}/courses"
        response = self.client.post(
            url, {"course_id": str(course.pk), "is_visible": False}, content_type="application/json"
        )
        self.assertEqual(response.status_code, 200, response.content)
        with tenant_context(staff=True):
            link = CourseInstructor.objects.get(user_id=row["id"], course=course)
            self.assertFalse(link.is_visible)
            self.assertEqual(link.revenue_share_bps, 1200)
        response = self.client.post(
            url, {"course_id": str(course.pk), "is_visible": True}, content_type="application/json"
        )
        self.assertEqual(response.status_code, 400)

    def test_public_payload_uses_updated_profile_and_never_private_email(self):
        row = self.create(show_on_home=True, email="teacher@example.test")
        response = self.update(
            row, name="Updated Tutor", bio="Updated biography", photo_url="https://example.test/new.jpg"
        )
        self.assertEqual(response.status_code, 200, response.content)
        public = self.client.get("/api/v1/catalog/instructors?placement=home").json()[0]
        self.assertEqual(
            (public["id"], public["name"], public["bio"], public["photo_url"]),
            (row["id"], "Updated Tutor", "Updated biography", "https://example.test/new.jpg"),
        )
        self.assertNotIn("email", public)

    def test_stale_editor_cannot_overwrite_another_save(self):
        row = self.create()
        self.assertEqual(self.update(row, headline="First admin").status_code, 200)
        response = self.update(row, headline="Second admin")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(InstructorProfile.objects.get(user_id=row["id"]).headline, "First admin")

    def test_unsafe_legacy_link_is_not_exposed_by_a_profile_save(self):
        row = self.create()
        InstructorProfile.objects.filter(user_id=row["id"]).update(website_url="javascript:alert(1)")
        row = self.client.get(f"{ROOT}/{row['id']}").json()
        self.assertEqual(self.update(row).status_code, 400)

    def test_public_profile_filters_unsafe_legacy_contact_links(self):
        row = self.create(
            show_on_home=True,
            website_url="https://example.test/",
            linkedin_url="https://www.linkedin.com/in/tutor/",
        )
        valid = self.client.get(f"/api/v1/catalog/instructors/{row['slug']}").json()
        self.assertEqual(valid["website_url"], "https://example.test/")
        self.assertEqual(valid["linkedin_url"], "https://www.linkedin.com/in/tutor/")
        profile = InstructorProfile.objects.get(user_id=row["id"])
        profile.website_url = "javascript:alert(1)"
        profile.social_links["linkedin"] = "data:text/html,unsafe"
        profile.save()
        public = self.client.get(f"/api/v1/catalog/instructors/{row['slug']}").json()
        self.assertEqual(public["website_url"], "")
        self.assertEqual(public["linkedin_url"], "")

    def test_coach_card_uses_the_same_updated_profile_photo(self):
        p, _ = faculty.upsert_coach(
            {"slug": "current-coach-photo", "name": "Current Coach"}, order=0, has_photo=True
        )
        p.user.avatar_url = "https://example.test/current-portrait.jpg"
        p.user.save()
        row = next(
            item for item in self.client.get("/api/v1/catalog/coaches").json() if item["id"] == str(p.user_id)
        )
        self.assertEqual(row["photo_url"], p.user.avatar_url)
        p.user.avatar_url = faculty.PHOTO_ROUTE.format(slug=p.public_slug)
        p.user.save()
        p.social_links.update(show_on_home=False, show_in_directory=False)
        p.save()
        with (
            patch("core.storage.configured", return_value=True),
            patch("core.storage.download_url", return_value="https://blob.test/photo"),
        ):
            self.assertEqual(self.client.get(p.user.avatar_url).status_code, 302)

    def test_imported_profiles_keep_identity_photos_and_coach_settings(self):
        entry = {
            "slug": "imported-tutor",
            "name": "Imported Tutor",
            "headline": "Practice",
            "bio": "Imported biography",
            "expertise": [],
            "linkedin": "",
            "photo": "https://example.test/photo.jpg",
        }
        p, _ = faculty.upsert(entry, has_photo=True)
        p.social_links["sections"].append("coaches")
        p.social_links["coach_order"] = 5
        p.save()
        row = self.client.get(f"{ROOT}/{p.user_id}").json()
        self.assertTrue(row["show_on_home"])
        self.assertTrue(row["show_in_directory"])
        self.assertEqual(self.update(row, show_on_home=False).status_code, 200)
        p.refresh_from_db()
        self.assertEqual(p.social_links["coach_order"], 5)
        self.assertEqual(p.social_links["sections"], ["faculty", "coaches"])
        with (
            patch("core.storage.configured", return_value=True),
            patch("core.storage.download_url", return_value="https://blob.test/photo"),
        ):
            self.assertEqual(
                self.client.get(f"/api/v1/catalog/instructors/{p.public_slug}/photo").status_code, 302
            )

    def test_course_only_profile_is_not_public_for_private_course(self):
        row = self.create()
        course = self.course()
        with tenant_context(staff=True):
            CourseInstructor.objects.create(user_id=row["id"], course=course)
        self.assertEqual(self.client.get(f"/api/v1/catalog/instructors/{row['slug']}").status_code, 404)

    def test_staff_only_and_invalid_images_or_urls_are_rejected(self):
        self.assertEqual(
            self.client.post(
                ROOT, {**VALUES, "photo_url": "javascript:alert(1)"}, content_type="application/json"
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                ROOT + "/photo",
                {"file": SimpleUploadedFile("photo.jpg", b"not a photo", content_type="image/jpeg")},
            ).status_code,
            400,
        )
        self.client.logout()
        self.assertEqual(self.client.get(ROOT).status_code, 401)
        learner = User.objects.create_user("profile-learner@example.test", "x")
        self.client.force_login(learner)
        self.assertEqual(self.client.get(ROOT).status_code, 403)
        self.assertEqual(self.client.post(ROOT, VALUES, content_type="application/json").status_code, 403)

    def test_photo_upload_returns_valid_public_image_and_profile_uses_it(self):
        content = io.BytesIO()
        Image.new("RGB", (64, 64), "blue").save(content, format="PNG")
        response = self.client.post(
            ROOT + "/photo",
            {"file": SimpleUploadedFile("portrait.png", content.getvalue(), content_type="image/png")},
        )
        self.assertEqual(response.status_code, 200, response.content)
        row = self.create(photo_url=response.json()["url"], show_on_home=True)
        self.assertEqual(self.client.get(row["photo_url"]).status_code, 200)

    def test_suspended_profile_not_public_even_when_selected_for_home(self):
        row = self.create(show_on_home=True)
        InstructorProfile.objects.filter(user_id=row["id"]).update(status="suspended")
        self.assertEqual(self.client.get("/api/v1/catalog/instructors?placement=home").json(), [])
        self.assertEqual(self.client.get(f"/api/v1/catalog/instructors/{row['slug']}").status_code, 404)

    def test_explicit_course_teacher_overrides_source_presenter_and_uses_shared_bio(self):
        row = self.create()
        course = self.course(public=True)
        with tenant_context(staff=True):
            CourseInstructor.objects.create(course=course, user_id=row["id"])
            RecordingSource.objects.create(
                course=course,
                source_key="profile-test",
                presenter_name="Old source name",
                reviewed_at=timezone.now(),
            )
        response = self.client.get(f"/api/v1/catalog/courses/{course.slug}")
        self.assertEqual(response.status_code, 200, response.content)
        teacher = response.json()["instructor_profiles"][0]
        self.assertEqual(
            (teacher["id"], teacher["name"], teacher["bio"], teacher["avatar_url"]),
            (row["id"], row["name"], row["bio"], row["photo_url"]),
        )

    def test_hidden_imported_photo_preview_is_private_and_anonymous_cannot_fetch_it(self):
        entry = {
            "slug": "hidden-teacher",
            "name": "Hidden Teacher",
            "headline": "Practice",
            "bio": "Biography",
            "expertise": [],
            "linkedin": "",
            "photo": "https://example.test/photo.jpg",
        }
        p, _ = faculty.upsert(entry, has_photo=True)
        p.social_links.update(show_on_home=False, show_in_directory=False)
        p.save()
        with (
            patch("core.storage.configured", return_value=True),
            patch("core.storage.download_url", return_value="https://blob.test/photo"),
        ):
            response = self.client.get(f"/api/v1/catalog/instructors/{p.public_slug}/photo")
            self.assertEqual(response.status_code, 302)
            self.assertEqual(response["Cache-Control"], "private, no-store")
            self.client.logout()
            self.assertEqual(
                self.client.get(f"/api/v1/catalog/instructors/{p.public_slug}/photo").status_code, 404
            )
