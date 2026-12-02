"""Local learner rights/history. No LMS student or account is ever created."""

from django.db import models
from django.db.models import Q

from core.db import table
from core.models import MixedTenantModel


class LmsAccess(MixedTenantModel):
    source_course = models.ForeignKey(
        "catalog.LmsCourse", on_delete=models.PROTECT, related_name="access_grants"
    )
    revision = models.ForeignKey(
        "catalog.LmsContentRevision", on_delete=models.PROTECT, related_name="access_grants"
    )
    enrollment = models.OneToOneField(
        "learning.Enrollment", on_delete=models.PROTECT, null=True, blank=True, related_name="lms_access"
    )
    status = models.CharField(
        max_length=16, default="active", choices=[("active", "Active"), ("revoked", "Revoked")]
    )
    access_expires_at = models.DateTimeField(null=True, blank=True)
    granted_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    grant_key = models.CharField(max_length=160, unique=True)
    entitlement_scope = models.JSONField(default=dict)

    class Meta:
        db_table = table("learning", "lms_access")
        constraints = [
            models.UniqueConstraint(
                fields=["org", "user", "source_course"],
                condition=Q(status="active"),
                nulls_distinct=False,
                name="uq_lms_active_learner_access",
            )
        ]


class LmsProgress(MixedTenantModel):
    access = models.ForeignKey(LmsAccess, on_delete=models.PROTECT, related_name="progress")
    revision = models.ForeignKey("catalog.LmsContentRevision", on_delete=models.PROTECT, related_name="+")
    component_id = models.CharField(max_length=128)
    position_sec = models.PositiveIntegerField(default=0)
    duration_seconds = models.PositiveIntegerField(default=0)
    watched_intervals = models.JSONField(default=list)
    last_heartbeat_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    response = models.TextField(blank=True, max_length=20000)

    class Meta:
        db_table = table("learning", "lms_progress")
        constraints = [
            models.UniqueConstraint(
                fields=["access", "revision", "component_id"], name="uq_lms_component_progress"
            )
        ]


class LmsAttempt(MixedTenantModel):
    access = models.ForeignKey(LmsAccess, on_delete=models.PROTECT, related_name="attempts")
    revision = models.ForeignKey("catalog.LmsContentRevision", on_delete=models.PROTECT, related_name="+")
    component_id = models.CharField(max_length=128)
    attempt_no = models.PositiveIntegerField()
    status = models.CharField(max_length=16, default="in_progress")
    question_snapshot = models.JSONField(default=dict)
    answers = models.JSONField(default=dict)
    result = models.JSONField(default=dict)
    started_at = models.DateTimeField()
    submitted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = table("learning", "lms_attempts")
        constraints = [
            models.UniqueConstraint(
                fields=["access", "component_id", "attempt_no"], name="uq_lms_attempt_number"
            ),
            models.UniqueConstraint(
                fields=["access", "component_id"],
                condition=Q(status="in_progress"),
                name="uq_lms_open_attempt",
            ),
        ]
