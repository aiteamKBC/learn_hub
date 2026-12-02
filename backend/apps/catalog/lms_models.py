"""Local catalogue references and presentation; curriculum remains in the LMS."""

from django.db import models
from django.db.models import Q

from core.db import table
from core.models import BaseModel


class LmsConnection(BaseModel):
    source_id = models.CharField(max_length=80, unique=True)
    enabled = models.BooleanField(default=False)
    last_snapshot_id = models.CharField(max_length=128, blank=True)
    changes_cursor = models.TextField(blank=True)
    last_success_at = models.DateTimeField(null=True, blank=True)
    last_error_code = models.CharField(max_length=80, blank=True)
    sync_lease = models.UUIDField(null=True, blank=True)
    lease_expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = table("catalog", "lms_connections")


class LmsCourse(BaseModel):
    class DeliveryKind(models.TextChoices):
        REVIEW = "review", "Needs review"
        RECORDED = "recorded", "Recorded"
        LIVE = "live", "Live"
        MIX = "mix", "Mix"

    connection = models.ForeignKey(LmsConnection, on_delete=models.PROTECT, related_name="courses")
    external_id = models.CharField(max_length=128)
    source_title = models.TextField(blank=True)
    source_metadata = models.JSONField(default=dict)
    source_present = models.BooleanField(default=True)
    inventory_revision = models.CharField(max_length=128, blank=True)
    content_inventory_revision = models.CharField(max_length=128, blank=True)
    synced_at = models.DateTimeField(null=True, blank=True)
    latest_revision = models.ForeignKey(
        "LmsContentRevision", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    published_revision = models.ForeignKey(
        "LmsContentRevision", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    # Marketing belongs to Evidrise. Initial suggestions never override manual edits.
    course = models.ForeignKey(
        "catalog.Course", on_delete=models.PROTECT, null=True, blank=True, related_name="lms_deliveries"
    )
    programme = models.ForeignKey(
        "catalog.Programme", on_delete=models.PROTECT, null=True, blank=True, related_name="lms_deliveries"
    )
    category = models.ForeignKey(
        "catalog.Category", on_delete=models.PROTECT, null=True, blank=True, related_name="lms_deliveries"
    )
    title = models.CharField(max_length=160, blank=True)
    caption = models.CharField(max_length=240, blank=True)
    overview = models.TextField(blank=True, max_length=20000)
    image_url = models.URLField(blank=True, max_length=500)
    lecturer_name = models.CharField(max_length=160, blank=True)
    lecturer_image_url = models.URLField(blank=True, max_length=500)
    group_label = models.CharField(max_length=160, blank=True)
    manual_fields = models.JSONField(default=list)
    mapping_info = models.JSONField(default=dict)
    featured = models.BooleanField(default=False)
    sort_order = models.PositiveIntegerField(default=0)
    delivery_kind = models.CharField(max_length=16, choices=DeliveryKind.choices, default=DeliveryKind.REVIEW)
    is_public = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = table("catalog", "lms_courses")
        constraints = [
            models.UniqueConstraint(fields=["connection", "external_id"], name="uq_lms_connection_course")
        ]
        indexes = [
            models.Index(fields=["connection", "source_present", "id"], name="ix_lms_course_inventory")
        ]


class LmsContentRevision(BaseModel):
    source_course = models.ForeignKey(LmsCourse, on_delete=models.PROTECT, related_name="revisions")
    fingerprint = models.CharField(max_length=128)
    # v2 stores only a source descriptor. Older immutable versions remain historical.
    payload = models.JSONField(default=dict)
    source_as_of = models.DateTimeField()
    readiness_errors = models.JSONField(default=list)
    component_count = models.PositiveIntegerField(default=0)
    week_count = models.PositiveIntegerField(default=0)
    supported = models.BooleanField(default=False)

    class Meta:
        db_table = table("catalog", "lms_content_revisions")
        constraints = [
            models.UniqueConstraint(fields=["source_course", "fingerprint"], name="uq_lms_course_revision")
        ]


class LmsSyncRun(BaseModel):
    connection = models.ForeignKey(LmsConnection, on_delete=models.PROTECT, related_name="sync_runs")
    lease = models.UUIDField()
    status = models.CharField(max_length=16, default="running")
    source_snapshot_id = models.CharField(max_length=128, blank=True)
    error_code = models.CharField(max_length=80, blank=True)
    metrics = models.JSONField(default=dict)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = table("catalog", "lms_sync_runs")
        constraints = [
            models.UniqueConstraint(
                fields=["connection"], condition=Q(status="running"), name="uq_lms_running_sync"
            )
        ]
