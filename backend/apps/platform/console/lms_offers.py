"""Explicit Source activity selection and editable token prices."""

from uuid import UUID

from django.shortcuts import get_object_or_404
from ninja import Field, Schema
from pydantic import ConfigDict, StrictInt

from apps.catalog import lms_offers
from apps.catalog.lms_models import LmsCourse
from apps.catalog.lms_offer_models import LmsTokenOffer
from apps.learning.lms_services import content_outline

from ..services import audit_request
from .common import router, staff


class ConsoleLmsTokenOfferIn(Schema):
    model_config = ConfigDict(extra="forbid")
    expected_version: StrictInt = Field(..., ge=0)
    title: str = Field(..., min_length=1, max_length=160)
    component_ids: list[str] = Field(..., min_length=1, max_length=10000)
    token_price: StrictInt = Field(..., ge=1, le=1_000_000_000)
    is_active: bool


class ConsoleLmsTokenOfferOut(Schema):
    id: UUID
    title: str
    component_ids: list[str]
    token_price: int
    version: int
    is_active: bool


class ConsoleLmsTokenOffersOut(Schema):
    items: list[ConsoleLmsTokenOfferOut]
    next_cursor: UUID | None = None


class ConsoleLmsSelectionActivityOut(Schema):
    id: str
    title: str
    kind: str


class ConsoleLmsSelectionWeekOut(Schema):
    id: str
    title: str
    activities: list[ConsoleLmsSelectionActivityOut]


class ConsoleLmsSelectionOut(Schema):
    weeks: list[ConsoleLmsSelectionWeekOut]


@router.get("/lms-sources/{source_id}/selection", response=ConsoleLmsSelectionOut)
def lms_source_selection(request, source_id: UUID):
    staff(request)
    material = get_object_or_404(LmsCourse.objects.select_related("latest_revision"), pk=source_id)
    payload = content_outline(material, material.latest_revision)
    return {
        "weeks": [
            {
                "id": week["id"],
                "title": week["title"],
                "activities": [
                    {"id": row["id"], "title": row["title"], "kind": row["type"]}
                    for row in payload["components"]
                    if row["week_id"] == week["id"]
                ],
            }
            for week in payload["weeks"]
        ]
    }


@router.get("/lms-sources/{source_id}/token-offers", response=ConsoleLmsTokenOffersOut)
def lms_token_offers(request, source_id: UUID, cursor: UUID | None = None):
    staff(request)
    get_object_or_404(LmsCourse, pk=source_id)
    rows = LmsTokenOffer.objects.filter(source_course_id=source_id).order_by("-id")
    if cursor:
        rows = rows.filter(id__lt=cursor)
    page = list(rows[:101])
    return {"items": page[:100], "next_cursor": page[99].pk if len(page) > 100 else None}


def _save(request, source_id, data, offer_id=None):
    staff(request)
    row = lms_offers.save(by=request.user, source_id=source_id, offer_id=offer_id, **data.model_dump())
    audit_request(
        request,
        "lms_offer.saved",
        "lms_token_offer",
        row.pk,
        {
            "version": row.version,
            "component_count": len(row.component_ids),
            "token_price": row.token_price,
            "is_active": row.is_active,
        },
    )
    return row


@router.post("/lms-sources/{source_id}/token-offers", response=ConsoleLmsTokenOfferOut)
def lms_create_token_offer(request, source_id: UUID, data: ConsoleLmsTokenOfferIn):
    return _save(request, source_id, data)


@router.put("/lms-sources/{source_id}/token-offers/{offer_id}", response=ConsoleLmsTokenOfferOut)
def lms_update_token_offer(request, source_id: UUID, offer_id: UUID, data: ConsoleLmsTokenOfferIn):
    return _save(request, source_id, data, offer_id)
