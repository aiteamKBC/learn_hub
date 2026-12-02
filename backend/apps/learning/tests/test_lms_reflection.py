"""Owned seven-step reflections, marking, proof separation and publication."""

import json
from copy import deepcopy
from unittest.mock import patch

from django.utils import timezone

from apps.catalog.lms_readiness import review as readiness
from apps.learning import lms_completion, lms_services
from apps.learning.lms_models import LmsAttempt, LmsProgress
from apps.learning.lms_work_models import LmsSubmission, LmsWorkFile
from apps.learning.lms_work_rules.reflection_policy import BENEFITS, engine, reflection_checks
from core.errors import ServiceError
from core.tenancy import tenant_context
from core.tests.base import SchemaTransactionTestCase

from . import test_lms_work as monthly_tests


def answers():
    return {
        "learningReflection": " ".join(["learning"] * 100),
        "claims": [{"code": "K1", "explanation": "Used the actual standard", "before": 2, "after": 4}],
        "applicationType": "plan",
        "applicationText": "Apply this learning to the next project.",
        "evidence": [],
        "evidenceConsent": False,
        "selectedBenefits": [BENEFITS[0]],
        "benefitExplanation": "Better project planning.",
        "actualTimeHours": 0.5,
        "dateCompleted": "2026-12-02",
        "paidHours": "yes",
        "otjhConfirmed": True,
        "signedDeclaration": True,
    }


