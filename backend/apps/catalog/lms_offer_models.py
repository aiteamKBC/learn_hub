"""Editable prices for explicit Source references, never copies of lessons."""

from django.db import models

from core.db import table
from core.models import BaseModel


class LmsTokenOffer(BaseModel):
    source_course = models.ForeignKey(
        "catalog.LmsCourse", on_delete=models.PROTECT, related_name="token_offers"
    )
    course = models.ForeignKey("catalog.Course", on_delete=models.PROTECT, related_name="lms_token_offers")
    title = models.CharField(max_length=160)
    component_ids = models.JSONField(default=list)
    token_price = models.PositiveIntegerField()
    is_active = models.BooleanField(default=False)
    version = models.PositiveIntegerField(default=1)

    class Meta:
        db_table = table("catalog", "lms_token_offers")
        indexes = [models.Index(fields=["source_course", "is_active", "id"], name="ix_lms_token_offers")]
