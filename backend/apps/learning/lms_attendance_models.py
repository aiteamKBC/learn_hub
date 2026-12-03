"""Destination staff attendance evidence; never an LMS or Teams register write."""

from django.conf import settings
from django.db import models

from core.db import table
from core.models import MixedTenantModel


class LmsAttendance(MixedTenantModel):
    access = models.ForeignKey("learning.LmsAccess", on_delete=models.PROTECT, related_name="attendance")
    occurrence_id = models.CharField(max_length=128)
    component_id = models.CharField(max_length=128, blank=True)
    status = models.CharField(max_length=16, choices=[("present", "Present"), ("absent", "Absent")])
    attended_seconds = models.PositiveIntegerField(null=True, blank=True)
    completion_override = models.BooleanField(default=False)
    occurrence_fingerprint = models.CharField(max_length=64)
    source_context = models.JSONField(default=dict)
    reason = models.TextField(max_length=2000)
    evidence_reference = models.CharField(max_length=1000, blank=True)
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    verified_at = models.DateTimeField()
    version = models.PositiveIntegerField(default=1)

    class Meta:
        db_table = table("learning", "lms_attendance")
        constraints = [
            models.UniqueConstraint(fields=["access", "occurrence_id"], name="uq_lms_attendance_occurrence")
        ]


class LmsAttendanceRevision(MixedTenantModel):
    attendance = models.ForeignKey(LmsAttendance, on_delete=models.PROTECT, related_name="revisions")
    version = models.PositiveIntegerField()
    snapshot = models.JSONField(default=dict)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")

    class Meta:
        db_table = table("learning", "lms_attendance_revisions")
        constraints = [
            models.UniqueConstraint(fields=["attendance", "version"], name="uq_lms_attendance_revision")
        ]
