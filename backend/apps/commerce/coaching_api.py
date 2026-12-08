"""Prices are public; purchased booking links and upgrade checkout are owner-only."""

from uuid import UUID

from django.shortcuts import get_object_or_404
from ninja import Field, Router, Schema

from apps.catalog import course_coaching
from apps.catalog.models import Course
from core.auth import session_auth
from core.money import request_currency

from . import pricing, promotions
from .course_coaching import upgrade
from .schemas import CheckoutOut

router = Router(tags=["coaching"])


class CourseCoachingOfferOut(Schema):
    available: bool
    extra_minor: int = 0
    without_minor: int | None = None
    with_minor: int | None = None
    currency: str
    exponent: int


class PurchasedCoachOut(Schema):
    user_id: UUID
    name: str
    booking_url: str


class CourseCoachingStatusOut(Schema):
    included: bool
    coaches: list[PurchasedCoachOut]
    can_add: bool
    extra_minor: int | None
    currency: str
    exponent: int


class CoachingUpgradeIn(Schema):
    currency: str = Field(..., min_length=3, max_length=3)


@router.get("/courses/{course_id}/offer", response=CourseCoachingOfferOut, auth=None)
def offer(request, course_id: UUID, currency: str | None = None):
    cur = request_currency(request, currency)
    course = get_object_or_404(
        Course, pk=course_id, status="published", owner_org__isnull=True, deleted_at__isnull=True
    )
    result = {"available": False, "currency": cur["code"], "exponent": cur["exponent"]}
    extra = course_coaching.offers([course_id], cur["code"]).get(course_id)
    quote = pricing.quote([course_id], cur["code"]).get(course_id)
    if not extra or not quote or quote["list_minor"] < extra["extra_minor"]:
        return result
    full, base = quote["list_minor"], quote["list_minor"] - extra["extra_minor"]
    campaign = next(
        (
            lv
            for lv in promotions.live(["campaign"], None)
            if lv.public and lv.covers_course(course.pk, course.category_id)
        ),
        None,
    )
    if campaign:
        full, base = (promotions.discounted(amount, campaign.pct, cur["exponent"]) for amount in (full, base))
    return {
        **result,
        "available": True,
        "extra_minor": extra["extra_minor"],
        "without_minor": base,
        "with_minor": full,
    }


@router.get("/access/{access_id}", response=CourseCoachingStatusOut, auth=session_auth)
def status(request, access_id: UUID, currency: str | None = None):
    cur = request_currency(request, currency)
    _, result = course_coaching.learner_status(user=request.user, access_id=access_id, currency=cur["code"])
    return {**result, "exponent": cur["exponent"]}


@router.post("/access/{access_id}/checkout", response=CheckoutOut, auth=session_auth)
def checkout(request, access_id: UUID, body: CoachingUpgradeIn):
    result = upgrade(user=request.user, access_id=access_id, currency=body.currency.upper())
    order = result["order"]
    return {
        "order_id": order.pk,
        "status": order.status,
        "checkout_url": result["checkout_url"],
        "total_minor": order.total_minor,
        "currency": order.currency_id,
    }
