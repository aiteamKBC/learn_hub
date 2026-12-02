"""Student monthly submissions, private evidence and local coaching endpoints."""

import base64
from uuid import UUID

from ninja import File
from ninja.files import UploadedFile

from . import lms_coaching, lms_reflection, lms_work, lms_work_files
from .lms_services import access_for
from .lms_work_models import LmsCoachingBooking
from .lms_work_schemas import (
    LmsCoachingBookIn,
    LmsCoachingBookingOut,
    LmsCoachingBookingsOut,
    LmsCoachingSlotsOut,
    LmsReflectionPageOut,
    LmsReflectionSaveIn,
    LmsWorkDocumentOut,
    LmsWorkDownloadOut,
    LmsWorkFileOut,
    LmsWorkPageOut,
    LmsWorkPresentationOut,
    LmsWorkSaveIn,
    LmsWorkUploadIn,
    LmsWorkUploadOut,
    LmsWorkVersionIn,
)


def booking_out(row):
    return {
        "id": row.pk,
        "slot_id": row.slot_id,
        "status": row.status,
        "coach_name": row.slot.coach.full_name,
        "starts_at": row.slot.starts_at,
        "ends_at": row.slot.ends_at,
        "join_url": row.slot.join_url if row.status != "cancelled" and row.slot.cancelled_at is None else "",
    }


def register(router):
    @router.get("/lms/{access_id}/components/{component_id}/reflection", response=LmsReflectionPageOut)
    def lms_reflection_page(request, access_id: UUID, component_id: str):
        return lms_reflection.page(user=request.user, access_id=access_id, component_id=component_id)

    @router.patch("/lms/{access_id}/components/{component_id}/reflection", response=LmsWorkDocumentOut)
    def lms_reflection_save(request, access_id: UUID, component_id: str, data: LmsReflectionSaveIn):
        return lms_reflection.save(
            user=request.user,
            access_id=access_id,
            component_id=component_id,
            expected_version=data.expected_version,
            source_revision=data.source_revision,
            answers=data.answers.model_dump(),
        )

    @router.post("/lms/{access_id}/components/{component_id}/reflection/submit", response=LmsWorkDocumentOut)
    def lms_reflection_submit(request, access_id: UUID, component_id: str, data: LmsWorkVersionIn):
        return lms_reflection.submit(
            user=request.user,
            access_id=access_id,
            component_id=component_id,
            expected_version=data.expected_version,
        )

    @router.get("/lms/{access_id}/components/{component_id}/work", response=LmsWorkPageOut)
    def lms_work_page(request, access_id: UUID, component_id: str):
        return lms_work.page(user=request.user, access_id=access_id, component_id=component_id)

    @router.patch("/lms/{access_id}/components/{component_id}/work/{topic_id}", response=LmsWorkDocumentOut)
    def lms_work_save(request, access_id: UUID, component_id: str, topic_id: str, data: LmsWorkSaveIn):
        return lms_work.save(
            user=request.user,
            access_id=access_id,
            component_id=component_id,
            topic_id=topic_id,
            expected_version=data.expected_version,
            source_revision=data.source_revision,
            answers=data.answers.model_dump(),
        )

    @router.post(
        "/lms/{access_id}/components/{component_id}/work/{topic_id}/submit", response=LmsWorkDocumentOut
    )
    def lms_work_submit(request, access_id: UUID, component_id: str, topic_id: str, data: LmsWorkVersionIn):
        return lms_work.submit(
            user=request.user,
            access_id=access_id,
            component_id=component_id,
            topic_id=topic_id,
            expected_version=data.expected_version,
        )

    @router.post(
        "/lms/{access_id}/components/{component_id}/work/{topic_id}/presentation",
        response=LmsWorkPresentationOut,
    )
    def lms_work_presentation(
        request, access_id: UUID, component_id: str, topic_id: str, data: LmsWorkVersionIn
    ):
        content, token = lms_work.presentation(
            user=request.user,
            access_id=access_id,
            component_id=component_id,
            topic_id=topic_id,
            expected_version=data.expected_version,
        )
        return {
            "filename": "monthly-assignment.pptx",
            "content_type": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            "content_base64": base64.b64encode(content).decode("ascii"),
            "presentation_token": token,
        }

    @router.post("/lms/{access_id}/components/{component_id}/work-files", response=LmsWorkUploadOut)
    def lms_work_upload(request, access_id: UUID, component_id: str, data: LmsWorkUploadIn):
        return lms_work_files.start(
            user=request.user, access_id=access_id, component_id=component_id, **data.model_dump()
        )

    @router.post("/lms/{access_id}/work-files/{file_id}/confirm", response=LmsWorkFileOut)
    def lms_work_confirm_file(request, access_id: UUID, file_id: UUID):
        return lms_work_files.confirm(user=request.user, access_id=access_id, file_id=file_id)

    @router.post("/lms/{access_id}/work-files/{file_id}/content", response=LmsWorkFileOut)
    def lms_work_upload_content(request, access_id: UUID, file_id: UUID, file: File[UploadedFile]):
        return lms_work_files.upload_content(
            user=request.user, access_id=access_id, file_id=file_id, file=file
        )

    @router.get("/lms/{access_id}/work-files/{file_id}/download", response=LmsWorkDownloadOut)
    def lms_work_download_file(request, access_id: UUID, file_id: UUID):
        return lms_work_files.download(user=request.user, access_id=access_id, file_id=file_id)

    @router.get("/lms/{access_id}/coaching/slots", response=LmsCoachingSlotsOut)
    def lms_coaching_slots(request, access_id: UUID, month: str, cursor: str | None = None):
        return lms_coaching.available(user=request.user, access_id=access_id, month=month, cursor=cursor)

    @router.get("/lms/{access_id}/coaching/bookings", response=LmsCoachingBookingsOut)
    def lms_coaching_bookings(request, access_id: UUID):
        access = access_for(request.user, access_id)
        rows = (
            LmsCoachingBooking.objects.filter(access=access)
            .select_related("slot__coach")
            .order_by("-id")[:100]
        )
        return {"items": [booking_out(row) for row in rows]}

    @router.post("/lms/{access_id}/coaching/bookings", response=LmsCoachingBookingOut)
    def lms_coaching_book(request, access_id: UUID, data: LmsCoachingBookIn):
        return booking_out(lms_coaching.book(user=request.user, access_id=access_id, **data.model_dump()))

    @router.post("/lms/{access_id}/coaching/bookings/{booking_id}/cancel", response=LmsCoachingBookingOut)
    def lms_coaching_cancel(request, access_id: UUID, booking_id: UUID):
        return booking_out(lms_coaching.cancel(user=request.user, access_id=access_id, booking_id=booking_id))
