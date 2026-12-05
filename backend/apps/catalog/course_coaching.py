"""Server-priced optional coaching; booking links are released only by paid receipts."""

from copy import deepcopy
from decimal import ROUND_HALF_UP, Decimal
from urllib.parse import urlsplit

from django.utils import timezone

from core.errors import ServiceError


def booking_url(value):
    try:
        url = urlsplit(value)
        valid = (
            url.scheme == "https"
            and url.hostname
            and not url.username
            and not url.password
            and url.port in (None, 443)
            and len(value) <= 2048
            and not any(c.isspace() or ord(c) < 32 for c in value)
            and "\\" not in value
        )
    except ValueError:
        valid = False
    if not valid:
        raise ServiceError("invalid_booking_url", "Use the coach's full HTTPS booking link.")
    return value


def snapshot(row):
    from apps.identity.models import InstructorProfile

    from .lms_course_setup import coaching_included

    setup = row.mapping_info.get("course_setup") or {}
    if not coaching_included(setup):
        return None
    team = setup.get("team", [])
    profiles = {
        str(p.user_id): p
        for p in InstructorProfile.objects.filter(
            user_id__in=[m["user_id"] for m in team],
            status="approved",
            user__is_active=True,
            user__anonymized_at__isnull=True,
        ).select_related("user")
    }
    coaches = []
    for member in team:
        profile = profiles.get(str(member["user_id"]))
        if profile and member.get("booking_url"):
            coaches.append(
                {
                    "user_id": str(profile.user_id),
                    "name": profile.user.full_name,
                    "booking_url": booking_url(member["booking_url"]),
                }
            )
    if not coaches:
        return None
    return {"included": True, "coaches": coaches}


def offers(courses, currency):
    from apps.commerce.models import CoursePrice, Currency
    from apps.commerce.pricing import latest_rate

    from .lms_cash_pricing import ownership
    from .lms_models import LmsCourse

    rows = LmsCourse.objects.filter(
        course_id__in=courses,
        is_public=True,
        archived_at__isnull=True,
        source_present=True,
        published_revision__isnull=False,
    )
    target = Currency.objects.get(code=currency, is_active=True)
    prices = {p.course_id: p for p in CoursePrice.objects.filter(course_id__in=courses)}
    result, seen = {}, set()
    for row in rows:
        if row.course_id in seen:
            raise ServiceError(
                "delivery_required", "Choose one course delivery before buying coaching.", status=409
            )
        seen.add(row.course_id)
        saved = snapshot(row)
        if saved is None:
            continue
        meta = ownership(row)
        price = prices.get(row.course_id)
        if price is None:
            continue
        if (
            meta.get("coaching_extra_minor")
            and not price.is_free
            and meta.get("tier_id") != str(price.tier_id)
        ):
            raise ServiceError(
                "coaching_price_review",
                "The course price changed outside this coaching setup. Review the coaching price before accepting payment.",
                status=409,
            )
        amount = (
            (meta.get("coaching_extra_minor") or 0)
            if not price.is_free and meta.get("tier_id") == str(price.tier_id)
            else 0
        )
        primary = (
            Currency.objects.filter(code=meta.get("currency", "GBP"), is_active=True).first()
            if amount
            else target
        )
        if amount and primary is None:
            raise ServiceError(
                "coaching_price_review", "The coaching price currency needs administrator review.", status=409
            )
        fee = (
            int(
                (
                    Decimal(amount)
                    / (10**primary.exponent)
                    / latest_rate(primary.code)
                    * latest_rate(target.code)
                    * (10**target.exponent)
                ).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            )
            if amount
            else 0
        )
        result[row.course_id] = {"extra_minor": max(1, fee) if amount else 0, "snapshot": saved}
    return result


def cart_quotes(*, user, courses, quotes, currency, choices=None):
    from apps.commerce.models import CartItem

    choices = choices or {}
    if any(
        str(key) not in {str(cid) for cid in courses} or type(value) is not bool
        for key, value in choices.items()
    ):
        raise ServiceError("invalid_coaching_choice", "Choose coaching only for courses in this checkout.")
    stored = {
        str(cid): value
        for cid, value in CartItem.objects.filter(user=user, course_id__in=courses).values_list(
            "course_id", "include_coaching"
        )
    }
    available = offers(courses, currency)
    resolved = {}
    for cid, offer in available.items():
        included = choices.get(str(cid), stored.get(str(cid)))
        included = True if included is None else included
        resolved[cid] = {**deepcopy(offer), "included": included}
        if not included:
            amount = quotes[cid]["list_minor"] - offer["extra_minor"]
            if amount < 0:
                raise ServiceError(
                    "coaching_price_review",
                    "The course and coaching prices need administrator review.",
                    status=409,
                )
            quotes[cid] = {**quotes[cid], "list_minor": amount}
    for key, value in choices.items():
        if value and not any(str(cid) == str(key) for cid in available):
            raise ServiceError(
                "coaching_unavailable", "Coaching is not currently available for this course.", status=409
            )
    return resolved


def purchased(access):
    from apps.commerce.models import OrderItem

    from .access_duration import expires

    if not access.enrollment_id:
        return None
    items = (
        OrderItem.objects.filter(
            user_id=access.user_id,
            org_id=access.org_id,
            course_id=access.enrollment.course_id,
            lms_source_course_id=access.source_course_id,
            order__user_id=access.user_id,
            order__status__in=["paid", "partially_refunded"],
            refunded_at__isnull=True,
            lms_scope__coaching__included=True,
        )
        .select_related("order")
        .order_by("created_at")
    )
    for item in items:
        if not item.order.paid_at:
            continue
        end = expires(item.order.paid_at, item.lms_scope)
        if end and end <= timezone.now():
            continue
        if (
            item.lms_scope.get("purchase_kind") == "coaching_upgrade"
            and item.enrollment_id != access.enrollment_id
        ):
            continue
        return item.lms_scope["coaching"]
    return None


def learner_status(*, user, access_id, currency):
    from apps.learning.lms_services import access_for

    access = access_for(user, access_id)
    saved = purchased(access)
    # Coaching adds support to existing personal learning; it never unlocks
    # unpaid activities or changes an instalment contract.
    full = access.org_id is None and bool(access.enrollment_id)
    offer = (
        offers([access.enrollment.course_id], currency).get(access.enrollment.course_id)
        if full and not saved
        else None
    )
    return access, {
        "included": saved is not None,
        "coaches": deepcopy(saved["coaches"]) if saved else [],
        "can_add": offer is not None,
        "extra_minor": offer["extra_minor"] if offer else None,
        "currency": currency,
    }
