"""Typed staff review workspace. Draft saves cannot change the public listing."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from ninja import Field, File, Form, Schema
from ninja.files import UploadedFile
from pydantic import ConfigDict, StrictInt

from apps.catalog import lms_review as service
from apps.catalog import lms_review_preview as preview
from apps.catalog.lms_tariffs import ActivityRate, CourseTokenPolicy
from apps.learning.lms_api import LmsAssetRefOut, LmsMediaOut, LmsQuizOut

from ..services import audit_request
from .common import router, staff
from .lms_catalogue import ConsoleLmsCatalogueRow, catalogue_row


class ConsoleTeachingMember(Schema):
    model_config = ConfigDict(extra="forbid")
    user_id: UUID
    role: Literal["co_instructor", "coach"]
    can_edit: bool = False
    show_to_learners: bool = True
    booking_url: str = Field("", max_length=2048)
    source_email: str = Field("", max_length=320)


class ConsoleAccessDuration(Schema):
    unit: Literal["days", "months", "years"]
    count: StrictInt = Field(..., ge=1, le=3650)


class ConsoleCourseSetup(Schema):
    model_config = ConfigDict(extra="forbid")
    level: str = "all"
    language: str = "en"
    outcomes: list[str] = Field(default_factory=list, max_length=20)
    access_days: StrictInt | None = Field(None, ge=1, le=3650)
    access_duration: ConsoleAccessDuration | None = None
    coach_required: bool = False
    coach_included: bool | None = None
    team: list[ConsoleTeachingMember] = Field(default_factory=list, max_length=20)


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
    tutor_id: UUID | None = None
    setup: ConsoleCourseSetup | None = None


class ConsoleReviewComponentPrice(Schema):
    model_config = ConfigDict(extra="forbid")
    component_id: str = Field(..., min_length=1, max_length=200)
    token_price: StrictInt | None = Field(None, ge=0, le=1000000000)
    estimated_minutes: StrictInt | None = Field(None, ge=1, le=10080)


class ConsoleReviewBundle(Schema):
    model_config = ConfigDict(extra="forbid")
    offer_id: UUID | None = None
    version: StrictInt = Field(0, ge=0)
    title: str = Field(..., min_length=1, max_length=160)
    component_ids: list[str] = Field(..., min_length=2, max_length=10000)
    token_price: StrictInt = Field(..., ge=0, le=1000000000)
    enabled: bool


class ConsoleReviewStagePaymentPlan(Schema):
    model_config = ConfigDict(extra="forbid")
    enabled: bool = False
    schedule_start: str = Field("", max_length=10)
    early_release: Literal["immediate", "scheduled"] = "immediate"


class ConsoleCourseCurrencyPrice(Schema):
    model_config = ConfigDict(extra="forbid")
    currency: str = Field(..., pattern=r"^[A-Z]{3}$")
    amount_minor: StrictInt = Field(..., ge=1, le=1000000000)


class ConsoleCourseRegionalPrice(ConsoleCourseCurrencyPrice):
    country: str = Field(..., pattern=r"^[A-Z]{2}$")


class ConsoleCourseCashOffer(Schema):
    model_config = ConfigDict(extra="forbid")
    percent_off: StrictInt = Field(..., ge=1, le=95)
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    max_redemptions: StrictInt | None = Field(None, ge=1, le=1000000000)


class ConsoleCourseCashPricing(Schema):
    model_config = ConfigDict(extra="forbid")
    currency: str = Field("GBP", pattern=r"^[A-Z]{3}$")
    amount_minor: StrictInt | None = Field(None, ge=1, le=1000000000)
    currency_prices: list[ConsoleCourseCurrencyPrice] = Field(default_factory=list, max_length=100)
    regional_prices: list[ConsoleCourseRegionalPrice] = Field(default_factory=list, max_length=250)
    offer: ConsoleCourseCashOffer | None = None
    coaching_extra_minor: StrictInt | None = Field(None, ge=1, le=1000000000)


class ConsoleReviewData(Schema):
    model_config = ConfigDict(extra="forbid")
    token_policy: CourseTokenPolicy | None = None
    presentation: ConsoleReviewPresentation
    cash_price: str = Field(..., max_length=36)
    cash_price_minor: StrictInt | None = Field(None, ge=0)
    pricing: ConsoleCourseCashPricing | None = None
    full_course_tokens: StrictInt | None = Field(None, ge=0, le=1000000000)
    components: list[ConsoleReviewComponentPrice] = Field(..., max_length=10000)
    bundles: list[ConsoleReviewBundle] = Field(..., max_length=200)
    stage_payment_plan: ConsoleReviewStagePaymentPlan | None = None


class ConsoleReviewWeek(Schema):
    id: str
    title: str
    component_count: int = 0
    origin: str = "lms"


class ConsoleReviewActivity(Schema):
    pricing_kind: str | None = None
    id: str
    week_id: str
    title: str
    kind: str
    duration_seconds: int | None
    question_count: int
    asset_count: int
    hidden: bool = False
    removed: bool = False
    origin: str = "lms"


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
    activity_count: int = 0
    retired_draft_components: int
    content_rules: list[ConsoleReviewContentRule]


class ConsoleReviewEditorAnswer(Schema):
    id: str
    text: str = Field(..., max_length=20000)
    is_correct: bool


class ConsoleReviewEditorQuestion(Schema):
    id: str
    text: str = Field(..., max_length=100000)
    type: str = ""
    points: float = Field(1, gt=0, le=1000)
    image_url: str = Field("", max_length=2000)
    answers: list[ConsoleReviewEditorAnswer] = Field(default_factory=list, max_length=1000)


class ConsoleReviewTopic(Schema):
    id: str = Field(..., max_length=200)
    name: str = Field("", max_length=500)
    question: str = Field("", max_length=100000)
    instructions: str = Field("", max_length=100000)


class ConsoleReviewField(Schema):
    key: str
    label: str


class ConsoleReviewChange(ConsoleReviewField):
    source: Any
    local: Any
    baseline: Any
    source_changed: bool


class ConsoleReviewMaterial(Schema):
    id: str
    kind: str
    uri: str
    filename: str
    origin: str


class ConsoleReviewResponse(Schema):
    kind: str
    topics: list[ConsoleReviewTopic]
    ksbs: list[dict[str, str]]
    benefits: list[str]
    evidence_required: bool
    expected_hours: float
    rubric: str
    fingerprint: str


class ConsoleReviewEditOut(Schema):
    component_id: str
    source_fingerprint: str
    mode: str
    title: str
    body: str
    source_kind: str
    settings: dict = Field(default_factory=dict)
    hidden: bool = False
    removed: bool = False
    questions: list[ConsoleReviewEditorQuestion] = Field(default_factory=list)
    fields: list[ConsoleReviewField]
    changes: list[ConsoleReviewChange]
    assets: list[ConsoleReviewMaterial]
    origin: str = "lms"
    topics: list[ConsoleReviewTopic]


class ConsoleReviewContentIn(Schema):
    model_config = ConfigDict(extra="forbid")
    expected_version: StrictInt = Field(..., ge=0)
    scope: Literal["week", "component"]
    target_id: str = Field(..., min_length=1, max_length=200)
    mode: Literal["follow", "protect", "freeze"]
    source_fingerprint: str = Field("", max_length=64)
    title: str | None = Field(None, max_length=160)
    body: str | None = Field(None, max_length=100000)
    settings: dict | None = None
    question_edits: list[ConsoleReviewEditorQuestion] | None = Field(None, max_length=2000)
    hidden: bool | None = None
    removed: bool | None = None
    reset_fields: list[str] | None = Field(None, max_length=100)
    topic_edits: list[ConsoleReviewTopic] | None = Field(None, max_length=100)


class ConsoleReviewStructureIn(Schema):
    model_config = ConfigDict(extra="forbid")
    expected_version: StrictInt = Field(..., ge=0)
    operation: Literal[
        "add_week", "add_component", "rename_week", "move_component", "order_weeks", "order_components"
    ]
    target_id: str = Field("", max_length=200)
    week_id: str = Field("", max_length=200)
    title: str = Field("", max_length=160)
    kind: str = Field("", max_length=50)
    order: list[str] | None = Field(None, max_length=10000)


class ConsoleReviewFileIn(Schema):
    model_config = ConfigDict(extra="forbid")
    expected_version: StrictInt = Field(..., ge=0)
    asset_id: str = Field("", max_length=200)
    operation: Literal["remove", "restore_source"]


class ConsoleReviewSaveIn(Schema):
    partial_prices: bool = False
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
    allow_unresolved_warnings: bool = False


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
    has_delivery: bool = False
    hidden: bool = False
    removed: bool = False
    settings: dict = Field(default_factory=dict)
    response: ConsoleReviewResponse | None = None


class ConsoleReviewQuizIn(Schema):
    model_config = ConfigDict(extra="forbid")
    fingerprint: str = Field(..., min_length=64, max_length=64)
    answers: dict


class ConsoleReviewResponseIn(ConsoleReviewQuizIn):
    pass


class ConsoleReviewDocumentOut(Schema):
    url: str
    expires_at: datetime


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
    join_url: str | None = None
    component_ids: list[str]
    recordings: list[ConsoleReviewRecording]


class ConsoleReviewDeliveryOut(Schema):
    mode: str
    sessions: list[ConsoleReviewSession]


class ConsoleReviewReadinessOut(Schema):
    ready: bool
    issues: list[str]


class ConsoleTokenAllocationIn(Schema):
    model_config = ConfigDict(extra="forbid")
    expected_version: StrictInt = Field(..., ge=0)
    base_signature: str
    source_fingerprint: str
    total_tokens: StrictInt = Field(..., ge=1, le=1000000000)
    components: list[ConsoleReviewComponentPrice] = Field(..., max_length=10000)


class ConsoleTokenAllocationItem(Schema):
    component_id: str
    seconds: int
    minutes: int
    basis: str
    token_price: int


class ConsoleTokenAllocationOut(Schema):
    total_tokens: int
    total_seconds: int
    estimated_count: int
    items: list[ConsoleTokenAllocationItem]


class TariffItemOut(Schema):
    id: str
    week_id: str
    title: str
    kind: str
    unit: str
    quantity: float | None
    token_price: int | None
    basis: Literal["measured", "missing", "reviewed", "reviewed_quantity"]
    can_measure: bool
    measurement_source: str | None = None
    missing_reason: str | None = None


class TariffSectionOut(Schema):
    total: int
    missing: int


class TariffPreviewOut(Schema):
    items: list[TariffItemOut]
    sections: dict[str, TariffSectionOut]
    review_hash: str
    total: int
    missing: int


class TariffDefaultsOut(Schema):
    rules: dict[str, ActivityRate]
    units: dict[str, list[str]]


class TariffDefaultsIn(Schema):
    rules: dict[str, ActivityRate] = Field(..., max_length=100)
    reason: str = Field(..., min_length=3, max_length=300)


@router.get("/lms-token-rates", response=TariffDefaultsOut)
def lms_token_rate_defaults(request):
    from apps.catalog.lms_tariffs import UNITS
    from apps.platform.services import get_setting

    staff(request)
    return {"rules": get_setting("lms.activity_token_rates", {}), "units": UNITS}


@router.put("/lms-token-rates", response=TariffDefaultsOut)
def lms_set_token_rate_defaults(request, data: TariffDefaultsIn):
    from django.db import transaction

    from apps.catalog.lms_tariffs import UNITS, validate_rules
    from apps.platform.services import set_setting

    staff(request)
    rules = data.model_dump()["rules"]
    if len(data.reason.strip()) < 3:
        from core.errors import ServiceError

        raise ServiceError("reason_required", "Enter a reason for the default rate change.")
    validate_rules(rules)
    with transaction.atomic():
        set_setting(key="lms.activity_token_rates", value=rules, by=request.user, is_public=False)
        audit_request(
            request,
            "lms_token_rates.changed",
            "lms_activity_rates",
            "default",
            {"rules": rules, "reason": data.reason},
        )
    return {"rules": rules, "units": UNITS}


@router.post("/lms-sources/{source_id}/review/activity-rates", response=TariffPreviewOut)
def lms_activity_rate_preview(request, source_id: UUID, data: CourseTokenPolicy):
    from apps.catalog.lms_tariffs import preview as rate_preview

    staff(request)
    row = service.listing(source_id)
    return rate_preview(row, service.outline(row), data.model_dump(mode="json"))


@router.post("/lms-sources/{source_id}/review/activities/{component_id}/measure", response=dict[str, int])
def lms_measure_activity(request, source_id: UUID, component_id: str):
    from apps.catalog.lms_tariffs import measure_file

    staff(request)
    return measure_file(service.listing(source_id), component_id)


class AudiencePreviewOut(Schema):
    members: int
    limit: int | None
    used: int


@router.post("/lms-sources/{source_id}/review/offer-audience", response=AudiencePreviewOut)
def lms_offer_audience(request, source_id: UUID, data: CourseTokenPolicy):
    from apps.catalog.lms_offer_models import LmsTokenRedemption
    from apps.catalog.lms_token_campaigns import audience

    staff(request)
    row = service.listing(source_id)
    offer = data.model_dump(mode="json")["offer"] or {}
    _, members = audience(row, offer)
    cap = offer.get("first_buyers")
    if offer.get("audience_percent"):
        quota = len(members) * offer["audience_percent"] // 100
        cap = min(cap, quota) if cap else quota
    campaign = row.mapping_info.get("token_campaign") or {}
    used = LmsTokenRedemption.objects.filter(campaign_id=campaign.get("id")).count() if campaign else 0
    return {"members": len(members), "limit": cap, "used": used}


@router.post("/lms-sources/{source_id}/review/token-allocation", response=ConsoleTokenAllocationOut)
def lms_token_allocation(request, source_id: UUID, data: ConsoleTokenAllocationIn):
    from apps.catalog.lms_token_allocation import preview

    staff(request)
    return preview(source_id=source_id, **data.model_dump(mode="json"))


@router.get("/lms-sources/{source_id}/review", response=ConsoleReviewOut)
def lms_review_workspace(request, source_id: UUID):
    staff(request)
    return review_out(source_id)


@router.get("/lms-sources/{source_id}/review/summary", response=ConsoleReviewOut)
def lms_review_summary(request, source_id: UUID):
    staff(request)
    return review_out(source_id, service.compact(service.workspace(service.listing(source_id))))


class ConsoleCoursePriceCurrency(Schema):
    code: str
    name: str
    exponent: int
    rate_available: bool


class ConsoleCoursePricingOptions(Schema):
    currencies: list[ConsoleCoursePriceCurrency]
    regional_enabled: bool
    initial: ConsoleCourseCashPricing
    offer_redeemed: int


class ConsoleLmsDefaultFact(Schema):
    field: str
    origin: str


class ConsoleLmsDefaultPerson(Schema):
    role: str
    name: str
    matched_user_id: UUID | None


class ConsoleLmsDefaultValues(Schema):
    presentation: ConsoleReviewPresentation
    cash_price: str
    cash_price_minor: int | None
    pricing: ConsoleCourseCashPricing | None


class ConsoleLmsDefaultsOut(Schema):
    data: ConsoleLmsDefaultValues
    fields: list[str]
    facts: list[ConsoleLmsDefaultFact]
    staff: list[ConsoleLmsDefaultPerson]
    programme_level: str
    missing: list[str]


@router.get("/lms-sources/{source_id}/review/defaults", response=ConsoleLmsDefaultsOut)
def lms_review_defaults(request, source_id: UUID):
    from apps.catalog.lms_defaults import proposals

    staff(request)
    row = service.listing(source_id)
    payload = service.outline(row)
    current = service.current_data(row, payload, [])
    saved = (row.mapping_info.get("review_workspace") or {}).get("data")
    # No curriculum arrays, fingerprints or price-offer scans are needed for
    # source suggestions. Preserve reviewed team members when suggesting a coach.
    data = saved if saved and saved["presentation"].get("setup") else current
    return proposals(row, data, payload)


@router.get("/lms-sources/{source_id}/review/pricing-options", response=ConsoleCoursePricingOptions)
def lms_review_pricing_options(request, source_id: UUID):
    from apps.catalog.lms_cash_pricing import options

    staff(request)
    return options(service.listing(source_id))


class ConsoleReviewWeekOut(Schema):
    week: ConsoleReviewWeek
    version: int
    activities: list[ConsoleReviewActivity]
    prices: list[ConsoleReviewComponentPrice]
    next_cursor: str | None


@router.get("/lms-sources/{source_id}/review/weeks/{week_id}", response=ConsoleReviewWeekOut)
def lms_review_week(request, source_id: UUID, week_id: str, cursor: str = ""):
    staff(request)
    return service.week(source_id, week_id, cursor)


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
def lms_review_save(request, source_id: UUID, data: ConsoleReviewSaveIn, compact: bool = False):
    staff(request)
    result = service.save_draft(source_id=source_id, **data.model_dump(mode="json"))
    audit_request(request, "lms_review.saved", "lms_course", source_id, {"version": result["version"]})
    return review_out(source_id, service.compact(result) if compact else result)


@router.post("/lms-sources/{source_id}/review/discard", response=ConsoleReviewOut)
def lms_review_discard(request, source_id: UUID, data: ConsoleReviewVersionIn, compact: bool = False):
    staff(request)
    result = service.discard_draft(source_id=source_id, **data.model_dump())
    audit_request(request, "lms_review.discarded", "lms_course", source_id, {"version": result["version"]})
    return review_out(source_id, service.compact(result) if compact else result)


@router.post("/lms-sources/{source_id}/review/publish", response=ConsoleReviewOut)
def lms_review_publish(request, source_id: UUID, data: ConsoleReviewPublishIn, compact: bool = False):
    staff(request)
    result = service.publish(source_id=source_id, actor=request.user, request=request, **data.model_dump())
    audit_request(
        request,
        "lms_review.published",
        "lms_course",
        source_id,
        {"version": result["version"], "allow_unresolved_warnings": data.allow_unresolved_warnings},
    )
    return review_out(source_id, service.compact(result) if compact else result)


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


@router.get(
    "/lms-sources/{source_id}/review/activities/{component_id}/assets/{asset_id}/document-preview",
    response=ConsoleReviewDocumentOut,
)
def lms_review_document(request, source_id: UUID, component_id: str, asset_id: str):
    from apps.catalog.lms_documents import prepare

    staff(request)
    return prepare(source_id, component_id, asset_id)


@router.get(
    "/lms-sources/{source_id}/review/activities/{component_id}/assets/{asset_id}/preview.pdf",
    response={200: bytes, 206: bytes, 416: bytes},
)
def lms_review_document_pdf(request, source_id: UUID, component_id: str, asset_id: str):
    from apps.catalog.lms_documents import pdf, pdf_response

    staff(request)
    return pdf_response(request, pdf(source_id, component_id, asset_id))


@router.post(
    "/lms-sources/{source_id}/review/activities/{component_id}/try-quiz", response=ConsoleReviewQuizOut
)
def lms_review_quiz(request, source_id: UUID, component_id: str, data: ConsoleReviewQuizIn):
    staff(request)
    return preview.try_quiz(source_id, component_id, **data.model_dump())


@router.post("/lms-sources/{source_id}/review/activities/{component_id}/try-response", response=dict)
def lms_review_response(request, source_id: UUID, component_id: str, data: ConsoleReviewResponseIn):
    staff(request)
    return preview.try_response(source_id, component_id, **data.model_dump())


@router.get("/lms-sources/{source_id}/review/delivery", response=ConsoleReviewDeliveryOut)
def lms_review_delivery(request, source_id: UUID, mode: str = "mix", component: str = ""):
    staff(request)
    return preview.delivery(source_id, mode, component)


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
def lms_review_content(request, source_id: UUID, data: ConsoleReviewContentIn, compact: bool = False):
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
    return review_out(source_id, service.compact(result) if compact else result)


@router.post("/lms-sources/{source_id}/review/structure", response=ConsoleReviewOut)
def lms_review_structure(request, source_id: UUID, data: ConsoleReviewStructureIn):
    from apps.catalog.lms_authoring import save

    staff(request)
    result = save(source_id=source_id, **data.model_dump())
    audit_request(
        request, "lms_review.structure_saved", "lms_course", source_id, {"operation": data.operation}
    )
    return review_out(source_id, service.compact(result))


@router.post("/lms-sources/{source_id}/review/activities/{component_id}/upload", response=ConsoleReviewOut)
def lms_review_upload(
    request,
    source_id: UUID,
    component_id: str,
    expected_version: Form[int],
    file: File[UploadedFile],
    replace_asset: Form[str] = "",
):
    from apps.catalog.lms_materials import upload

    staff(request)
    result = upload(
        source_id=source_id,
        component_id=component_id,
        expected_version=expected_version,
        file=file,
        replace_asset=replace_asset,
    )
    audit_request(
        request, "lms_review.material_uploaded", "lms_course", source_id, {"component_id": component_id}
    )
    return review_out(source_id, service.compact(result))


@router.post("/lms-sources/{source_id}/review/activities/{component_id}/files", response=ConsoleReviewOut)
def lms_review_files(request, source_id: UUID, component_id: str, data: ConsoleReviewFileIn):
    from apps.catalog.lms_materials import change

    staff(request)
    result = change(source_id=source_id, component_id=component_id, **data.model_dump())
    audit_request(
        request,
        "lms_review.material_changed",
        "lms_course",
        source_id,
        {"component_id": component_id, "operation": data.operation},
    )
    return review_out(source_id, service.compact(result))


@router.get("/lms-sources/{source_id}/review/readiness", response=ConsoleReviewReadinessOut)
def lms_review_readiness(request, source_id: UUID):
    from copy import copy

    from apps.catalog.lms_course_setup import publication_issues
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
    presentation = saved["data"]["presentation"] if saved.get("data") else service.presentation(row)
    if (saved.get("data") or {}).get("token_policy"):
        from copy import deepcopy

        from apps.catalog.lms_tariffs import apply_review
        from core.errors import ServiceError

        try:
            apply_review(row, deepcopy(saved["data"]), service.outline(row), publishing=True)
        except ServiceError as error:
            issues = [*issues, "token_pricing_review:" + error.message]
    issues = list(dict.fromkeys([*issues, *publication_issues(presentation)]))
    return {"ready": not issues, "issues": issues}


class ConsoleLmsTutorOut(Schema):
    id: UUID
    name: str
    headline: str
    avatar_url: str
    slug: str | None


@router.get("/lms-tutors", response=list[ConsoleLmsTutorOut])
def lms_tutor_options(request):
    from apps.identity.models import InstructorProfile

    staff(request)
    rows = (
        InstructorProfile.objects.filter(status="approved", user__is_active=True)
        .select_related("user")
        .order_by("user__full_name")[:500]
    )
    return [
        {
            "id": p.user_id,
            "name": p.user.full_name,
            "headline": p.headline,
            "avatar_url": p.user.avatar_url or "",
            "slug": p.public_slug,
        }
        for p in rows
    ]