class LocalReflectionTests(SchemaTransactionTestCase):
    def setUp(self):
        monthly_tests.LocalLmsWorkTests.setUp(self)
        self.component.update(
            type="reading", reflection_required=True, coach_validation_required=True, has_body=True
        )
        self.component["settings"] = {"reflectionPrompt": "How will you apply this learning?"}
        self.component["reflection_requirements"] = {
            "engine": engine(),
            "ksbs": [{"code": "K1", "title": "Knowledge", "description": "Authored standard"}],
            "benefits": list(BENEFITS),
            "calendar": {"today": "2026-12-02", "coveredYears": [2026, 2027, 2028], "bankHolidays": []},
            "expected_otjh": 1,
            "evidence_required": False,
        }
        self.component.pop("work_requirements")
        self.url = f"/api/v1/learning/lms/{self.access.pk}/components/c1/reflection"
        for target in (
            "apps.learning.lms_reflection.component_for",
            "apps.learning.lms_services.component_for",
        ):
            reader = patch(target, side_effect=lambda *a, **k: deepcopy(self.component))
            reader.start()
            self.addCleanup(reader.stop)

    def save(self, value=None, version=0):
        return self.client.patch(
            self.url,
            json.dumps(
                {
                    "expected_version": version,
                    "source_revision": self.component["source_revision"],
                    "answers": answers() if value is None else value,
                }
            ),
            content_type="application/json",
        )

    def submit(self):
        saved = self.save()
        self.assertEqual(saved.status_code, 200, saved.content)
        self.assertEqual(len(saved.json()["checks"]), 7)
        response = self.client.post(
            self.url + "/submit",
            json.dumps({"expected_version": saved.json()["version"]}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def mark(self, document, decision="accepted"):
        self.client.force_login(self.staff)
        response = self.client.post(
            f"/api/v1/console/lms-work/{document['id']}/review",
            json.dumps(
                {
                    "expected_version": document["version"],
                    "decision": decision,
                    "feedback": "Reviewed the learning, application and actual source claims.",
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def test_seven_step_reflection_submits_and_reading_completes_only_after_review(self):
        page = self.client.get(self.url)
        self.assertEqual(page.status_code, 200, page.content)
        self.assertEqual(page.json()["prompt"], "How will you apply this learning?")
        with tenant_context(user_id=self.user.pk), self.assertRaises(ServiceError):
            lms_services.save_progress(
                user=self.user, access_id=self.access.pk, component_id="c1", complete=True
            )
        submitted = self.submit()
        with tenant_context(user_id=self.user.pk):
            self.assertFalse(LmsProgress.objects.exists())
            LmsWorkFile.objects.create(
                access=self.access,
                user=self.user,
                component_id="c1",
                purpose="evidence",
                filename="Unused.pdf",
                storage_key=f"lms-work/{self.access.pk}/unused/ready/unused.pdf",
                mime_type="application/pdf",
                size_bytes=9,
                status="ready",
            )
        self.client.force_login(self.staff)
        detail = self.client.get(f"/api/v1/console/lms-work/{submitted['id']}")
        self.assertEqual(detail.status_code, 200, detail.content)
        self.assertEqual(detail.json()["files"], [])
        accepted = self.mark(submitted)
        with tenant_context(staff=True):
            self.assertIsNotNone(LmsProgress.objects.get().completed_at)
            row = LmsSubmission.objects.get()
            self.assertEqual(row.source_context["workflow"], "reflection")
            self.assertEqual(row.revisions.count(), 3)
        self.client.force_login(self.user)
        self.assertEqual(self.save(version=accepted["version"]).status_code, 409)

    def test_incomplete_unknown_ksb_unowned_evidence_and_policy_changes_fail_closed(self):
        value = answers() | {
            "claims": [{"code": "K99", "explanation": "Unknown", "before": 2, "after": 4}],
            "evidence": ["foreign-file"],
            "evidenceConsent": True,
        }
        saved = self.save(value)
        self.assertEqual(saved.status_code, 200, saved.content)
        self.assertFalse(all(check["passed"] for check in saved.json()["checks"]))
        denied = self.client.post(
            self.url + "/submit", json.dumps({"expected_version": 1}), content_type="application/json"
        )
        self.assertEqual(denied.status_code, 409)
        self.component["reflection_requirements"]["engine"] = "unknown"
        self.assertEqual(self.client.get(self.url).status_code, 409)
        with tenant_context(user_id=self.user.pk):
            self.assertEqual(LmsSubmission.objects.get().status, "draft")

    def test_partial_reflection_needs_revision_and_does_not_complete_the_activity(self):
        partial = self.mark(self.submit(), "partial")
        with tenant_context(staff=True):
            self.assertFalse(LmsProgress.objects.exists())
        self.client.force_login(self.user)
        revised = self.save(version=partial["version"])
        self.assertEqual(revised.status_code, 200, revised.content)
        self.assertEqual(revised.json()["status"], "draft")

    def test_source_outage_does_not_undo_review_and_completion_recovers_on_return(self):
        submitted = self.submit()
        with patch(
            "apps.learning.lms_work.component_for",
            side_effect=ServiceError("source_unavailable", "Unavailable", status=503),
        ):
            self.mark(submitted)
        with tenant_context(staff=True):
            self.assertEqual(LmsSubmission.objects.get().status, "accepted")
            self.assertFalse(LmsProgress.objects.exists())
        self.client.force_login(self.user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["document"]["status"], "accepted")
        with tenant_context(user_id=self.user.pk):
            self.assertIsNotNone(LmsProgress.objects.get().completed_at)

    def test_tutor_acceptance_does_not_replace_a_passed_quiz_or_watched_video(self):
        self.component["type"] = "quiz"
        self.mark(self.submit())
        with tenant_context(staff=True):
            self.assertFalse(LmsProgress.objects.exists())
            LmsAttempt.objects.create(
                user=self.user,
                access=self.access,
                revision=self.access.revision,
                component_id="other",
                attempt_no=1,
                status="graded",
                result={"passed": True},
                started_at=timezone.now(),
            )
            self.assertFalse(lms_completion.complete_reviewed(self.access, self.component))
            LmsAttempt.objects.create(
                user=self.user,
                access=self.access,
                revision=self.access.revision,
                component_id="c1",
                attempt_no=1,
                status="graded",
                result={"passed": True},
                started_at=timezone.now(),
            )
            self.assertTrue(lms_completion.complete_reviewed(self.access, self.component))
            LmsProgress.objects.all().delete()
            self.component.update(
                type="video", settings={"durationSeconds": 100, "requiredProgressPercentage": 90}
            )
            self.assertFalse(lms_completion.complete_reviewed(self.access, self.component))
            LmsProgress.objects.create(
                access=self.access,
                revision=self.access.revision,
                user=self.user,
                component_id="c1",
                watched_intervals=[[0, 90]],
            )
            self.assertTrue(lms_completion.complete_reviewed(self.access, self.component))

    def test_another_learner_cannot_read_work_and_publication_checks_the_shared_outline_engine(self):
        self.assertEqual(self.save().status_code, 200)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        outline = {"reflection_engine": engine(), "components": [self.component]}
        with (
            tenant_context(staff=True),
            patch("apps.learning.lms_services.content_outline", return_value=outline),
        ):
            self.assertEqual(readiness(self.course, self.course.latest_revision)[0], [])
            outline["reflection_engine"] = "unknown"
            self.assertIn("reflection_policy_review", readiness(self.course, self.course.latest_revision)[0])

    def test_pure_policy_matches_its_source_hash_and_empty_programmes_do_not_get_fake_codes(self):
        self.assertTrue(
            all(row["passed"] for row in reflection_checks(answers(), allowed_ksbs={"K1"}, files={}))
        )
        self.assertTrue(
            all(
                row["passed"]
                for row in reflection_checks(answers() | {"claims": []}, allowed_ksbs=set(), files={})
            )
        )
