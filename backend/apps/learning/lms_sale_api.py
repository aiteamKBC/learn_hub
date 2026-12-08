"""Public offer metadata and authenticated, server-priced wallet purchases."""

from uuid import UUID

from ninja import Field, Schema
from pydantic import ConfigDict, StrictInt

from apps.catalog.lms_models import LmsCourse
from apps.catalog.lms_offer_models import LmsTokenOffer
from apps.catalog.models import Course
from core.errors import ServiceError


class LmsPublicTokenOfferOut(Schema):
    id: UUID
    title: str
    token_price: int
    version: int
    component_count: int
    owned: bool


class LmsTokenQuoteOut(Schema):
    regular: int
    offer_price: int | None
    price: int
    discount_percent: float
    upgrade_credit: int
    remaining: int | None
    ends_at: str | None
    version: str


class LmsPublicTokenOffersOut(Schema):
    items: list[LmsPublicTokenOfferOut]
    next_cursor: UUID | None = None
    source_course_id: UUID | None = None
    access_id: UUID | None = None
    full_access: bool = False
    full_course_token_price: int | None = None
    token_quote: LmsTokenQuoteOut | None = None


class LmsCurriculumActivityOut(Schema):
    id: str
    title: str
    kind: str
    token_price: int | None = None


class LmsCurriculumSectionOut(Schema):
    id: str
    title: str
    activities: list[LmsCurriculumActivityOut]


class LmsCurriculumStageOut(Schema):
    id: str
    title: str
    sections: list[LmsCurriculumSectionOut]


class LmsPublicCurriculumOut(Schema):
    source_course_id: UUID | None = None
    stages: list[LmsCurriculumStageOut] = []


class LmsTokenUnlockIn(Schema):
    model_config = ConfigDict(extra="forbid")
    expected_version: StrictInt = Field(..., ge=1)


class LmsFullTokenUnlockIn(Schema):
    model_config = ConfigDict(extra="forbid")
    expected_price: StrictInt = Field(..., ge=0)
    expected_version: str | None = Field(None, max_length=64)


class LmsTokenUnlockOut(Schema):
    access_id: UUID
    entitlement_id: UUID
    tokens_spent: int
    balance: int


