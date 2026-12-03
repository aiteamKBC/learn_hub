"""Staff marking and explicitly published local coaching availability."""

from uuid import UUID

from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone

from apps.catalog.lms_models import LmsCourse
from apps.identity.models import User
from apps.learning import lms_coaching
from apps.learning import lms_work as service
from apps.learning.lms_work_files import signed_download
from apps.learning.lms_work_models import LmsCoachingSlot, LmsSubmission, LmsWorkFile
from apps.learning.lms_work_schemas import (
    LmsCoachChoicesOut,
    LmsCoachingSlotIn,
    LmsCoachingSlotOut,
    LmsCoachingSlotsOut,
    LmsWorkDocumentOut,
    LmsWorkDownloadOut,
    LmsWorkReviewDetailOut,
    LmsWorkReviewIn,
    LmsWorkReviewListOut,
)
from core.errors import ServiceError

from ..services import audit_request
from .common import router, staff


@router.get("/lms-coaches", response=LmsCoachChoicesOut)
def lms_coach_choices(request, q: str = ""):
    staff(request)
    rows = User.objects.filter(is_active=True).filter(
        Q(is_staff=True) | Q(instructor_profile__status="approved")
    )
    if q.strip():
        rows = rows.filter(full_name__icontains=q.strip()[:160])
    return {"items": [{"id": row.pk, "name": row.full_name} for row in rows.order_by("full_name", "id")[:25]]}


def row_out(row):
    return {
        "id": row.pk,
        "access_id": row.access_id,
        "source_id": row.access.source_course_id,
        "component_id": row.component_id,
        "topic_id": row.topic_id,
        "title": row.source_context.get("title") or "",
        "learner_name": row.user.full_name,
        "status": row.status,
        "version": row.version,
        "submitted_at": row.submitted_at,
    }


@router.get("/lms-work", response=LmsWorkReviewListOut)
def lms_work_queue(request, cursor: UUID | None = None, status: str = "submitted"):
    staff(request)
    if status not in {"submitted", "returned", "accepted", "partial", "draft", "all"}:
        raise ServiceError("invalid_status", "Choose a valid review status.")
    rows = LmsSubmission.objects.select_related("access__source_course", "user").order_by("-id")
    if status != "all":
        rows = rows.filter(status=status)
    if cursor:
        rows = rows.filter(id__lt=cursor)
    rows = list(rows[:26])
    more = len(rows) > 25
    return {"items": [row_out(row) for row in rows[:25]], "next_cursor": str(rows[24].pk) if more else None}


@router.get("/lms-work/{submission_id}", response=LmsWorkReviewDetailOut)
def lms_work_detail(request, submission_id: UUID):
    staff(request)
    row = get_object_or_404(
        LmsSubmission.objects.select_related("access__source_course", "user"), pk=submission_id
    )
    monthly = row.payload.get("monthlyAssignment") or {}
    reflection = row.payload.get("reflection") or {}
    references = [item.get("id") for item in monthly.get("evidence", [])]
    references += [(monthly.get(key) or {}).get("id") for key in ("answerFile", "uploadedPresentation")]
    references += reflection.get("evidence") or []
    file_ids = set()
    for identity in references:
        try:
            file_ids.add(UUID(identity))
        except (ValueError, TypeError, AttributeError):
            continue
    return {
        "row": row_out(row),
        "document": service.document_out(row, topic_id=row.topic_id),
        "files": list(
            LmsWorkFile.objects.filter(
                access=row.access, component_id=row.component_id, pk__in=file_ids, status="ready"
            ).order_by("id")
        ),
        "source_context": row.source_context,
    }


@router.post("/lms-work/{submission_id}/review", response=LmsWorkDocumentOut)
def lms_work_review(request, submission_id: UUID, data: LmsWorkReviewIn):
    staff(request)
    row = service.review(by=request.user, submission_id=submission_id, **data.model_dump())
    audit_request(
        request,
        "lms_work.reviewed",
        "lms_submission",
        row.pk,
        {"decision": row.status, "version": row.version},
    )
    return service.document_out(row, topic_id=row.topic_id)


@router.get("/lms-work-files/{file_id}/download", response=LmsWorkDownloadOut)
def lms_staff_work_file(request, file_id: UUID):
    staff(request)
    row = get_object_or_404(LmsWorkFile, pk=file_id, status="ready")
    audit_request(request, "lms_work_file.downloaded", "lms_work_file", row.pk, {})
    return signed_download(row)


@router.get("/lms-sources/{source_id}/coaching-slots", response=LmsCoachingSlotsOut)
def lms_staff_coaching_slots(request, source_id: UUID):
    staff(request)
    get_object_or_404(LmsCourse, pk=source_id)
    rows = (
        LmsCoachingSlot.objects.filter(
            source_course_id=source_id, cancelled_at__isnull=True, starts_at__gt=timezone.now()
        )
        .select_related("coach")
        .order_by("starts_at", "id")[:100]
    )
    return {
        "items": [
            {
                "id": row.pk,
                "coach_name": row.coach.full_name,
                "starts_at": row.starts_at,
                "ends_at": row.ends_at,
            }
            for row in rows
        ]
    }


@router.post("/lms-sources/{source_id}/coaching-slots", response=LmsCoachingSlotOut)
def lms_staff_create_coaching_slot(request, source_id: UUID, data: LmsCoachingSlotIn):
    staff(request)
    source = get_object_or_404(LmsCourse, pk=source_id)
    row = lms_coaching.create_slot(by=request.user, source_course=source, **data.model_dump())
    audit_request(
        request, "lms_coaching.slot_created", "lms_coaching_slot", row.pk, {"source_id": str(source_id)}
    )
    return {
        "id": row.pk,
        "coach_name": row.coach.full_name,
        "starts_at": row.starts_at,
        "ends_at": row.ends_at,
    }


@router.delete("/lms-sources/{source_id}/coaching-slots/{slot_id}", response=LmsCoachingSlotOut)
def lms_staff_cancel_coaching_slot(request, source_id: UUID, slot_id: UUID):
    staff(request)
    row = lms_coaching.cancel_slot(by=request.user, source_course_id=source_id, slot_id=slot_id)
    audit_request(
        request, "lms_coaching.slot_cancelled", "lms_coaching_slot", row.pk, {"source_id": str(source_id)}
    )
    return {
        "id": row.pk,
        "coach_name": row.coach.full_name,
        "starts_at": row.starts_at,
        "ends_at": row.ends_at,
    }
