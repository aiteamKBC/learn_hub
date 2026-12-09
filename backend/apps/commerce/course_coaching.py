"""An upgrade is a normal signed-payment order, separate from the course purchase."""

from copy import deepcopy

from django.db import transaction

from apps.catalog.course_coaching import learner_status, offers, purchased
from core.errors import ServiceError

from . import gateway, pricing, services
from .models import Currency, OrderItem


@transaction.atomic
def upgrade(*, user, access_id, currency):
    from apps.learning.lms_work import lock_learner

    services.personal_only(user)
    from core.money import is_payable

    cur = (
        Currency.objects.filter(code=currency, is_active=True, stripe_supported=True).first()
        if is_payable(currency)
        else None
    )
    if cur is None:
        raise ServiceError("bad_currency", "This payment currency is not available.")
    lock_learner(f"coaching-upgrade:{user.pk}:{access_id}")
    access, status = learner_status(user=user, access_id=access_id, currency=currency)
    if access.org_id or not access.enrollment_id or purchased(access):
        raise ServiceError(
            "coaching_already_included",
            "Coaching is already included, or this access is not a personal course purchase.",
            status=409,
        )
    if not status["can_add"]:
        raise ServiceError(
            "coaching_unavailable", "Coaching is not currently offered for this course.", status=409
        )
    pending = (
        OrderItem.objects.filter(
            user=user,
            enrollment_id=access.enrollment_id,
            lms_source_course_id=access.source_course_id,
            lms_scope__purchase_kind="coaching_upgrade",
            order__status="pending",
        )
        .select_related("order")
        .order_by("-created_at")
        .first()
    )
    if pending and pending.order.stripe_session_id:
        session = gateway.retrieve_checkout_session(pending.order.stripe_session_id)
        if session.get("status") == "open" and session.get("url"):
            return {"order": pending.order, "checkout_url": session["url"]}
        if session.get("status") != "expired":
            raise ServiceError(
                "coaching_payment_pending",
                "Your coaching payment is being confirmed. Please check again shortly.",
                status=409,
            )
        services.expire_order(order_id=pending.order_id)
    course = access.enrollment.course
    offer = offers([course.pk], currency)[course.pk]
    amount = offer["extra_minor"]
    scope = {
        **deepcopy(access.entitlement_scope),
        "approved": True,
        "purchase_kind": "coaching_upgrade",
        "coaching": deepcopy(offer["snapshot"]),
        "access_days": None,
        "access_duration": None,
    }
    priced = {
        "currency": cur,
        "coupon": None,
        "promotion": None,
        "country": "",
        "rate": pricing.latest_rate(currency),
        "courses": {course.pk: course},
        "lines": [(course.pk, amount, amount)],
        "subtotal": amount,
        "total": amount,
        "purchase_bindings": {
            course.pk: {
                "lms_source_course_id": access.source_course_id,
                "lms_source_revision_id": access.revision_id,
                "lms_scope": scope,
            }
        },
    }
    result = services._hosted_order(user=user, priced=priced)
    result["order"].items.update(enrollment_id=access.enrollment_id)
    return result
