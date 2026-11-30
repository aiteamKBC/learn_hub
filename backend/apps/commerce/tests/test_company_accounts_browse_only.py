"""Company accounts (employer or employee) may browse but never buy personally: every
personal purchase endpoint answers 403 company_account. A personal account is not blocked
by this rule (it may still fail later for other reasons, never with company_account)."""

import uuid

from django.utils import timezone

from apps.identity.models import User
from apps.org import services as org_services
from apps.org.models import OrgMember
from core.tenancy import tenant_context
from core.tests.base import SchemaTransactionTestCase

API = "/api/v1/commerce"
URLS = {"success_url": "/ok", "cancel_url": "/no"}


class CompanyAccountsBrowseOnlyTest(SchemaTransactionTestCase):
    def setUp(self):
        tag = uuid.uuid4().hex[:6]
        self.owner = User.objects.create_user(f"owner-{tag}@acme-demo.com", "x")
        self.employee = User.objects.create_user(f"emp-{tag}@acme-demo.com", "x")
        self.personal = User.objects.create_user(f"me-{tag}@gmail-demo.com", "x")
        with tenant_context(user_id=self.owner.id):
            self.acme = org_services.create_organization(name="Acme", slug=f"acme-{tag}", owner=self.owner)
        with tenant_context(org_id=self.acme.id, user_id=self.owner.id):
            OrgMember.objects.create(
                org=self.acme, user=self.employee, role=OrgMember.Role.LEARNER, joined_at=timezone.now()
            )

    def _calls(self):
        some = str(uuid.uuid4())
        return [
            ("post", f"/wishlist/{some}/toggle", None),
            ("post", "/plan/enroll", {"course_id": some}),
            ("post", f"/instalments/courses/{some}/start", None),
            ("post", f"/tokens/packs/{some}/checkout", URLS),
            ("post", "/tokens/unlock", {"scope": "course", "target_id": some}),
            ("post", "/tokens/topup/checkout", {"amount_minor": 500, **URLS}),
            ("post", "/tokens/subscriptions/checkout", {"plan_id": some, **URLS}),
            ("post", f"/tokens/packages/{some}/checkout", URLS),
        ]

    def _code(self, method, path, body):
        r = getattr(self.client, method)(f"{API}{path}", body or {}, content_type="application/json")
        try:
            return r.status_code, r.json().get("error", {}).get("code")
        except ValueError:
            return r.status_code, None

    def test_employer_and_employee_cannot_buy(self):
        for user in (self.owner, self.employee):
            self.client.force_login(user)
            for method, path, body in self._calls():
                with self.subTest(user=user.email, path=path):
                    self.assertEqual(self._code(method, path, body), (403, "company_account"))

    def test_personal_account_is_not_blocked_by_this_rule(self):
        self.client.force_login(self.personal)
        for method, path, body in self._calls():
            with self.subTest(path=path):
                self.assertNotEqual(self._code(method, path, body)[1], "company_account")

    def test_leaving_the_company_lifts_it(self):
        with tenant_context(org_id=self.acme.id, user_id=self.owner.id):
            OrgMember.objects.filter(org=self.acme, user=self.employee).update(removed_at=timezone.now())
        self.client.force_login(self.employee)
        method, path, body = self._calls()[0]
        self.assertNotEqual(self._code(method, path, body)[1], "company_account")
