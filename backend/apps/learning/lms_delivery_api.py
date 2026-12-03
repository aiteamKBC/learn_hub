"""Typed session and recording endpoints, guarded by local learner rights."""

from datetime import datetime
from uuid import UUID

from django.http import HttpResponseRedirect
from ninja import Schema
from pydantic import StrictInt

from . import lms_delivery as service
from .lms_attendance_schemas import LmsAttendancePageOut
from .lms_services import access_for


class LmsRecordingStateOut(Schema):
    id: str
    state: str
    position_sec: int
    duration_seconds: int
    completed: bool


class LmsSessionOut(Schema):
    id: str
    session_number: int
    start_at: datetime
    end_at: datetime
    timezone: str
    status: str
    can_join: bool
    recordings: list[LmsRecordingStateOut]
    component_ids: list[str]
    attendance_status: str = "unconfirmed"
    attendance_verified_at: datetime | None = None
    attendance_method: str | None = None


class LmsDeliveryOut(Schema):
    delivery_kind: str
    state: str
    start_date: str | None
    end_date: str | None
    sessions: list[LmsSessionOut]


class LmsMeetingLinkOut(Schema):
    url: str


class LmsRecordingMediaOut(Schema):
    url: str
    kind: str
    expires_at: datetime


class LmsRecordingWatchIn(Schema):
    position_sec: StrictInt
    duration_seconds: StrictInt


class LmsRecordingWatchOut(Schema):
    position_sec: int
    duration_seconds: int
    completed: bool


def register(router):
    @router.get("/lms/{access_id}/attendance", response=LmsAttendancePageOut)
    def attendance(request, access_id: UUID):
        from .lms_attendance import page

        return page(user=request.user, access_id=access_id)

    @router.get("/lms/{access_id}/delivery", response=LmsDeliveryOut)
    def delivery(request, access_id: UUID):
        return service.player(access_for(request.user, access_id))

    @router.get(
        "/lms/{access_id}/delivery/{occurrence_id}/join", response={200: LmsMeetingLinkOut, 302: None}
    )
    def join(request, access_id: UUID, occurrence_id: str):
        url = service.join(user=request.user, access_id=access_id, occurrence_id=occurrence_id)["url"]
        response = HttpResponseRedirect(url)
        response["Cache-Control"] = "private, no-store"
        return response

    @router.get(
        "/lms/{access_id}/delivery/{occurrence_id}/recordings/{artifact_id}", response=LmsRecordingMediaOut
    )
    def recording(request, access_id: UUID, occurrence_id: str, artifact_id: str):
        return service.recording_media(
            user=request.user, access_id=access_id, occurrence_id=occurrence_id, artifact_id=artifact_id
        )

    @router.post(
        "/lms/{access_id}/delivery/{occurrence_id}/recordings/{artifact_id}/progress",
        response=LmsRecordingWatchOut,
    )
    def watch(request, access_id: UUID, occurrence_id: str, artifact_id: str, data: LmsRecordingWatchIn):
        return service.save_watch(
            user=request.user,
            access_id=access_id,
            occurrence_id=occurrence_id,
            artifact_id=artifact_id,
            **data.dict(),
        )
