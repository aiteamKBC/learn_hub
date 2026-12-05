"""KBC faculty: import, public list, photo redirect and course linking."""

from unittest.mock import patch

from django.test import TestCase

from apps.catalog import faculty, lms_tutors
from apps.identity.models import InstructorProfile, User

ENTRY = {
    "slug": "test-tutor",
    "name": "Dr Test Tutor",
    "headline": "Marketing · Brand",
    "bio": "Teaches brand strategy.",
    "expertise": ["Marketing"],
    "linkedin": "https://www.linkedin.com/in/test-tutor/",
    "photo": "https://example.com/t.jpg",
}


class FacultyTests(TestCase):
    def test_data_file_is_complete(self):
        rows = faculty.load()
        self.assertEqual(len(rows), 9)
        self.assertEqual(len({r["slug"] for r in rows}), 9)
        for r in rows:
            for key in ("name", "headline", "bio", "linkedin", "photo"):
                self.assertTrue(r[key], f"{r['slug']} is missing {key}")
            self.assertTrue(r["linkedin"].startswith("https://www.linkedin.com/in/"))
            self.assertLessEqual(len(r["headline"]), 160)

    def test_upsert_creates_once_and_is_listed(self):
        profile, created = faculty.upsert(ENTRY, has_photo=True)
        again, created_again = faculty.upsert({**ENTRY, "bio": "Updated."}, has_photo=False)
        self.assertTrue(created)
        self.assertFalse(created_again)
        self.assertEqual(profile.pk, again.pk)
        user = User.objects.get(pk=profile.user_id)
        self.assertFalse(user.has_usable_password())
        # a re-run without photos keeps the photo already copied
        self.assertEqual(user.avatar_url, "/api/v1/catalog/instructors/test-tutor/photo")

        rows = self.client.get("/api/v1/catalog/instructors").json()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["name"], "Dr Test Tutor")
        self.assertEqual(rows[0]["bio"], ENTRY["bio"])
        self.assertEqual(rows[0]["linkedin_url"], ENTRY["linkedin"])
        self.assertEqual(rows[0]["photo_url"], "/api/v1/catalog/instructors/test-tutor/photo")

    def test_marketplace_and_unapproved_instructors_are_not_listed(self):
        u = User.objects.create_user("market@example.com", full_name="Market Person")
        InstructorProfile.objects.create(
            user=u, status="approved", instructor_type="external", public_slug="mp"
        )
        profile, _ = faculty.upsert(ENTRY, has_photo=False)
        profile.status = InstructorProfile.Status.SUSPENDED
        profile.save()
        self.assertEqual(self.client.get("/api/v1/catalog/instructors").json(), [])

    def test_photo_redirects_to_signed_link(self):
        faculty.upsert(ENTRY, has_photo=True)
        with (
            patch("core.storage.configured", return_value=True),
            patch("core.storage.download_url", return_value="https://blob.test/x.jpg?sig=1") as signed,
        ):
            resp = self.client.get("/api/v1/catalog/instructors/test-tutor/photo")
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp["Location"], "https://blob.test/x.jpg?sig=1")
        signed.assert_called_once_with("public/instructors/test-tutor.jpg")

    def test_photo_unknown_or_without_photo_is_404(self):
        faculty.upsert(ENTRY, has_photo=False)
        with patch("core.storage.configured", return_value=True):
            self.assertEqual(self.client.get("/api/v1/catalog/instructors/test-tutor/photo").status_code, 404)
            self.assertEqual(self.client.get("/api/v1/catalog/instructors/nobody/photo").status_code, 404)

    def test_faculty_can_be_assigned_to_a_course(self):
        profile, _ = faculty.upsert(ENTRY, has_photo=False)
        self.assertEqual(lms_tutors.validate(profile.user_id), profile)

    def test_reimport_preserves_local_identity_photo_and_approval(self):
        profile, _ = faculty.upsert(ENTRY, has_photo=False)
        profile.status = InstructorProfile.Status.SUSPENDED
        profile.headline = "Locally reviewed role"
        profile.social_links = {"linkedin": "https://www.linkedin.com/in/local-profile/"}
        profile.save()
        profile.user.full_name = "Locally reviewed name"
        profile.user.avatar_url = "/owned-portrait.jpg"
        profile.user.save()
        again, created = faculty.upsert(ENTRY, has_photo=True)
        self.assertFalse(created)
        self.assertEqual(again.status, InstructorProfile.Status.SUSPENDED)
        self.assertEqual(again.headline, "Locally reviewed role")
        self.assertEqual(again.user.full_name, "Locally reviewed name")
        self.assertEqual(again.user.avatar_url, "/owned-portrait.jpg")
        self.assertEqual(again.social_links["linkedin"], "https://www.linkedin.com/in/local-profile/")
        self.assertEqual(self.client.get("/api/v1/catalog/instructors").json(), [])


class CoachTests(TestCase):
    def test_data_file_has_a_photo_for_every_coach(self):
        rows = faculty.load_coaches()
        self.assertEqual(len(rows), 12)
        for r in rows:
            self.assertTrue((faculty.COACH_PHOTOS / f"{r['slug']}.webp").exists(), r["slug"])

    def test_coaches_are_listed_in_order_and_not_as_faculty(self):
        faculty.upsert_coach({"slug": "coach-b", "name": "Coach B"}, order=1, has_photo=True)
        faculty.upsert_coach({"slug": "coach-a", "name": "Coach A"}, order=0, has_photo=True)
        rows = self.client.get("/api/v1/catalog/coaches").json()
        self.assertEqual([r["name"] for r in rows], ["Coach A", "Coach B"])
        self.assertEqual(rows[0]["role"], "Skills coach")
        self.assertEqual(rows[0]["photo_url"], "/api/v1/catalog/coaches/coach-a/photo")
        self.assertEqual(self.client.get("/api/v1/catalog/instructors").json(), [])

    def test_faculty_member_can_also_be_a_coach_without_losing_details(self):
        faculty.upsert(ENTRY, has_photo=True)
        profile, created = faculty.upsert_coach(
            {"slug": "test-tutor", "name": "Other"}, order=0, has_photo=True
        )
        self.assertFalse(created)
        self.assertEqual(profile.headline, ENTRY["headline"])
        self.assertEqual(profile.user.avatar_url, "/api/v1/catalog/instructors/test-tutor/photo")
        self.assertEqual(len(self.client.get("/api/v1/catalog/instructors").json()), 1)
        self.assertEqual(len(self.client.get("/api/v1/catalog/coaches").json()), 1)

    def test_coach_photo_redirect(self):
        faculty.upsert_coach({"slug": "coach-a", "name": "Coach A"}, order=0, has_photo=True)
        faculty.upsert_coach({"slug": "coach-b", "name": "Coach B"}, order=1, has_photo=False)
        with (
            patch("core.storage.configured", return_value=True),
            patch("core.storage.download_url", return_value="https://blob.test/c.webp?sig=1") as signed,
        ):
            ok = self.client.get("/api/v1/catalog/coaches/coach-a/photo")
            missing = self.client.get("/api/v1/catalog/coaches/coach-b/photo")
        self.assertEqual(ok.status_code, 302)
        signed.assert_called_once_with("public/coaches/coach-a.webp")
        self.assertEqual(missing.status_code, 404)
