"""Owned award evidence, without copying the Source curriculum."""

from django.db import models

from core.db import table
from core.models import MixedTenantModel


class LmsAchievement(MixedTenantModel):
    access = models.OneToOneField("learning.LmsAccess", on_delete=models.PROTECT, related_name="achievement")
    certificate = models.OneToOneField(
        "learning.Certificate", on_delete=models.PROTECT, related_name="lms_achievement"
    )
    snapshot = models.JSONField(default=dict)

    class Meta:
        db_table = table("learning", "lms_achievements")
