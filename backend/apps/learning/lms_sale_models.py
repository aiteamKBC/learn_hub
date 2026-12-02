"""Purchased Source component references pinned to their local payment receipt."""

from django.db import models

from core.db import table
from core.models import MixedTenantModel


class LmsSaleBinding(MixedTenantModel):
    access = models.ForeignKey("learning.LmsAccess", on_delete=models.PROTECT, related_name="sale_bindings")
    enrollment = models.ForeignKey(
        "learning.Enrollment", on_delete=models.PROTECT, related_name="lms_sale_bindings"
    )
    receipt_kind = models.CharField(
        max_length=16,
        choices=[
            ("instalment", "Course instalment purchase"),
            ("token", "Content token unlock"),
            ("course_token", "Full course token unlock"),
            ("paid_order", "Full paid order item"),
        ],
    )
    receipt_id = models.UUIDField()
    scope = models.JSONField(default=dict)

    class Meta:
        db_table = table("learning", "lms_sale_bindings")
        constraints = [
            models.UniqueConstraint(fields=["receipt_kind", "receipt_id"], name="uq_lms_sale_receipt")
        ]
        indexes = [models.Index(fields=["access", "receipt_kind"], name="ix_lms_sale_access")]
