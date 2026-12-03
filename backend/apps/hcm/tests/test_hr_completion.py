"""HR completion: CPD verification, qualification removal, profile creation, wellbeing
summaries with a minimum group size, quarter rollups, activity and the scheduled jobs."""

import io
from datetime import timedelta
from decimal import Decimal

from django.core.management import call_command
from django.utils import timezone

from apps.hcm import services, tasks
from apps.hcm.models import CpdEntry, MemberActivity, MemberProfile, MemberQualification, MemberQuarter
from apps.hcm.selectors import WELLBEING_MIN_RESPONDENTS, current_period
from apps.identity.models import User
from apps.org import services as org_services
from apps.org.models import OrgMember, OrgRoleAssignment, OrgUnit, UnitManager
from core.tenancy import tenant_context
from core.tests.base import SchemaTransactionTestCase

API = "/api/v1/hcm"
SURVEY = {"hope": 80, "efficacy": 80, "resilience": 80, "optimism": 80, "overall": 80}


class HrCompletionTest(SchemaTransactionTestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner@acme.example.com", "x", full_name="Olive Owner")
        self.acme = org_services.create_organization(name="Acme", slug="acme-hr", owner=self.owner)
        self.other_owner = User.objects.create_user("owner@beta.example.com", "x", full_name="Bea")
        self.beta = org_services.create_organization(name="Beta", slug="beta-hr", owner=self.other_owner)
        self.H = {"HTTP_X_ORG_ID": str(self.acme.id)}
        now = timezone.now()
        with tenant_context(org_id=self.acme.id, user_id=self.owner.id):
            root = OrgUnit.objects.get(org=self.acme, parent__isnull=True)
            self.ops = org_services.create_unit(parent=root, kind="department", name="Operations")
            self.sales = org_services.create_unit(parent=root, kind="department", name="Sales")

            def member(local, unit=None, role="learner"):
                user = User.objects.create_user(f"{local}@acme.example.com", "x", full_name=local.title())
                m = OrgMember.objects.create(org=self.acme, user=user, role=role, joined_at=now)
                if unit is not None:
                    org_services.add_member_to_unit(member=m, unit=unit, primary=True)
                return user, m

            self.hr, self.m_hr = member("hana")  # learner role + company-wide hr_admin responsibility
            OrgRoleAssignment.objects.create(
                org=self.acme, member=self.m_hr, code="hr_admin", assigned_by=self.owner
            )
            self.boss, self.m_boss = member("mo", self.ops)
            UnitManager.objects.create(org=self.acme, unit=self.ops, member=self.m_boss)
            self.team = [member(f"ops{i}", self.ops) for i in range(5)]
            self.sam, self.m_sam = member("sam", self.sales)

    # ---------------------------------------------------------------- helpers
    def as_(self, user):
        self.client.force_login(user)

    def get(self, path, **kw):
        return self.client.get(API + path, **{**self.H, **kw})

    def post(self, path, data=None):
        return self.client.post(API + path, data=data or {}, content_type="application/json", **self.H)

    def delete(self, path):
        return self.client.delete(API + path, **self.H)

    def checkin(self, user, overall=80):
        self.as_(user)
        r = self.post("/me/wellbeing", {**SURVEY, "overall": overall})
        self.assertEqual(r.status_code, 200, r.content)

    def rollup(self):
        tasks.rollup_org_quarter_task(str(self.acme.id))

    # ---------------------------------------------------------------- profiles
    def test_new_member_gets_profile_and_backfill_is_idempotent(self):
        with tenant_context(org_id=self.acme.id):
            self.assertTrue(MemberProfile.objects.filter(org=self.acme, member=self.m_sam).exists())
            MemberProfile.objects.filter(org=self.acme, member=self.m_sam).delete()
        out = io.StringIO()
        call_command("backfill_hcm_profiles", stdout=out)
        self.assertIn("Created 1 profile", out.getvalue())
        with tenant_context(org_id=self.acme.id):
            self.assertTrue(MemberProfile.objects.filter(org=self.acme, member=self.m_sam).exists())
            self.assertEqual(services.ensure_profiles(org_id=self.acme.id), 0)

    # ---------------------------------------------------------------- CPD verification
    def test_hr_verifies_cpd_once_and_learner_sees_it(self):
        user, member = self.team[0]
        self.as_(user)
        entry = self.post(
            "/me/cpd", {"title": "First aid", "completed_on": "2026-11-01", "hours": "2.5"}
        ).json()
        self.assertFalse(entry["verified"])

        self.as_(self.hr)
        rows = self.get(f"/people/{member.id}/cpd").json()
        self.assertEqual([r["id"] for r in rows], [entry["id"]])
        first = self.post(f"/people/{member.id}/cpd/{entry['id']}/verify")
        self.assertEqual(first.status_code, 200, first.content)
        self.assertTrue(first.json()["verified"])
        self.assertEqual(first.json()["verified_by_name"], "Hana")
        again = self.post(f"/people/{member.id}/cpd/{entry['id']}/verify").json()
        self.assertEqual(again["verified_at"], first.json()["verified_at"])  # no double verification

        self.as_(user)
        self.assertTrue(self.get("/me/cpd").json()[0]["verified"])

    def test_cpd_verify_permissions_and_wrong_member(self):
        user, member = self.team[0]
        with tenant_context(org_id=self.acme.id):
            entry = services.record_external_cpd(
                org_id=self.acme.id,
                member=member,
                title="Course",
                provider="",
                completed_on="2026-11-01",
                hours=1,
            )
        self.as_(user)  # a learner cannot verify, not even their own entry
        self.assertEqual(self.post(f"/people/{member.id}/cpd/{entry.id}/verify").status_code, 403)
        self.as_(self.boss)  # unit managers are not CPD verifiers (decision: HR + company admin)
        self.assertEqual(self.post(f"/people/{member.id}/cpd/{entry.id}/verify").status_code, 403)
        self.as_(self.hr)  # the entry must belong to the person in the URL
        self.assertEqual(self.post(f"/people/{self.m_sam.id}/cpd/{entry.id}/verify").status_code, 404)
        self.as_(self.owner)  # company owner may verify
        self.assertEqual(self.post(f"/people/{member.id}/cpd/{entry.id}/verify").status_code, 200)
        self.as_(self.other_owner)  # another company cannot reach it
        r = self.client.post(
            f"{API}/people/{member.id}/cpd/{entry.id}/verify", HTTP_X_ORG_ID=str(self.beta.id)
        )
        self.assertEqual(r.status_code, 404)

    # ---------------------------------------------------------------- qualification removal
    def test_hr_removes_a_qualification(self):
        _, member = self.team[1]
        with tenant_context(org_id=self.acme.id):
            q = services.create_qualification(org_id=self.acme.id, name="SMSTS")
            mq = services.award_qualification(org_id=self.acme.id, member=member, qualification=q)
        self.as_(self.team[0][0])
        self.assertEqual(self.delete(f"/people/{member.id}/qualifications/{mq.id}").status_code, 403)
        self.as_(self.hr)
        self.assertEqual(self.delete(f"/people/{self.m_sam.id}/qualifications/{mq.id}").status_code, 404)
        self.assertEqual(self.delete(f"/people/{member.id}/qualifications/{mq.id}").status_code, 200)
        self.assertEqual(self.delete(f"/people/{member.id}/qualifications/{mq.id}").status_code, 404)
        with tenant_context(org_id=self.acme.id):
            self.assertFalse(MemberQualification.objects.filter(pk=mq.id).exists())
            self.assertEqual(self.get("/qualifications").status_code, 200)

    # ---------------------------------------------------------------- wellbeing summaries
    def test_summary_is_withheld_below_minimum_group(self):
        self.assertEqual(WELLBEING_MIN_RESPONDENTS, 5)
        for user, _ in self.team[:4]:
            self.checkin(user)
        self.rollup()
        self.as_(self.hr)
        s = self.get("/wellbeing/summary").json()
        self.assertEqual((s["scope"], s["respondents"], s["enough_responses"]), ("company", 4, False))
        self.assertIsNone(s["mean"])
        self.assertEqual(s["bands"], [])

    def test_summary_shows_mean_and_bands_without_answers(self):
        for (user, _), score in zip(self.team, (90, 80, 60, 45, 20), strict=True):
            self.checkin(user, score)
        self.as_(self.hr)
        # nothing moves until the nightly rollup, so a before/after read reveals nobody
        self.assertEqual(self.get("/wellbeing/summary").json()["respondents"], 0)
        self.rollup()
        s = self.get("/wellbeing/summary").json()
        self.assertTrue(s["enough_responses"])
        self.assertEqual(Decimal(str(s["mean"])), Decimal("59.0"))
        self.assertEqual(
            {b["band"]: b["count"] for b in s["bands"]},
            {"flourishing": 2, "steady": 1, "under_strain": 1, "needs_support": 1},
        )
        self.assertNotIn("answers", s)
        # the manager sees their own unit, not another one
        self.as_(self.boss)
        self.assertEqual(self.get("/wellbeing/summary").json()["respondents"], 5)
        # per-person aggregate: only for people the manager covers
        self.assertTrue(
            self.get(f"/people/{self.team[0][1].id}/wellbeing/aggregate").json()["enough_responses"]
        )
        self.assertEqual(self.get(f"/people/{self.m_sam.id}/wellbeing/aggregate").status_code, 403)
        # a plain learner has no summary access
        self.as_(self.sam)
        self.assertEqual(self.get("/wellbeing/summary").status_code, 403)

    def test_assigned_line_manager_gets_their_unit(self):
        user, member = self.team[0]
        with tenant_context(org_id=self.acme.id):
            OrgRoleAssignment.objects.create(
                org=self.acme, member=self.m_sam, code="line_manager", unit=self.ops, assigned_by=self.owner
            )
        self.as_(self.sam)
        self.assertEqual(self.get("/wellbeing/summary").json()["scope"], "team")
        self.assertEqual(self.get(f"/people/{member.id}/wellbeing/aggregate").status_code, 200)

    # ---------------------------------------------------------------- quarters, activity, jobs
    def test_rollup_is_idempotent_and_counts_hours(self):
        user, member = self.team[0]
        now = timezone.now()
        with tenant_context(org_id=self.acme.id, staff=True):
            MemberActivity.objects.create(
                org=self.acme,
                member=member,
                category="media",
                started_at=now - timedelta(hours=2),
                ended_at=now - timedelta(hours=1),
                seconds=5400,
            )
        self.checkin(user, 70)
        tasks.rollup_org_quarter_task(str(self.acme.id))
        tasks.rollup_org_quarter_task(str(self.acme.id))
        year, quarter = current_period()
        with tenant_context(org_id=self.acme.id):
            rows = MemberQuarter.objects.filter(org=self.acme, member=member, year=year, quarter=quarter)
            self.assertEqual(rows.count(), 1)
            self.assertEqual(rows[0].hours_worked, Decimal("1.50"))
            self.assertEqual(rows[0].wellbeing_score, Decimal("70.00"))

        self.as_(user)
        page = self.get("/me/quarters").json()
        self.assertEqual((page["items"][0]["year"], page["items"][0]["quarter"]), (year, quarter))
        acts = self.get("/me/activity").json()
        self.assertEqual([a["seconds"] for a in acts["items"]], [5400])
        self.assertEqual(self.get("/me/activity?start=2026-12-05&end=2026-12-01").status_code, 400)
        self.assertEqual(self.get("/me/activity?cursor=bad").status_code, 400)

    def test_activity_keyset_pages(self):
        user, member = self.team[0]
        now = timezone.now()
        with tenant_context(org_id=self.acme.id, staff=True):
            for i in range(3):
                start = now - timedelta(hours=i + 1)
                MemberActivity.objects.create(
                    org=self.acme,
                    member=member,
                    category="reading",
                    started_at=start,
                    ended_at=start + timedelta(minutes=10),
                    seconds=600,
                )
        self.as_(user)
        first = self.get("/me/activity?limit=2").json()
        self.assertEqual(len(first["items"]), 2)
        second = self.get(f"/me/activity?limit=2&cursor={first['next_cursor']}").json()
        self.assertEqual(len(second["items"]), 1)
        self.assertIsNone(second["next_cursor"])
        ids = {a["id"] for a in first["items"]} | {a["id"] for a in second["items"]}
        self.assertEqual(len(ids), 3)

    def test_next_quarter_rows_and_cpd_cache(self):
        _, member = self.team[0]
        year, quarter = current_period()
        with tenant_context(org_id=self.acme.id, staff=True):
            made = services.create_quarter_rows(org_id=self.acme.id, year=year, quarter=quarter)
            self.assertGreater(made, 0)
            self.assertEqual(services.create_quarter_rows(org_id=self.acme.id, year=year, quarter=quarter), 0)
            CpdEntry.objects.create(
                org=self.acme,
                member=member,
                kind="external",
                title="X",
                completed_on=timezone.now().date(),
                hours=Decimal("3.25"),
            )
        tasks.refresh_cpd_cache_task()
        with tenant_context(org_id=self.acme.id):
            self.assertEqual(MemberProfile.objects.get(member=member).cpd_hours_cached, Decimal("3.25"))

    def test_wellbeing_reminder_skips_done_and_deduplicates(self):
        from apps.engagement.models import Notification

        done_user, _ = self.team[0]
        self.checkin(done_user)
        first = tasks.wellbeing_reminder_task()
        self.assertGreater(first, 0)
        self.assertEqual(tasks.wellbeing_reminder_task(), 0)  # same week: nothing new
        with tenant_context(staff=True):
            got = set(
                Notification.objects.filter(kind="wellbeing_reminder").values_list("user_id", flat=True)
            )
        self.assertNotIn(done_user.id, got)
        self.assertIn(self.sam.id, got)
