"""The learner's LinkedIn link: tidied and checked on the server, set at sign-up or later."""

from django.test import SimpleTestCase

from apps.identity.models import User
from apps.identity.services import clean_linkedin
from core.errors import ServiceError
from core.tests import factories as f
from core.tests.base import SchemaTransactionTestCase

ME = "/api/v1/identity/me"


class CleanLinkedinTest(SimpleTestCase):
    def test_tidies_good_links(self):
        want = "https://www.linkedin.com/in/sara-ahmed"
        for raw in ("linkedin.com/in/sara-ahmed", "https://www.linkedin.com/in/sara-ahmed/",
                    "http://uk.linkedin.com/in/sara-ahmed?trk=x", "  www.linkedin.com/in/sara-ahmed#top "):  # fmt: skip
            self.assertEqual(clean_linkedin(raw), want, raw)
        self.assertEqual(clean_linkedin(""), "")
        self.assertEqual(clean_linkedin(None), "")

    def test_refuses_other_links(self):
        for raw in ("https://evil.com/in/sara", "https://linkedin.com.evil.com/in/sara", "javascript:alert(1)",
                    "https://www.linkedin.com/company/kbc", "https://www.linkedin.com/in/", "sara"):  # fmt: skip
            with self.assertRaises(ServiceError, msg=raw):
                clean_linkedin(raw)


class LinkedinApiTest(SchemaTransactionTestCase):
    def test_set_and_clear_on_me(self):
        _, _, sara, _ = f.users()
        self.client.force_login(sara)
        r = self.client.patch(
            ME, {"linkedin_url": "linkedin.com/in/sara-ahmed"}, content_type="application/json"
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["linkedin_url"], "https://www.linkedin.com/in/sara-ahmed")
        self.assertEqual(self.client.get(ME).json()["linkedin_url"], "https://www.linkedin.com/in/sara-ahmed")
        r = self.client.patch(ME, {"linkedin_url": "https://evil.com/x"}, content_type="application/json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["error"]["code"], "bad_linkedin")
        r = self.client.patch(ME, {"linkedin_url": ""}, content_type="application/json")
        self.assertEqual(r.json()["linkedin_url"], "")

    def test_signup_with_link(self):
        body = {
            "email": "new@x.com",
            "password": "a-long-pass-123",
            "linkedin_url": "linkedin.com/in/new-person",
        }
        r = self.client.post("/_allauth/browser/v1/auth/signup", data=body, content_type="application/json")
        self.assertIn(r.status_code, (200, 401))  # 401 = verify your email first
        self.assertEqual(
            User.objects.get(email="new@x.com").linkedin_url, "https://www.linkedin.com/in/new-person"
        )

    def test_signup_refuses_bad_link_and_works_without(self):
        bad = {"email": "bad@x.com", "password": "a-long-pass-123", "linkedin_url": "https://evil.com/in/x"}
        r = self.client.post("/_allauth/browser/v1/auth/signup", data=bad, content_type="application/json")
        self.assertEqual(r.status_code, 400)
        self.assertFalse(User.objects.filter(email="bad@x.com").exists())
        plain = {"email": "plain@x.com", "password": "a-long-pass-123"}
        r = self.client.post("/_allauth/browser/v1/auth/signup", data=plain, content_type="application/json")
        self.assertIn(r.status_code, (200, 401))
        self.assertEqual(User.objects.get(email="plain@x.com").linkedin_url, "")
