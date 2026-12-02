"""Source monthly policy parity with explicit local ownership and time aggregates."""

from copy import deepcopy
from datetime import date

from django.core import signing
from django.test import SimpleTestCase

from apps.learning.lms_work_rules import engine, evaluate
from apps.learning.lms_work_rules.monthly_assignment import presentation_fingerprint

ENGINE = "apprentice-monthly-v1:a9532e75cbcbbafa11a44ec3cc26915189e4736d3494225b5905b7c472a97033"


def payload():
    paragraph = " ".join(["learning"] * 20)
    monthly = {
        key: paragraph
        for key in (
            "understood",
            "gainedSkills",
            "lmsReflection",
            "integratedReflection",
            "careerImpact",
            "jobImpact",
            "employerImpact",
            "actionPlan",
            "epaPreparedness",
        )
    }
    monthly.update(
        {
            key: True
            for key in (
                "plannedReviewed",
                "newKnowledge",
                "newSkills",
                "sharingConsent",
                "employerBenefit",
                "presentationReviewed",
            )
        }
    )
    monthly.update(
        month="2026-12",
        timeEntries=[{"topic": "Practice", "date": "2026-12-01", "hours": 1}],
        claims=[{"code": "K1", "explanation": paragraph, "evidenceIds": []}],
        evidence=[],
        slides=[{"title": "Learning", "body": paragraph}],
    )
    result = {
        "learnerKind": "commercial",
        "learnerId": "123",
        "activityId": "c1",
        "activityType": "assignment",
        "assignmentTopicId": "1",
        "assignmentAnswer": " ".join(["answer"] * 120),
        "whatYouLearned": paragraph,
        "businessImpact": paragraph,
        "actualTimeHours": 1,
        "monthlyAssignment": monthly,
    }
    result["monthlyAssignment"]["presentationToken"] = signing.dumps(
        presentation_fingerprint(result), salt="monthly-assignment-pptx"
    )
    return result


class SourceWorkPolicyTests(SimpleTestCase):
    def checks(self, value, **changes):
        arguments = {
            "files": {},
            "meeting_booked": True,
            "allowed_ksbs": {"K1"},
            "claimed_hours": {},
            "today": date(2026, 12, 2),
            **changes,
        }
        return {check["key"]: check["passed"] for check in evaluate(value, **arguments)}

    def test_pinned_ast_identity_and_complete_thirteen_checks(self):
        self.assertEqual(engine(), ENGINE)
        checks = self.checks(payload())
        self.assertEqual(len(checks), 13)
        self.assertTrue(all(checks.values()), checks)

    def test_no_booking_or_foreign_ksb_can_be_fabricated_by_client_fields(self):
        value = payload()
        value["monthlyAssignment"]["meetingKey"] = "a-client-supplied-meeting"
        checks = self.checks(value, meeting_booked=False, allowed_ksbs={"K2"})
        self.assertFalse(checks["meeting"])
        self.assertFalse(checks["ksbs"])

    def test_eight_hour_limit_counts_other_saved_assignments_and_drafts(self):
        self.assertFalse(self.checks(payload(), claimed_hours={"2026-12-01": "7.5"})["hours"])
        self.assertTrue(self.checks(payload(), claimed_hours={"2026-12-01": "7"})["hours"])

    def test_working_dates_and_aggregate_hours_follow_source_rules(self):
        for day in ("2026-11-29", "2026-12-25", "2026-12-03"):
            with self.subTest(day=day):
                value = payload()
                value["monthlyAssignment"]["timeEntries"][0]["date"] = day
                self.assertFalse(self.checks(value)["hours"])
        value = payload()
        value["actualTimeHours"] = 2
        self.assertFalse(self.checks(value)["hours"])

    def test_a_changed_deck_or_answer_invalidates_the_export_token(self):
        original = payload()
        changed = deepcopy(original)
        changed["assignmentAnswer"] += " changed"
        self.assertFalse(self.checks(changed)["presentation"])
        changed = deepcopy(original)
        changed["monthlyAssignment"]["slides"][0]["body"] = "Different slide"
        self.assertFalse(self.checks(changed)["presentation"])

    def test_only_server_owned_files_can_replace_answers_or_presentation(self):
        value = payload()
        value["assignmentAnswer"] = "Short answer"
        value["monthlyAssignment"].update(
            answerFile={"id": "file1", "name": "answer.pdf"}, uploadedPresentation={"id": "file2"}
        )
        self.assertFalse(self.checks(value)["answer"])
        files = {
            "file1": {"purpose": "answer", "filename": "answer.pdf", "size_bytes": 500},
            "file2": {"purpose": "presentation", "filename": "deck.pptx", "size_bytes": 1000},
        }
        self.assertTrue(self.checks(value, files=files)["answer"])
        self.assertTrue(self.checks(value, files=files)["presentation"])
        self.assertFalse(self.checks(value)["presentation"])

    def test_missing_local_dependencies_never_fall_back_to_source_records(self):
        with self.assertRaises(ValueError):
            self.checks(payload(), claimed_hours=None)
