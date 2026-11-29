"""No database or network: manual access policy and evidence preservation."""
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4

from django.test import SimpleTestCase
from django.utils import timezone
from pydantic import ValidationError

from apps.learning import manual_access as manual
from apps.platform.console import enrolments
from core.errors import ServiceError


class ManualAccessTests(SimpleTestCase):
    def setUp(self):
        self.actor = SimpleNamespace(is_superuser=True)
        self.user = SimpleNamespace(pk=uuid4())
        self.course = SimpleNamespace(id=uuid4(), access_days=30)
        self.record = SimpleNamespace(pk=uuid4(), org_id=None, source="admin_grant",
            status="completed", access_expires_at=timezone.now() + timedelta(days=10),
            completed_at=timezone.now(), completed_version_id=uuid4(), progress_pct=100,
            user_id=self.user.pk, course_id=self.course.id, user=self.user, save=Mock())
        self.enrollments = self.enterContext(patch.object(manual.Enrollment, "objects"))
        self.enrollments.select_for_update.return_value.select_related.return_value.get.return_value = self.record
        self.enrollments.filter.return_value.exclude.return_value.first.return_value = None
        self.enterContext(patch.object(manual.User, "objects"))
        self.orders = self.enterContext(patch.object(manual.OrderItem, "objects"))
        self.orders.filter.return_value.exists.return_value = False
        self.ents = self.enterContext(patch.object(manual.ContentEntitlement, "objects"))
        self.ents.filter.return_value.filter.return_value.exists.return_value = False
        self.enterContext(patch.object(manual.Lecture, "objects"))
        self.enterContext(patch.object(manual.LectureResource, "objects"))
        self.staged = self.enterContext(patch.object(manual.access, "has_staged_course_access", return_value=False))
        self.subscription = self.enterContext(patch.object(manual.access, "_subscription_allows", return_value=False))
        self.resolve = self.enterContext(patch.object(manual.access, "resolve", return_value=SimpleNamespace(reason_code="no_access")))
        self.enrol = self.enterContext(patch.object(manual.services, "enrol", return_value=self.record))

    def grant(self, **kwargs):
        return manual.grant.__wrapped__(user=self.user, course=self.course, actor=self.actor, **kwargs)

    def change(self, action):
        return manual.change_access.__wrapped__(enrollment=self.record, action=action)

    def test_default_custom_and_unlimited_windows(self):
        now = timezone.now()
        with patch.object(manual.timezone, "now", return_value=now):
            for duration, days, expected in [("default", None, now + timedelta(days=30)),
                                              ("custom", 7, now + timedelta(days=7)),
                                              ("unlimited", None, None)]:
                self.grant(duration=duration, days=days)
                self.assertEqual(self.enrol.call_args.kwargs["access_expires_at"], expected)
                self.assertEqual(self.enrol.call_args.kwargs["source"], "admin_grant")

    def test_only_superusers_override_duration(self):
        self.actor.is_superuser = False
        for duration in ("custom", "unlimited"):
            with self.assertRaises(ServiceError):
                self.grant(duration=duration, days=7 if duration == "custom" else None)
        self.enrol.assert_not_called()

    def test_invalid_duration_rejected(self):
        for duration, days in [("custom", None), ("custom", 0), ("custom", 36501), ("default", 7), ("bad", None)]:
            with self.assertRaises(ServiceError):
                self.grant(duration=duration, days=days)

    def test_existing_purchase_or_history_never_changed(self):
        self.enrollments.filter.return_value.exclude.return_value.first.return_value = self.record
        for status in ("active", "completed", "expired", "revoked"):
            self.record.status, self.record.source = status, "purchase"
            result, created = self.grant()
            self.assertIs(result, self.record)
            self.assertFalse(created)
            self.record.save.assert_not_called()
        self.enrol.assert_not_called()

    def test_grant_cannot_bypass_explicit_deny(self):
        self.resolve.return_value.reason_code = manual.access.R_DENY_REVOKED
        with self.assertRaises(ServiceError):
            self.grant()
        self.enrol.assert_not_called()

    def test_company_assignment_keeps_existing_duration_behavior(self):
        org = SimpleNamespace(id=uuid4())
        self.grant(org=org)
        self.assertEqual(self.enrol.call_args.kwargs["source"], "organization")
        self.assertEqual(self.enrol.call_args.kwargs["org_id"], org.id)
        self.assertIsNone(self.enrol.call_args.kwargs["access_expires_at"])
        self.resolve.assert_not_called()
        with self.assertRaises(ServiceError):
            self.grant(org=org, duration="unlimited")

    def test_revoke_restore_preserves_completion_and_expiry(self):
        evidence = (self.record.completed_at, self.record.completed_version_id,
                    self.record.progress_pct, self.record.access_expires_at)
        self.change("revoke")
        self.assertEqual(self.record.status, "revoked")
        self.change("restore")
        self.assertEqual(self.record.status, "completed")
        self.assertEqual(evidence, (self.record.completed_at, self.record.completed_version_id,
                                  self.record.progress_pct, self.record.access_expires_at))
        self.record.save.assert_called_with(update_fields=["status", "updated_at"])

    def test_restore_does_not_extend_expiry(self):
        self.record.status = "revoked"
        self.record.access_expires_at = timezone.now() - timedelta(seconds=1)
        with self.assertRaises(ServiceError):
            self.change("restore")
        self.record.save.assert_not_called()

    def test_only_revoked_manual_grants_can_restore(self):
        with self.assertRaises(ServiceError):
            self.change("restore")
        for source in ("purchase", "organization", "subscription", "instalment", "free"):
            self.record.source = source
            with self.assertRaises(ServiceError):
                self.change("revoke")
        self.record.save.assert_not_called()

    def test_independent_entitlement_staged_and_subscription_block_mutation(self):
        self.ents.filter.return_value.filter.return_value.exists.return_value = True
        with self.assertRaises(ServiceError):
            self.change("revoke")
        self.ents.filter.return_value.filter.return_value.exists.return_value = False
        for other in (self.staged, self.subscription):
            other.return_value = True
            with self.assertRaises(ServiceError):
                self.change("revoke")
            other.return_value = False
        self.record.save.assert_not_called()

    def test_company_changes_rejected(self):
        self.record.org_id = uuid4()
        with self.assertRaises(ServiceError):
            self.change("revoke")
        self.record.save.assert_not_called()

    def test_purchase_history_blocks_revoke_and_restore_even_with_manual_source(self):
        self.orders.filter.return_value.exists.return_value = True
        for action in ("revoke", "restore"):
            with self.assertRaises(ServiceError):
                self.change(action)
        self.record.save.assert_not_called()

    def test_request_contract_requires_reason_and_disallows_progress_edit(self):
        with self.assertRaises(ValidationError):
            enrolments.ConsoleEnrolmentCreateIn(user_ids=[uuid4()], course_ids=[uuid4()])
        with self.assertRaises(ValidationError):
            enrolments.ConsoleEnrolmentPatchIn(status="completed", progress_pct=100)
        with self.assertRaises(ValidationError):
            enrolments.ConsoleEnrolmentCreateIn(user_ids=[], course_ids=[uuid4()], reason="Support grant")

    def test_whitespace_reason_rejected_before_any_grant(self):
        body = enrolments.ConsoleEnrolmentCreateIn(user_ids=[uuid4()], course_ids=[uuid4()], reason="   ")
        with patch.object(enrolments, "staff"), self.assertRaises(ServiceError):
            enrolments.create_enrolment.__wrapped__(SimpleNamespace(user=self.actor), body)
        self.enrol.assert_not_called()

    def test_student_picker_searches_name_email_and_uses_bounded_cursor(self):
        first = SimpleNamespace(id=uuid4(), full_name="Ada Learner", email="ada@example.test")
        second = SimpleNamespace(id=uuid4(), full_name="Other", email="other@example.test")
        manager = Mock()
        query = manager.filter.return_value
        query.filter.return_value = query
        query.order_by.return_value = [first, second]
        with patch.object(enrolments, "staff"), patch.object(enrolments, "learner_accounts", return_value=manager):
            result = enrolments.enrolment_picker(Mock(), kind="students", q=" ada ", limit=1)
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["detail"], first.email)
        self.assertIsNotNone(result["next_cursor"])
        search = query.filter.call_args.args[0]
        self.assertEqual(search.connector, "OR")
        self.assertEqual(dict(search.children), {"full_name__icontains": "ada", "email__icontains": "ada"})
        query.order_by.assert_called_once_with("-id")

    def test_batch_deduplicates_pairs_and_audits_reason_and_skips(self):
        user_id, course_id = uuid4(), uuid4()
        body = enrolments.ConsoleEnrolmentCreateIn(user_ids=[user_id, user_id],
            course_ids=[course_id, course_id], reason=" Support exception ")
        self.record.id = self.record.pk
        self.user.id = self.user.pk
        with patch.object(enrolments, "staff"), patch.object(enrolments, "get_object_or_404", side_effect=[self.user, self.course]), patch.object(enrolments.manual_access, "grant", return_value=(self.record, False)) as grant, patch.object(enrolments, "audit_request") as audit:
            result = enrolments.create_enrolment.__wrapped__(SimpleNamespace(user=self.actor), body)
        self.assertEqual(result, {"created": 0, "skipped": 1})
        grant.assert_called_once()
        self.assertEqual(audit.call_args.args[1], "enrolment.skip")
        self.assertEqual(audit.call_args.args[4]["reason"], "Support exception")

    def test_bulk_limit_fails_before_mutation(self):
        body = enrolments.ConsoleEnrolmentCreateIn(user_ids=[uuid4() for _ in range(50)],
            course_ids=[uuid4() for _ in range(5)], reason="Support exception")
        with patch.object(enrolments, "staff"), self.assertRaises(ServiceError):
            enrolments.create_enrolment.__wrapped__(SimpleNamespace(user=self.actor), body)
        self.enrol.assert_not_called()
