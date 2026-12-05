"""Learner endpoints always authorise against Evidrise's local access table."""

from datetime import datetime
from uuid import UUID

from ninja import Field, Schema
from redis.exceptions import RedisError

from apps.catalog.lms_source import SourceError
from apps.catalog.schemas import InstructorBrief
from core.errors import ServiceError

from . import lms_services as service
from .lms_models import LmsAccess


class LmsActivityOut(Schema):
    id: str
    title: str
    kind: str
    completed: bool
    required: bool | None = None
    locked: bool = False


class LmsWeekOut(Schema):
    id: str
    title: str
    position: int
    components: list[LmsActivityOut]
    component_count: int = 0
    completed_count: int = 0


class LmsPlayerWeekOut(Schema):
    week: LmsWeekOut
    next_cursor: str | None


class LmsPlayerOut(Schema):
    teaching_team: list[InstructorBrief] = Field(default_factory=list)
    id: UUID
    title: str
    version_id: UUID
    source_course_id: UUID
    weeks: list[LmsWeekOut]
    resume_component_id: str | None
    resume_week_id: str | None = None
    completed_count: int
    component_count: int
    progress_pct: float
    has_delivery: bool
    course_slug: str | None = None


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
    reflection_work_required: bool = False


class LmsProgressIn(Schema):
    position_sec: int | None = None
    complete: bool = False
    response: str | None = None


class LmsProgressOut(Schema):
    completed_at: datetime | None
    position_sec: int
    response: str


class LmsQuizAnswerOut(Schema):
    id: int | str
    text: str | None = None
    left: str | None = None
    label: str | None = None
    leftKey: str | None = None
    imageUrl: str | None = None
    imageAssetId: str | None = None


class LmsQuizQuestionOut(Schema):
    id: int | str
    text: str
    type: str
    points: float
    imageUrl: str = ""
    imageAssetId: str | None = None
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


class LmsDocumentOut(Schema):
    url: str
    expires_at: str


class LmsLibraryRowOut(Schema):
    id: UUID
    title: str
    version_id: UUID
    enrollment_id: UUID | None
    group_label: str = ""


class LmsLibraryOut(Schema):
    items: list[LmsLibraryRowOut]
    next_cursor: str | None


class LmsAttemptHistoryOut(Schema):
    items: list[LmsResultOut]


class LmsAchievementOut(Schema):
    required_count: int
    required_completed_count: int
    progress_pct: float
    allocated_hours: float
    completed_allocated_hours: float
    watched_hours: float
    verified_attendance_hours: float
    verified_attendance_count: int
    declared_hours: float
    reviewed_declared_hours: float
    official_otjh: None = None
    certificate_eligible: bool
    certificate_id: UUID | None
    certificate_reasons: list[str]


class LmsCertificateClaimOut(Schema):
    certificate_id: UUID


def register(router):
    from .lms_sale_api import register as register_sales

    register_sales(router)
    from .lms_delivery_api import register as register_delivery

    register_delivery(router)
    from .lms_work_api import register as register_work

    register_work(router)

    @router.get("/lms/{access_id}/achievement", response=LmsAchievementOut)
    def lms_achievement(request, access_id: UUID):
        from .lms_achievement import report

        return report(service.access_for(request.user, access_id))

    @router.post("/lms/{access_id}/certificate", response=LmsCertificateClaimOut)
    def lms_claim_certificate(request, access_id: UUID):
        from .lms_achievement import claim

        return {"certificate_id": claim(user=request.user, access_id=access_id).pk}

    @router.get("/lms", response=LmsLibraryOut)
    def lms_library(request, cursor: UUID | None = None):
        rows = (
            LmsAccess.objects.filter(user=request.user, status="active")
            .select_related("source_course", "revision", "enrollment__user")
            .defer("revision__payload", "source_course__source_metadata")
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
                    "enrollment_id": None
                    if access.enrollment_id
                    and access.enrollment.status == "expired"
                    and access.entitlement_scope.get("commercial_partial")
                    else access.enrollment_id,
                    "group_label": access.entitlement_scope.get("group_label")
                    or access.source_course.group_label,
                }
            )
        return {"items": items, "next_cursor": str(page[99].pk) if len(page) > 100 else None}

    @router.get("/lms/{access_id}", response=LmsPlayerOut)
    def lms_player(request, access_id: UUID, summary: bool = False):
        return service.player(service.access_for(request.user, access_id), summary=summary)

    @router.get("/lms/{access_id}/weeks/{week_id}", response=LmsPlayerWeekOut)
    def lms_player_week(request, access_id: UUID, week_id: str, cursor: str = ""):
        return service.player_week(service.access_for(request.user, access_id), week_id, cursor)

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
        asset = next((a for a in component.get("assets", []) if a["id"] == asset_id), None)
        if asset is None:
            raise ServiceError("not_found", "This asset is not part of the activity.", status=404)
        try:
            return service.authorised_media(request.user, access, component_id, asset)
        except (SourceError, RedisError, OSError):
            raise ServiceError(
                "media_unavailable",
                "This file is temporarily unavailable. Your saved progress is preserved.",
                status=503,
            ) from None

    @router.get(
        "/lms/{access_id}/components/{component_id}/assets/{asset_id}/document-preview",
        response=LmsDocumentOut,
    )
    def lms_document_preview(request, access_id: UUID, component_id: str, asset_id: str):
        from apps.catalog.lms_documents import learner_document

        return learner_document(request.user, access_id, component_id, asset_id)

    @router.get(
        "/lms/{access_id}/components/{component_id}/assets/{asset_id}/preview.pdf",
        response={200: bytes, 206: bytes, 416: bytes},
    )
    def lms_document_pdf(request, access_id: UUID, component_id: str, asset_id: str):
        from apps.catalog.lms_documents import learner_document, pdf_response

        return pdf_response(
            request, learner_document(request.user, access_id, component_id, asset_id, content=True)
        )

    @router.get(
        "/lms/{access_id}/components/{component_id}/images/{asset_id}", response={200: bytes, 302: None}
    )
    def lms_image(request, access_id: UUID, component_id: str, asset_id: str):
        from django.http import HttpResponseRedirect

        access = service.access_for(request.user, access_id)
        component = service.component_for(access, component_id)
        if not any(a["id"] == asset_id and a["kind"] == "image" for a in component.get("assets", [])):
            raise ServiceError("not_found", "This picture is not part of the activity.", status=404)
        return HttpResponseRedirect(lms_media(request, access_id, component_id, asset_id)["url"])
