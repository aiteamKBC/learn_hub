"""Remove unused pilot copies only after their course uses a live source reference."""

from django.db import transaction
from django.db.models import Q

from core.tenancy import tenant_context

from .lms_live import LIVE_MARKER, is_live
from .lms_models import LmsContentRevision, LmsCourse


def retire_unused_copies(source_id, *, apply=False):
    from apps.commerce.models import OrderItem
    from apps.learning.lms_models import LmsAccess, LmsAttempt, LmsProgress

    result = {"eligible": 0, "retired": 0, "protected": 0}
    with tenant_context(staff=True):
        candidates = list(
            LmsContentRevision.objects.filter(source_course__connection__source_id=source_id)
            .exclude(fingerprint=LIVE_MARKER)
            .order_by("source_course_id", "id")
            .values_list("id", "source_course_id")
        )
        for revision_id, course_id in candidates:
            with transaction.atomic():
                course = LmsCourse.objects.select_for_update().get(pk=course_id)
                revision = LmsContentRevision.objects.select_for_update().get(pk=revision_id)
                if not isinstance(revision.payload, dict) or "components" not in revision.payload:
                    continue
                referenced = LmsCourse.objects.filter(
                    Q(latest_revision_id=revision_id) | Q(published_revision_id=revision_id)
                ).exists()
                history = any(
                    model.objects.filter(revision_id=revision_id).exists()
                    for model in (LmsAccess, LmsAttempt, LmsProgress)
                )
                history = history or OrderItem.objects.filter(lms_source_revision_id=revision_id).exists()
                if referenced or history or not course.latest_revision or not is_live(course.latest_revision):
                    result["protected"] += 1
                    continue
                result["eligible"] += 1
                if apply:
                    revision.payload = {
                        "storage": "retired-unused-pilot-copy",
                        "module_id": course.external_id,
                        "source_fingerprint": revision.fingerprint,
                    }
                    revision.supported = False
                    revision.readiness_errors = ["unused_pilot_copy_retired"]
                    revision.save(update_fields=["payload", "supported", "readiness_errors", "updated_at"])
                    result["retired"] += 1
    return result
