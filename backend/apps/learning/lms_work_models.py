"""Local student work, review history, private uploads and coaching bookings."""

from django.conf import settings
from django.db import models

from core.db import table
from core.models import BaseModel, MixedTenantModel


class LmsSubmission(MixedTenantModel):
    access = models.ForeignKey("learning.LmsAccess", on_delete=models.PROTECT, related_name="submissions")
    component_id = models.CharField(max_length=128)
    topic_id = models.CharField(max_length=2, blank=True)
    status = models.CharField(
        max_length=16,
        default="draft",
        choices=[
            ("draft", "Draft"),
            ("submitted", "Submitted"),
            ("accepted", "Accepted"),
            ("returned", "Returned for revision"),
            ("partial", "Partially accepted"),
        ],
    )
    payload = models.JSONField(default=dict)
    checks = models.JSONField(default=list)
    source_context = models.JSONField(default=dict)
    version = models.PositiveIntegerField(default=1)
    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+", null=True, blank=True
    )
    feedback = models.TextField(blank=True, max_length=20000)

    class Meta:
        db_table = table("learning", "lms_submissions")
        constraints = [
            models.UniqueConstraint(fields=["access", "component_id", "topic_id"], name="uq_lms_work_topic")
        ]
        indexes = [models.Index(fields=["status", "-id"], name="ix_lms_work_queue")]


class LmsWorkRevision(MixedTenantModel):
    submission = models.ForeignKey(LmsSubmission, on_delete=models.PROTECT, related_name="revisions")
    version = models.PositiveIntegerField()
    status = models.CharField(max_length=16)
    payload = models.JSONField(default=dict)
    checks = models.JSONField(default=list)
    source_context = models.JSONField(default=dict)
    feedback = models.TextField(blank=True, max_length=20000)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")

    class Meta:
        db_table = table("learning", "lms_work_revisions")
        constraints = [models.UniqueConstraint(fields=["submission", "version"], name="uq_lms_work_revision")]


class LmsWorkFile(MixedTenantModel):
    access = models.ForeignKey("learning.LmsAccess", on_delete=models.PROTECT, related_name="work_files")
    component_id = models.CharField(max_length=128)
    purpose = models.CharField(
        max_length=16,
        choices=[("answer", "Answer document"), ("evidence", "Evidence"), ("presentation", "Presentation")],
    )
    filename = models.CharField(max_length=255)
    storage_key = models.CharField(max_length=500, unique=True)
    mime_type = models.CharField(max_length=160)
    size_bytes = models.PositiveBigIntegerField()
    status = models.CharField(
        max_length=16,
        default="uploading",
        choices=[("uploading", "Uploading"), ("ready", "Ready"), ("rejected", "Rejected")],
    )

    class Meta:
        db_table = table("learning", "lms_work_files")
        indexes = [models.Index(fields=["access", "component_id", "-id"], name="ix_lms_work_files")]


class LmsCoachingSlot(BaseModel):
    source_course = models.ForeignKey(
        "catalog.LmsCourse", on_delete=models.PROTECT, related_name="coaching_slots"
    )
    coach = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    join_url = models.URLField(max_length=2000, blank=True)
    reserved_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = table("learning", "lms_coaching_slots")
        indexes = [models.Index(fields=["source_course", "starts_at"], name="ix_lms_coaching_slots")]


class LmsCoachingBooking(MixedTenantModel):
    access = models.ForeignKey(
        "learning.LmsAccess", on_delete=models.PROTECT, related_name="coaching_bookings"
    )
    slot = models.ForeignKey(LmsCoachingSlot, on_delete=models.PROTECT, related_name="bookings")
    status = models.CharField(
        max_length=16,
        default="confirmed",
        choices=[("confirmed", "Confirmed"), ("completed", "Completed"), ("cancelled", "Cancelled")],
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = table("learning", "lms_coaching_bookings")
        constraints = [
            models.UniqueConstraint(
                fields=["slot"],
                condition=models.Q(status__in=["confirmed", "completed"]),
                name="uq_lms_coaching_slot_booked",
            )
        ]
