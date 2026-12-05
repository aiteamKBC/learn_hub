"""GET /learning/my/profile: each course with how it is delivered and how it was paid."""

from django.utils import timezone

from apps.learning.models import Enrollment
from apps.org import services as org_services
from apps.org.models import OrgMember
from apps.platform.models import ContentEntitlement
from core.tenancy import tenant_context
from core.tests import factories as f
from core.tests.base import SchemaTransactionTestCase

URL = "/api/v1/learning/my/profile"


class MyProfileTest(SchemaTransactionTestCase):
    def test_recorded_courses_by_money_tokens_and_company(self):
        staff, tom, sara, omar = f.users()
        category = f.money(staff)
        bought = f.course(staff=staff, owner=tom, slug="py", title="Python", category=category)
        unlocked = f.course(staff=staff, owner=tom, slug="sql", title="SQL", category=category)
        assigned = f.course(staff=staff, owner=tom, slug="xl", title="Excel", category=category)
        acme = org_services.create_organization(name="Acme", slug="acme", owner=omar)
        now = timezone.now()
        with tenant_context(org_id=acme.id, user_id=omar.id):
            OrgMember.objects.create(org=acme, user=sara, role="learner", joined_at=now)
        with tenant_context(staff=True):
            sara.linkedin_url = "https://www.linkedin.com/in/sara"
            sara.save(update_fields=["linkedin_url"])
            Enrollment.objects.create(user=sara, course=bought, source="purchase", enrolled_at=now)
            Enrollment.objects.create(user=sara, course=unlocked, source="purchase", enrolled_at=now)
            ContentEntitlement.objects.create(
                user=sara,
                scope="course",
                target_id=unlocked.id,
                source="full_course_token_unlock",
                granted_at=now,
            )
            Enrollment.objects.create(
                user=sara, course=assigned, source="organization", org=acme, enrolled_at=now
            )
            Enrollment.objects.create(
                user=omar, course=bought, source="purchase", enrolled_at=now
            )  # not hers

        self.assertEqual(self.client.get(URL).status_code, 401)
        self.client.force_login(sara)
        r = self.client.get(URL)
        self.assertEqual(r.status_code, 200, r.content)
        body = r.json()
        got = {c["slug"]: (c["delivery"], c["paid_with"]) for c in body["courses"]}
        self.assertEqual(
            got, {"py": ("recorded", "money"), "sql": ("recorded", "tokens"), "xl": ("recorded", "company")}
        )
        self.assertEqual(next(c for c in body["courses"] if c["slug"] == "xl")["org_name"], "Acme")
        stats = body["stats"]
        self.assertEqual((stats["courses"], stats["recorded"], stats["live"]), (3, 3, 0))
        self.assertEqual((stats["paid_money"], stats["paid_tokens"], stats["from_company"]), (1, 1, 1))
        self.assertEqual(body["linkedin_url"], "https://www.linkedin.com/in/sara")

    def test_company_admin_sees_linkedin_and_only_company_courses(self):
        staff, tom, sara, omar = f.users()
        category = f.money(staff)
        work = f.course(staff=staff, owner=tom, slug="xl", title="Excel", category=category)
        own = f.course(staff=staff, owner=tom, slug="py", title="Python", category=category)
        acme = org_services.create_organization(name="Acme", slug="acme", owner=omar)
        now = timezone.now()
        with tenant_context(org_id=acme.id, user_id=omar.id):
            member = OrgMember.objects.create(org=acme, user=sara, role="learner", joined_at=now)
        with tenant_context(staff=True):
            sara.linkedin_url = "https://www.linkedin.com/in/sara"
            sara.save(update_fields=["linkedin_url"])
            Enrollment.objects.create(
                user=sara, course=work, source="organization", org=acme, enrolled_at=now
            )
            Enrollment.objects.create(
                user=sara, course=own, source="purchase", enrolled_at=now
            )  # her own money

        self.client.force_login(omar)
        r = self.client.get(f"/api/v1/compliance/people/{member.id}", HTTP_X_ORG_ID=str(acme.id))
        self.assertEqual(r.status_code, 200, r.content)
        body = r.json()
        self.assertEqual(body["linkedin_url"], "https://www.linkedin.com/in/sara")
        self.assertEqual(
            [(c["course_title"], c["delivery"]) for c in body["courses"]], [("Excel", "recorded")]
        )
        self.assertEqual(body["coaching"], [])
        self.assertNotIn("tokens", r.content.decode())  # no wallet or personal spending in this view
        views = self.client.get("/api/v1/org/people/views", HTTP_X_ORG_ID=str(acme.id)).json()
        self.assertEqual((views["all"], views["learning"], views["live"], views["overdue"]), (2, 1, 0, 0))
        r = self.client.get("/api/v1/org/people?view=learning", HTTP_X_ORG_ID=str(acme.id))
        self.assertEqual([p["name"] for p in r.json()["items"]], ["Sara Ahmed"])
        self.assertEqual(
            self.client.get("/api/v1/org/people?view=bogus", HTTP_X_ORG_ID=str(acme.id)).status_code, 422
        )
