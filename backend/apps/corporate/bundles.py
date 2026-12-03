"""Course bundles and multi-course seat purchases.

* The platform admin builds a bundle: some courses + one seat price.
* A company admin buys seats in several courses with ONE Stripe payment, either
  - from a bundle: every seat costs the bundle's seat price, split between its courses
    however the company likes (a course may get no seats), or
  - as a basket: any recorded courses, each at its normal seat price.
* Each course becomes its own SeatPurchase (same ledger as single-course purchases), all
  sharing `checkout_group`. The webhook marks the whole group paid, then the employees
  named for each course are invited exactly as for a single purchase.
"""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.commerce import gateway
from apps.platform.services import audit_request
from core.errors import ServiceError
from core.permissions import ROLE_RANK, OrgRole

from .models import SeatPurchase

MAX_LINES = 20
MAX_SEATS = 500


# ------------------------------------------------------------------ reads
# A "bundle" on the company side is a package (commerce.CashPackage) with a seat price.


def active_bundles():
    from django.db.models import Q

    from apps.commerce.models import CashPackage

    now = timezone.now()
    return (
        CashPackage.objects.filter(is_active=True, seat_price_minor__isnull=False)
        .filter(Q(starts_at__isnull=True) | Q(starts_at__lte=now))
        .filter(Q(ends_at__isnull=True) | Q(ends_at__gte=now))
        .prefetch_related("courses__course")
        .order_by("name")
    )


def bundle_out(b) -> dict:
    from .offerings import recorded_course_prices

    items = sorted(b.courses.all(), key=lambda i: (i.position, i.course.title))
    normal = dict(
        recorded_course_prices()
        .filter(course_id__in=[i.course_id for i in items])
        .values_list("course_id", "tier__gbp_minor")
    )
    return {
        "id": str(b.id),
        "title": b.name,
        "description": b.description,
        "seat_price_minor": b.seat_price_minor,
        "is_active": b.is_active,
        "currency": "GBP",
        "courses": [
            {
                "course_id": str(i.course_id),
                "title": i.course.title,
                "slug": i.course.slug,
                # seats can be bought only in courses sold as recorded today
                "seats_on_sale": i.course_id in normal,
                "normal_price_minor": normal.get(i.course_id),
            }
            for i in items
        ],
    }


# ------------------------------------------------------------------ company checkout