def register(router):
    @router.get("/lms-offers/{course_id}/curriculum", response=LmsPublicCurriculumOut, auth=None)
    def lms_public_curriculum(request, course_id: UUID):
        from apps.learning.lms_services import content_outline
        from core import html

        sources = list(
            LmsCourse.objects.filter(
                course_id=course_id,
                course__owner_org__isnull=True,
                course__status="published",
                course__deleted_at__isnull=True,
                is_public=True,
                archived_at__isnull=True,
                source_present=True,
                published_revision__supported=True,
            ).select_related("published_revision", "connection")[:2]
        )
        if len(sources) != 1:
            return {"stages": []}
        source = sources[0]
        payload = content_outline(source, source.published_revision)
        visible = [
            item
            for item in payload["components"]
            if not item.get("local_hidden") and not item.get("local_removed")
        ]
        prices = {
            offer.component_ids[0]: offer.token_price
            for offer in LmsTokenOffer.objects.filter(
                source_course=source, course_id=course_id, is_active=True
            ).only("component_ids", "token_price")
            if len(offer.component_ids) == 1
        }
        saved = (source.mapping_info.get("review_workspace") or {}).get("base_data") or {}
        bundles = saved.get("bundles") or []
        assigned = set()
        stages = []
        for index, bundle in enumerate(bundles):
            ids = set(bundle.get("component_ids") or []) - assigned
            assigned.update(ids)
            sections = []
            for week in payload["weeks"]:
                activities = [
                    {
                        "id": item["id"],
                        "title": html.plain(item.get("title", ""), 160),
                        "kind": item.get("type", "activity"),
                        "token_price": prices.get(item["id"]),
                    }
                    for item in visible
                    if item["week_id"] == week["id"] and item["id"] in ids
                ]
                if activities:
                    sections.append(
                        {
                            "id": week["id"],
                            "title": html.plain(week.get("title", ""), 160),
                            "activities": activities,
                        }
                    )
            if sections:
                stages.append(
                    {
                        "id": str(bundle.get("offer_id") or index),
                        "title": html.plain(bundle.get("title", ""), 160),
                        "sections": sections,
                    }
                )
        remaining = []
        for week in payload["weeks"]:
            activities = [
                {
                    "id": item["id"],
                    "title": html.plain(item.get("title", ""), 160),
                    "kind": item.get("type", "activity"),
                    "token_price": prices.get(item["id"]),
                }
                for item in visible
                if item["week_id"] == week["id"] and item["id"] not in assigned
            ]
            if activities:
                remaining.append(
                    {
                        "id": week["id"],
                        "title": html.plain(week.get("title", ""), 160),
                        "activities": activities,
                    }
                )
        if remaining:
            stages.append(
                {
                    "id": "unassigned",
                    "title": "Other course content" if stages else "Course content",
                    "sections": remaining,
                }
            )
        return {"source_course_id": source.pk, "stages": stages}

    @router.get("/lms-offers/{course_id}", response=LmsPublicTokenOffersOut, auth=None)
    def lms_public_token_offers(request, course_id: UUID, cursor: UUID | None = None):
        from .lms_token_sales import owned_access

        course = Course.objects.filter(
            pk=course_id, owner_org__isnull=True, status="published", deleted_at__isnull=True
        ).first()
        if not course:
            return {"items": []}
        materials = list(
            LmsCourse.objects.filter(
                course=course,
                is_public=True,
                archived_at__isnull=True,
                source_present=True,
                published_revision__supported=True,
            ).select_related("course")[:2]
        )
        if len(materials) != 1:
            return {"items": []}
        from apps.catalog.lms_token_campaigns import quote

        source = materials[0]
        access, selected = owned_access(request.user, source.pk)
        if access is None and request.user.is_authenticated:
            from apps.platform.access import resolve

            if resolve(request.user, "course", course.pk).allowed:
                selected = None
        rows = LmsTokenOffer.objects.filter(
            source_course_id=source.pk, course=course, is_active=True
        ).order_by("-id")
        if cursor:
            rows = rows.filter(id__lt=cursor)
        page = list(rows[:101])
        terms = quote(source, request.user, selected)
        return {
            "items": [
                {
                    "id": row.pk,
                    "title": row.title,
                    "token_price": row.token_price,
                    "version": row.version,
                    "component_count": len(row.component_ids),
                    "owned": selected is None or set(row.component_ids) <= selected,
                }
                for row in page[:100]
            ],
            "next_cursor": page[99].pk if len(page) > 100 else None,
            "source_course_id": source.pk,
            "access_id": access.pk if access else None,
            "full_access": selected is None,
            "full_course_token_price": terms["price"] if terms else course.full_course_token_price,
            "token_quote": terms,
        }

    @router.post("/lms-offers/{course_id}/unlock-course", response=LmsTokenUnlockOut)
    def lms_unlock_full_course(request, course_id: UUID, data: LmsFullTokenUnlockIn):
        from apps.commerce.unlock import AlreadyUnlocked, NoPriceSet
        from apps.commerce.wallet import InsufficientTokens

        from .lms_token_sales import unlock_full

        try:
            return unlock_full(
                user=request.user,
                course_id=course_id,
                expected_price=data.expected_price,
                expected_version=data.expected_version,
                request=request,
            )
        except (AlreadyUnlocked, NoPriceSet) as error:
            raise ServiceError("offer_unavailable", str(error), status=409) from None
        except InsufficientTokens:
            raise ServiceError(
                "insufficient_tokens", "You do not have enough tokens for this course.", status=409
            ) from None

    @router.post("/lms-offers/{offer_id}/unlock", response=LmsTokenUnlockOut)
    def lms_unlock_token_offer(request, offer_id: UUID, data: LmsTokenUnlockIn):
        from apps.commerce.wallet import InsufficientTokens

        from .lms_token_sales import unlock

        try:
            return unlock(
                user=request.user, offer_id=offer_id, expected_version=data.expected_version, request=request
            )
        except InsufficientTokens:
            raise ServiceError(
                "insufficient_tokens", "You do not have enough tokens for this offer.", status=409
            ) from None
