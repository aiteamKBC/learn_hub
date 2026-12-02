"""Typed staff review workspace. Draft saves cannot change the public listing."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from ninja import Field, Schema
from pydantic import ConfigDict, StrictInt

from apps.catalog import lms_review as service
from apps.catalog import lms_review_preview as preview
from apps.learning.lms_api import LmsAssetRefOut, LmsMediaOut, LmsQuizOut

from ..services import audit_request
from .common import router, staff
from .lms_catalogue import ConsoleLmsCatalogueRow, catalogue_row


class ConsoleReviewPresentation(Schema):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(..., min_length=1, max_length=160)
    caption: str = Field(..., max_length=240)
    overview: str = Field(..., max_length=20000)
    image_url: str = Field(..., max_length=500)
    lecturer_name: str = Field(..., max_length=160)
    lecturer_image_url: str = Field(..., max_length=500)
    group_label: str = Field(..., max_length=160)
    delivery_kind: str
    course_id: UUID | None
    programme_id: UUID | None
    category_id: UUID | None
    featured: bool
    sort_order: StrictInt = Field(..., ge=0, le=100000)


class ConsoleReviewComponentPrice(Schema):
    model_config = ConfigDict(extra="forbid")
    component_id: str = Field(..., min_length=1, max_length=200)
    token_price: StrictInt | None = Field(None, ge=1, le=1000000000)
    estimated_minutes: StrictInt | None = Field(None, ge=1, le=10080)


class ConsoleReviewBundle(Schema):
    model_config = ConfigDict(extra="forbid")
    offer_id: UUID | None = None
    version: StrictInt = Field(0, ge=0)
    title: str = Field(..., min_length=1, max_length=160)
    component_ids: list[str] = Field(..., min_length=2, max_length=10000)
    token_price: StrictInt = Field(..., ge=1, le=1000000000)
    enabled: bool


class ConsoleReviewData(Schema):
    model_config = ConfigDict(extra="forbid")
    presentation: ConsoleReviewPresentation
    cash_price: str = Field(..., max_length=36)
    cash_price_minor: StrictInt | None = Field(None, ge=0)
    full_course_tokens: StrictInt | None = Field(None, ge=0, le=1000000000)
    components: list[ConsoleReviewComponentPrice] = Field(..., max_length=10000)
    bundles: list[ConsoleReviewBundle] = Field(..., max_length=200)


class ConsoleReviewWeek(Schema):
    id: str
    title: str


class ConsoleReviewActivity(Schema):
    id: str
    week_id: str
    title: str
    kind: str
    duration_seconds: int | None
    question_count: int
    asset_count: int


class ConsoleReviewContentRule(Schema):
    scope: str
    target_id: str
    mode: str


class ConsoleReviewOut(Schema):
    source: ConsoleLmsCatalogueRow
    version: int
    base_signature: str
    source_fingerprint: str
    saved_at: str | None
    published_at: str | None
    is_public: bool
    stale: bool
    catalogue_changed: bool
    source_changed: bool
    data: ConsoleReviewData
    current: ConsoleReviewData
    weeks: list[ConsoleReviewWeek]
    activities: list[ConsoleReviewActivity]
    counts: dict[str, int]
    retired_draft_components: int
    content_rules: list[ConsoleReviewContentRule]


class ConsoleReviewEditOut(Schema):
    component_id: str
    source_fingerprint: str
    mode: str
    title: str
    body: str
    source_kind: str


class ConsoleReviewContentIn(Schema):
    model_config = ConfigDict(extra="forbid")
    expected_version: StrictInt = Field(..., ge=0)
    scope: Literal["week", "component"]
    target_id: str = Field(..., min_length=1, max_length=200)
    mode: Literal["follow", "protect", "freeze"]
    source_fingerprint: str = Field("", max_length=64)
    title: str | None = Field(None, max_length=160)
    body: str | None = Field(None, max_length=100000)


class ConsoleReviewSaveIn(Schema):
    model_config = ConfigDict(extra="forbid")
    expected_version: StrictInt = Field(..., ge=0)
    base_signature: str = Field(..., min_length=64, max_length=64)
    source_fingerprint: str = Field(..., min_length=64, max_length=64)
    data: ConsoleReviewData


class ConsoleReviewVersionIn(Schema):
    model_config = ConfigDict(extra="forbid")
    expected_version: StrictInt = Field(..., ge=0)


class ConsoleReviewPublishIn(ConsoleReviewVersionIn):
    reason: str = Field(..., min_length=8, max_length=500)


class ConsoleReviewActivityOut(Schema):
    id: str
    title: str
    kind: str
    body: str
    assets: list[LmsAssetRefOut]
    duration_seconds: int | None
    quiz: LmsQuizOut | None
    quiz_fingerprint: str | None
    requirements: list[str]


class ConsoleReviewQuizIn(Schema):
    model_config = ConfigDict(extra="forbid")
    fingerprint: str = Field(..., min_length=64, max_length=64)
    answers: dict


class ConsoleReviewQuizOut(Schema):
    grade_pct: float
    passed: bool
    earned: float
    possible: float
    question_results: list[dict]
    saved_attempt: bool


class ConsoleReviewRecording(Schema):
    id: str
    state: str
    duration_seconds: int | None


class ConsoleReviewSession(Schema):
    id: str
    session_number: int
    start_at: datetime
    end_at: datetime
    timezone: str
    can_join: bool
    component_ids: list[str]
    recordings: list[ConsoleReviewRecording]


class ConsoleReviewDeliveryOut(Schema):
    mode: str
    sessions: list[ConsoleReviewSession]


class ConsoleReviewReadinessOut(Schema):
    ready: bool
    issues: list[str]


@router.get("/lms-sources/{source_id}/review", response=ConsoleReviewOut)
def lms_review_workspace(request, source_id: UUID):
    staff(request)
    return review_out(source_id)


@router.get("/lms-sources/{source_id}/cover", response={200: bytes, 302: None})
def lms_review_cover(request, source_id: UUID):
    from apps.catalog.lms_covers import redirect

    staff(request)
    return redirect(service.listing(source_id))


def review_out(source_id, result=None):
    row = service.listing(source_id)
    from apps.learning.lms_models import LmsAccess

    count = LmsAccess.objects.filter(source_course=row, status="active").values("user_id").distinct().count()
    return {**(result if result is not None else service.workspace(row)), "source": catalogue_row(row, count)}


@router.put("/lms-sources/{source_id}/review", response=ConsoleReviewOut)
def lms_review_save(request, source_id: UUID, data: ConsoleReviewSaveIn):
    staff(request)
    result = service.save_draft(source_id=source_id, **data.model_dump(mode="json"))
    audit_request(request, "lms_review.saved", "lms_course", source_id, {"version": result["version"]})
    return review_out(source_id, result)


@router.post("/lms-sources/{source_id}/review/discard", response=ConsoleReviewOut)
def lms_review_discard(request, source_id: UUID, data: ConsoleReviewVersionIn):
    staff(request)
    result = service.discard_draft(source_id=source_id, **data.model_dump())
    audit_request(request, "lms_review.discarded", "lms_course", source_id, {"version": result["version"]})
    return review_out(source_id, result)


@router.post("/lms-sources/{source_id}/review/publish", response=ConsoleReviewOut)
def lms_review_publish(request, source_id: UUID, data: ConsoleReviewPublishIn):
    staff(request)
    result = service.publish(source_id=source_id, actor=request.user, request=request, **data.model_dump())
    audit_request(request, "lms_review.published", "lms_course", source_id, {"version": result["version"]})
    return review_out(source_id, result)


@router.get("/lms-sources/{source_id}/review/activities/{component_id}", response=ConsoleReviewActivityOut)
def lms_review_activity(request, source_id: UUID, component_id: str):
    staff(request)
    return preview.component(source_id, component_id)


@router.get(
    "/lms-sources/{source_id}/review/activities/{component_id}/assets/{asset_id}", response=LmsMediaOut
)
def lms_review_asset(request, source_id: UUID, component_id: str, asset_id: str):
    staff(request)
    return preview.media(source_id, component_id, asset_id)


@router.post(
    "/lms-sources/{source_id}/review/activities/{component_id}/try-quiz", response=ConsoleReviewQuizOut
)
def lms_review_quiz(request, source_id: UUID, component_id: str, data: ConsoleReviewQuizIn):
    staff(request)
    return preview.try_quiz(source_id, component_id, **data.model_dump())


@router.get("/lms-sources/{source_id}/review/delivery", response=ConsoleReviewDeliveryOut)
def lms_review_delivery(request, source_id: UUID, mode: str = "mix"):
    staff(request)
    return preview.delivery(source_id, mode)


@router.get(
    "/lms-sources/{source_id}/review/delivery/{occurrence_id}/recordings/{artifact_id}", response=LmsMediaOut
)
def lms_review_recording(request, source_id: UUID, occurrence_id: str, artifact_id: str):
    staff(request)
    return preview.recording(source_id, occurrence_id, artifact_id)


@router.get("/lms-sources/{source_id}/review/activities/{component_id}/edit", response=ConsoleReviewEditOut)
def lms_review_edit(request, source_id: UUID, component_id: str):
    from apps.catalog.lms_overrides import editor

    staff(request)
    return editor(service.listing(source_id), component_id)


@router.post("/lms-sources/{source_id}/review/content", response=ConsoleReviewOut)
def lms_review_content(request, source_id: UUID, data: ConsoleReviewContentIn):
    from apps.catalog.lms_overrides import save
    from core.errors import ServiceError

    staff(request)
    if data.scope == "week" and data.mode == "protect":
        raise ServiceError("invalid_policy", "Choose Follow LMS or Freeze for a week.")
    result = save(source_id=source_id, **data.model_dump())
    audit_request(
        request,
        "lms_review.content_saved",
        "lms_course",
        source_id,
        {"scope": data.scope, "target_id": data.target_id, "mode": data.mode},
    )
    return review_out(source_id, result)


@router.get("/lms-sources/{source_id}/review/readiness", response=ConsoleReviewReadinessOut)
def lms_review_readiness(request, source_id: UUID):
    from copy import copy

    from apps.catalog.lms_overrides import rules
    from apps.catalog.lms_readiness import review

    staff(request)
    row = copy(service.listing(source_id))
    preview.context(row)
    saved = row.mapping_info.get("review_workspace") or {}
    if saved.get("data"):
        row.delivery_kind = saved["data"]["presentation"]["delivery_kind"]
    row.mapping_info = {**row.mapping_info, "content_overrides": rules(row, draft=True)}
    issues, _ = review(row, row.latest_revision, refresh=True)
    return {"ready": not issues, "issues": issues}