def create_basket_checkout(request, lines: list[dict], *, bundle_id=None, source="manual") -> dict:
    """lines: [{course_id, quantity, employees: [{email, full_name, job_title}]}].
    Every seat must have an employee before paying (same rule as one course)."""
    from apps.org.models import Organization, OrgMember

    from .offerings import ensure_recorded_offering
    from .pending import _clean_rows

    org_id = getattr(request, "org_id", None)
    if org_id is None:
        raise ServiceError("no_org", "Organization context required.", status=400)
    member = OrgMember.objects.filter(org_id=org_id, user_id=request.user.id, removed_at__isnull=True).first()
    if member is None or ROLE_RANK.get(OrgRole(member.role), -1) < ROLE_RANK[OrgRole.ADMIN]:
        raise ServiceError("forbidden", "Only company admins or owners may purchase.", status=403)
    if source not in ("manual", "csv"):
        source = "manual"

    lines = [ln for ln in lines if int(ln.get("quantity") or 0) > 0]
    if not lines:
        raise ServiceError("empty_basket", "Add seats to at least one course.", status=400)
    if len(lines) > MAX_LINES:
        raise ServiceError("too_many_courses", f"Up to {MAX_LINES} courses in one payment.", status=400)
    ids = [str(ln["course_id"]) for ln in lines]
    if len(set(ids)) != len(ids):
        raise ServiceError("duplicate_course", "Each course can appear once.", status=400)
    if sum(int(ln["quantity"]) for ln in lines) > MAX_SEATS:
        raise ServiceError("bad_quantity", f"Up to {MAX_SEATS} seats in one payment.", status=400)

    bundle = None
    if bundle_id:
        bundle = active_bundles().filter(pk=bundle_id).first()
        if bundle is None:
            raise ServiceError("bundle_not_found", "This package is not on sale.", status=404)
        allowed = {str(i.course_id) for i in bundle.courses.all()}
        if not set(ids) <= allowed:
            raise ServiceError("not_in_bundle", "One of these courses is not in the package.", status=400)

    # the same employee may be listed in several courses (one seat each); within a course
    # each person appears once (_clean_rows refuses duplicates)
    prepared = []
    for ln in lines:
        qty = int(ln["quantity"])
        offering, price = ensure_recorded_offering(ln["course_id"])
        if offering is None:
            raise ServiceError(
                "offering_not_found", "Seats in one of these courses are not on sale.", status=404
            )
        rows = _clean_rows(ln.get("employees") or [])
        if len(rows) != qty:
            raise ServiceError(
                "employees_required",
                f"{offering.course.title}: add an email for every seat before paying ({len(rows)} of {qty}).",
                status=400,
            )
        unit = bundle.seat_price_minor if bundle else price.tier.gbp_minor
        coached = int(ln.get("coached_seats") or 0)  # C1: seats that include a coach
        coach = (0, 0)
        if coached:
            from apps.learning.coaching import require_offer

            if coached > qty:
                raise ServiceError(
                    "too_many_coached", f"{offering.course.title}: more coached seats than seats.", status=400
                )
            o = require_offer(offering.course_id)
            coach = (o.price_minor, o.sessions_included)
        prepared.append((offering, qty, unit, [{**r, "_source": source} for r in rows], coached, coach))

    group = uuid.uuid4()
    with transaction.atomic():
        purchases = [
            SeatPurchase.objects.create(
                org_id=org_id,
                offering=offering,
                buyer=request.user,
                quantity=qty,
                unit_price_minor=unit,
                currency="GBP",
                total_minor=unit * qty + coach[0] * coached,
                gbp_total_minor=unit * qty + coach[0] * coached,
                status=SeatPurchase.Status.PENDING,
                planned_employees=planned,
                checkout_group=group,
                package=bundle,
                coached_seats=coached,
                coaching_unit_minor=coach[0],
                coaching_sessions=coach[1],
            )
            for offering, qty, unit, planned, coached, coach in prepared
        ]

    org = Organization.objects.filter(pk=org_id).first()
    suffix = f" ({bundle.name})" if bundle else ""
    session = gateway.create_checkout_session(
        mode="payment",
        line_items=[
            {
                "price_data": {
                    "currency": "gbp",
                    "unit_amount": unit,
                    "product_data": {"name": f"{offering.course.title}: company seats{suffix}"},
                },
                "quantity": qty,
            }
            for offering, qty, unit, *_ in prepared
        ]
        + [
            {
                "price_data": {
                    "currency": "gbp",
                    "unit_amount": coach[0],
                    "product_data": {"name": f"{offering.course.title}: coach for a seat"[:250]},
                },
                "quantity": coached,
            }
            for offering, _, _, _, coached, coach in prepared
            if coached
        ],
        metadata={"kind": "corporate_basket", "id": str(group), "org_id": str(org_id)},
        customer_email=request.user.email,
        customer=(org.stripe_customer_id if org else "") or "",
        success_url=f"{settings.FRONTEND_URL}/business/purchases?success=1",
        cancel_url=f"{settings.FRONTEND_URL}/business/packages",
        idempotency_key=f"corp_basket_{group}",
    )
    SeatPurchase.objects.filter(checkout_group=group).update(
        stripe_session_id=session["id"], updated_at=timezone.now()
    )
    total = sum(p.total_minor for p in purchases)
    audit_request(
        request,
        "corporate_basket_started",
        "seat_purchase",
        purchases[0].id,
        data={
            "group": str(group),
            "bundle": str(bundle.id) if bundle else None,
            "lines": len(purchases),
            "total": total,
        },
    )
    return {"purchase_id": str(group), "checkout_url": session["url"]}


# ------------------------------------------------------------------ webhook


def fulfil_basket(session: dict, meta: dict) -> None:
    from .fulfillment import fulfil_recorded_purchase

    group = meta.get("id")
    if not group:
        return
    from .pending import MAIL_LATER

    rows = list(SeatPurchase.objects.filter(checkout_group=group).order_by("created_at", "id"))
    for i, p in enumerate(rows):
        # people also listed in a later course of this payment are emailed once, by that
        # later course, with every course they were given
        later = {(e.get("email") or "").lower() for q in rows[i + 1 :] for e in (q.planned_employees or [])}
        token = MAIL_LATER.set(later)
        try:
            fulfil_recorded_purchase(session, {"id": str(p.id)})  # idempotent per purchase
        finally:
            MAIL_LATER.reset(token)


def close_basket(meta: dict, status: str) -> None:
    group = meta.get("id")
    if group:
        SeatPurchase.objects.filter(checkout_group=group, status=SeatPurchase.Status.PENDING).update(
            status=status, updated_at=timezone.now()
        )
