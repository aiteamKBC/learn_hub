"""Audited destination attendance register; no LMS or Teams mutations."""

from uuid import UUID

from django.shortcuts import get_object_or_404

from apps.learning import lms_attendance as service
from apps.learning.lms_attendance_schemas import LmsAttendanceIn, LmsAttendancePageOut, LmsAttendanceSavedOut
from apps.learning.lms_models import LmsAccess

from ..services import audit_request
from .common import router, staff


@router.get("/lms-sources/{source_id}/grants/{access_id}/attendance", response=LmsAttendancePageOut)
def lms_staff_attendance(request, source_id: UUID, access_id: UUID):
    staff(request)
    get_object_or_404(LmsAccess, pk=access_id, source_course_id=source_id)
    return service.page(user=request.user, access_id=access_id, staff=True)


@router.post(
    "/lms-sources/{source_id}/grants/{access_id}/attendance/{occurrence_id}", response=LmsAttendanceSavedOut
)
def lms_staff_verify_attendance(
    request, source_id: UUID, access_id: UUID, occurrence_id: str, data: LmsAttendanceIn
):
    staff(request)
    get_object_or_404(LmsAccess, pk=access_id, source_course_id=source_id)
    row = service.record(
        by=request.user, access_id=access_id, occurrence_id=occurrence_id, **data.model_dump()
    )
    audit_request(
        request,
        "lms_attendance.verified",
        "lms_attendance",
        row.pk,
        {"status": row.status, "version": row.version, "completion_override": row.completion_override},
    )
    return row
