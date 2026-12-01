"""Learner endpoints always authorise against Evidrise's local access table."""

from datetime import datetime
from uuid import UUID

from ninja import Schema

from apps.catalog.lms_source import ApprenticeSource, SourceConfig, SourceError
from core.errors import ServiceError

from . import lms_services as service
from .lms_models import LmsAccess


class LmsActivityOut(Schema):
    id: str
    title: str
    kind: str
    completed: bool


class LmsWeekOut(Schema):
    id: str
    title: str
    position: int
    components: list[LmsActivityOut]


class LmsPlayerOut(Schema):
    id: UUID
    title: str
    version_id: UUID
    source_course_id: UUID
    weeks: list[LmsWeekOut]


class LmsAssetRefOut(Schema):
    id: str
    kind: str


class LmsComponentOut(Schema):
    id: str
    title: str
    kind: str
    body: str
    assets: list[LmsAssetRefOut]
    position_sec: int
    completed: bool
    response: str


class LmsProgressIn(Schema):
    position_sec: int | None = None
    complete: bool = False
    response: str | None = None


class LmsProgressOut(Schema):
    completed_at: datetime | None
    position_sec: int
    response: str


class LmsQuizAnswerOut(Schema):
    id: int
    text: str | None = None
    left: str | None = None
    label: str | None = None
    leftKey: str | None = None
    imageUrl: str | None = None


class LmsQuizQuestionOut(Schema):
    id: int
    text: str
    type: str
    points: float
    imageUrl: str = ""
    answers: list[LmsQuizAnswerOut]
    rightOptions: list[str] = []
    answerCount: int = 0


class LmsQuizOut(Schema):
    id: UUID
    status: str
    attempt_no: int
    started_at: datetime
    questions: list[LmsQuizQuestionOut]
    duration_seconds: int


class LmsAnswersIn(Schema):
    answers: dict


class LmsResultOut(Schema):
    id: UUID
    status: str
    attempt_no: int
    result: dict


class LmsMediaOut(Schema):
    url: str
    kind: str
    expires_at: str


class LmsLibraryRowOut(Schema):
    id: UUID
    title: str
    version_id: UUID


class LmsLibraryOut(Schema):
    items: list[LmsLibraryRowOut]
    next_cursor: str | None


class LmsAttemptHistoryOut(Schema):
    items: list[LmsResultOut]


def register(router):
    @router.get("/lms", response=LmsLibraryOut)
    def lms_library(request, cursor: UUID | None = None):
        rows = (
            LmsAccess.objects.filter(user=request.user, status="active")
            .select_related("source_course", "revision", "enrollment__user")
            .order_by("-id")
        )
        if cursor:
            rows = rows.filter(id__lt=cursor)
        page = list(rows[:101])
        items = []
        for row in page[:100]:
            try:
                access = service.access_for(request.user, row.pk, cached=row)
            except ServiceError:
                continue
            items.append(
                {
                    "id": access.pk,
                    "title": access.source_course.title or access.source_course.source_title,
                    "version_id": access.revision_id,
                }
            )
        return {"items": items, "next_cursor": str(page[99].pk) if len(page) > 100 else None}

    @router.get("/lms/{access_id}", response=LmsPlayerOut)
    def lms_player(request, access_id: UUID):
        return service.player(service.access_for(request.user, access_id))

    @router.get("/lms/{access_id}/components/{component_id}", response=LmsComponentOut)
    def lms_component(request, access_id: UUID, component_id: str):
        return service.component_content(service.access_for(request.user, access_id), component_id)

    @router.post("/lms/{access_id}/components/{component_id}/progress", response=LmsProgressOut)
    def lms_progress(request, access_id: UUID, component_id: str, data: LmsProgressIn):
        return service.save_progress(
            user=request.user, access_id=access_id, component_id=component_id, **data.model_dump()
        )

    @router.post("/lms/{access_id}/components/{component_id}/attempts", response=LmsQuizOut)
    def lms_start_attempt(request, access_id: UUID, component_id: str):
        return service.safe_quiz(
            service.start_attempt(user=request.user, access_id=access_id, component_id=component_id)
        )

    @router.get("/lms/{access_id}/components/{component_id}/attempts", response=LmsAttemptHistoryOut)
    def lms_attempt_history(request, access_id: UUID, component_id: str):
        from .lms_models import LmsAttempt

        access = service.access_for(request.user, access_id)
        service.component_for(access, component_id)
        rows = LmsAttempt.objects.filter(access=access, component_id=component_id).order_by("-attempt_no")[
            :100
        ]
        return {"items": [service.attempt_result(row) for row in rows]}

    @router.post("/lms/{access_id}/attempts/{attempt_id}", response=LmsResultOut)
    def lms_submit_attempt(request, access_id: UUID, attempt_id: UUID, data: LmsAnswersIn):
        return service.attempt_result(
            service.submit_attempt(
                user=request.user, access_id=access_id, attempt_id=attempt_id, answers=data.answers
            )
        )

    @router.get("/lms/{access_id}/components/{component_id}/assets/{asset_id}", response=LmsMediaOut)
    def lms_media(request, access_id: UUID, component_id: str, asset_id: str):
        access = service.access_for(request.user, access_id)
        component = service.component_for(access, component_id)
        if not any(a["id"] == asset_id for a in component.get("assets", [])):
            raise ServiceError("not_found", "This asset is not part of the activity.", status=404)
        try:
            with ApprenticeSource(SourceConfig.from_env()) as source:
                result = source.media(access.source_course.external_id, component_id, asset_id)
                # Recheck local revocation after a potentially slow source grant.
                service.access_for(request.user, access_id)
                return {k: result[k] for k in ("url", "kind", "expires_at")}
        except SourceError:
            raise ServiceError(
                "media_unavailable",
                "This file is temporarily unavailable. Your saved progress is preserved.",
                status=503,
            ) from None
