"""B2C live seats: an individual books a place in a live intake.

* The course page lists the intakes they can join: upcoming ones, and running ones that
  have not reached their middle (late_join).
* Same plan as companies (LiveCourseTerms): a deposit covering the first months, then
  instalments counted from the intake start. Joining late pays the deposit plus every
  instalment already due in one checkout; the rest fall due on their dates.
* Paid: the seat is active. Sessions after the paid months show without a join link until
  the next instalment is paid. Sessions held before they joined are caught up on through
  the recorded lessons linked to them (late_join).

Every write runs as staff: the learner may only read their own rows (RLS).
"""

from __future__ import annotations

from datetime import datetime, time

from django.conf import settings
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.commerce import gateway
from apps.platform.services import audit_request
from core.errors import ServiceError
from core.tenancy import tenant_context

from .late_join import HELD, catch_up_for, ensure_catch_up, is_joinable, joins_close_on
from .models import (
    CohortCompany,
    LiveCohort,
    LiveCourseTerms,
    PersonalLiveInstalment,
    PersonalLiveSeat,
    Session,
)

PENDING_FOR = 60 * 60 * 24  # an unpaid booking holds no place; Stripe expires it


def _start(cohort: LiveCohort) -> datetime:
    return timezone.make_aware(datetime.combine(cohort.scheduled_start, time.min))


def _months(when: datetime, months: int) -> datetime:
    from .programme import add_months

    return add_months(when, months)


def _snapshot(t: LiveCourseTerms) -> dict:
    from .live_booking import terms_snapshot

    return terms_snapshot(t)


def _schedule(terms: dict, start: datetime) -> list[dict]:
    """The instalments after the deposit: amount, months covered and due date."""
    out, covered = [], int(terms.get("deposit_months") or 0)
    for n, part in enumerate(terms.get("instalments") or [], start=1):
        out.append({"sequence": n, "amount_minor": int(part["amount_minor"]),
                    "covers_months": int(part["months"]), "due_at": _months(start, covered)})  # fmt: skip
        covered += int(part["months"])
    return out


def places_taken(cohort: LiveCohort) -> int:
    companies = (
        CohortCompany.objects.filter(cohort=cohort)
        .exclude(status__in=["cancelled", "withdrawn"])
        .aggregate(n=Sum("approved_seats"))["n"]
        or 0
    )
    people = PersonalLiveSeat.objects.filter(cohort=cohort, status=PersonalLiveSeat.Status.ACTIVE).count()
    return companies + people


# ------------------------------------------------------------------ course page


def intakes_for(course, user=None) -> dict:
    """What an individual sees on a live course page: the plan and the intakes open now."""
    terms = LiveCourseTerms.objects.filter(course=course).first()
    if terms is None:
        return {"available": False, "plan": None, "intakes": [], "my_seat_cohort_id": None}
    today = timezone.localdate()
    now = timezone.now()
    with tenant_context(staff=True):  # intakes are platform rows
        cohorts = [
            c
            for c in LiveCohort.objects.filter(
                course=course, private_org__isnull=True, scheduled_start__isnull=False
            ).order_by("scheduled_start")
            if is_joinable(c, today)
        ]
        mine = (
            PersonalLiveSeat.objects.filter(user=user, course=course, status=PersonalLiveSeat.Status.ACTIVE)
            .values_list("cohort_id", flat=True)
            .first()
            if user is not None and user.is_authenticated
            else None
        )
        snap = _snapshot(terms)
        intakes = []
        for c in cohorts:
            start = _start(c)
            due_now = sum(p["amount_minor"] for p in _schedule(snap, start) if p["due_at"] <= now)
            held = Session.objects.filter(cohort=c, scheduled_at__lt=now).exclude(status__in=HELD).count()
            intakes.append({
                "id": c.id,
                "title": c.title or c.intake or "",
                "starts_on": c.scheduled_start,
                "ends_on": c.scheduled_end,
                "running": c.scheduled_start <= today,
                "joins_close_on": joins_close_on(c),
                "sessions_held": held,
                "places_left": max(0, c.max_learners - places_taken(c)),
                "pay_now_minor": snap["deposit_minor"] + due_now,
                "delivery_mode": c.delivery_mode,
            })  # fmt: skip
    return {
        "available": True,
        "plan": {
            k: snap[k]
            for k in (
                "programme_months",
                "deposit_months",
                "deposit_minor",
                "instalments",
                "seat_price_minor",
            )
        },
        "intakes": intakes,
        "my_seat_cohort_id": mine,
    }


# ------------------------------------------------------------------ booking


def book(request, cohort_id, with_coaching: bool = False) -> dict:
    user = request.user
    if with_coaching:  # refuse before a place is held if this course has no coaching
        from apps.learning.coaching import live_plan, require_offer

        with tenant_context(staff=True):
            course_id = LiveCohort.objects.filter(pk=cohort_id).values_list("course_id", flat=True).first()
        if course_id:
            require_offer(course_id)
            if live_plan(user_id=user.id, course_id=course_id, org_id=None):
                raise ServiceError("already_coached", "You already have a coach for this course.")
    with transaction.atomic(), tenant_context(staff=True):
        cohort = LiveCohort.objects.select_for_update().filter(pk=cohort_id, private_org__isnull=True).first()
        if cohort is None or cohort.scheduled_start is None:
            raise ServiceError("not_found", "Intake not found.", status=404)
        if not is_joinable(cohort):
            raise ServiceError(
                "closed", "This intake is past its halfway point. Pick a later one.", status=400
            )
        terms = LiveCourseTerms.objects.filter(course_id=cohort.course_id).first()
        if terms is None:
            raise ServiceError("not_bookable", "Booking is not open for this course yet.", status=400)
        if PersonalLiveSeat.objects.filter(
            user=user, cohort=cohort, status=PersonalLiveSeat.Status.ACTIVE
        ).exists():
            raise ServiceError("already_booked", "You already have a place in this intake.", status=409)
        if places_taken(cohort) >= cohort.max_learners:
            raise ServiceError("full", "This intake is full. Pick another one.", status=409)
        snap = _snapshot(terms)
        now = timezone.now()
        due = [p for p in _schedule(snap, _start(cohort)) if p["due_at"] <= now]
        first = snap["deposit_minor"] + sum(p["amount_minor"] for p in due)
        seat = PersonalLiveSeat.objects.create(
            user=user, cohort=cohort, course_id=cohort.course_id, terms=snap, first_payment_minor=first
        )
    title = cohort.course.title
    lines = [{"price_data": {"currency": "gbp", "unit_amount": snap["deposit_minor"],
                             "product_data": {"name": f"{title}: live place deposit (first {snap['deposit_months']} months)"}},
              "quantity": 1}]  # fmt: skip
    for p in due:
        lines.append({"price_data": {"currency": "gbp", "unit_amount": p["amount_minor"],
                                     "product_data": {"name": f"{title}: instalment {p['sequence']} (already due)"}},
                      "quantity": 1})  # fmt: skip
    meta = {"kind": "personal_live_deposit", "id": str(seat.id), "user_id": str(user.id)}
    if with_coaching:  # C1: a personal coach in the same checkout; the admin assigns one
        from apps.learning.coaching import coaching_line, start_bundled_order

        line, _unit, _sessions = coaching_line(cohort.course_id, 1, title)
        lines.append(line)
        meta["coaching_order_id"] = str(start_bundled_order(user=user, course_id=cohort.course_id).id)
    session = gateway.create_checkout_session(
        mode="payment",
        line_items=lines,
        metadata=meta,
        customer_email=user.email,
        customer="",
        success_url=f"{settings.FRONTEND_URL}/learn/live?booked=1",
        cancel_url=f"{settings.FRONTEND_URL}/courses/{cohort.course.slug}",
        idempotency_key=f"personal_live_deposit_{seat.id}",
    )
    with tenant_context(staff=True):
        PersonalLiveSeat.objects.filter(pk=seat.pk).update(
            stripe_session_id=session["id"], updated_at=timezone.now()
        )
    audit_request(request, "personal_live_booking_started", "personal_live_seat", seat.id,
                  data={"cohort_id": str(cohort.id), "first_payment": first})  # fmt: skip
    return {"seat_id": str(seat.id), "checkout_url": session["url"]}


@transaction.atomic
def fulfil_deposit(session: dict, meta: dict) -> None:
    """Stripe confirmed the first payment (idempotent)."""
    with tenant_context(staff=True):
        seat = PersonalLiveSeat.objects.select_for_update().filter(pk=meta.get("id")).first()
        if seat is None or seat.status != PersonalLiveSeat.Status.PENDING_PAYMENT:
            return
        now = timezone.now()
        seat.status = PersonalLiveSeat.Status.ACTIVE
        seat.paid_at = now
        seat.payment_intent = session.get("payment_intent") or ""
        seat.save(update_fields=["status", "paid_at", "payment_intent", "updated_at"])
        for p in _schedule(seat.terms, _start(seat.cohort)):
            already_due = p["due_at"] <= seat.created_at  # paid in this checkout
            PersonalLiveInstalment.objects.get_or_create(
                seat=seat, sequence=p["sequence"],
                defaults={"user_id": seat.user_id, "amount_minor": p["amount_minor"], "due_at": p["due_at"],
                          "covers_months": p["covers_months"],
                          "status": "paid" if already_due else "pending", "paid_at": now if already_due else None},
            )  # fmt: skip
        ensure_catch_up(seat)  # joined a running intake: open the recorded lessons missed
    if meta.get("coaching_order_id"):
        from apps.learning.coaching import fulfil_bundled_order

        fulfil_bundled_order(order_id=meta["coaching_order_id"], payment_intent=seat.payment_intent)
        from apps.engagement.notify import notify

        notify([seat.user_id], "personal_live_booked", {"course": seat.cohort.course.title},
               url="/learn/live", dedupe=f"personal-live-booked-{seat.id}")  # fmt: skip


def close_deposit(meta: dict) -> None:
    """Checkout expired or failed: the booking is dropped (it never held a place)."""
    with tenant_context(staff=True):
        PersonalLiveSeat.objects.filter(
            pk=meta.get("id"), status=PersonalLiveSeat.Status.PENDING_PAYMENT
        ).update(status=PersonalLiveSeat.Status.CANCELLED, updated_at=timezone.now())
    if meta.get("coaching_order_id"):
        from apps.learning.coaching import expire_coaching_order

        expire_coaching_order(meta["coaching_order_id"])


# ------------------------------------------------------------------ instalments


def paid_until(seat: PersonalLiveSeat, instalments) -> datetime | None:
    """End of the months paid so far (None: everything is paid)."""
    months = int(seat.terms.get("deposit_months") or 0)
    for i in sorted(instalments, key=lambda r: r.sequence):
        if i.status != PersonalLiveInstalment.Status.PAID:
            return _months(_start(seat.cohort), months)
        months += i.covers_months
    return None


def pay_instalment(request, instalment_id) -> dict:
    with tenant_context(staff=True):
        inst = (
            PersonalLiveInstalment.objects.select_related("seat__cohort__course")
            .filter(pk=instalment_id, user=request.user)
            .first()
        )
        if inst is None:
            raise ServiceError("not_found", "Payment not found.", status=404)
        if inst.status == PersonalLiveInstalment.Status.PAID:
            raise ServiceError("already_paid", "This payment is already made.", status=409)
        first_open = (
            PersonalLiveInstalment.objects.filter(
                seat=inst.seat, status=PersonalLiveInstalment.Status.PENDING
            )
            .order_by("sequence")
            .first()
        )
        if first_open.pk != inst.pk:
            raise ServiceError("pay_in_order", "Pay the earlier instalment first.", status=400)
    course = inst.seat.cohort.course
    session = gateway.create_checkout_session(
        mode="payment",
        line_items=[
            {
                "price_data": {
                    "currency": "gbp",
                    "unit_amount": inst.amount_minor,
                    "product_data": {"name": f"{course.title}: instalment {inst.sequence}"},
                },
                "quantity": 1,
            }
        ],  # fmt: skip
        metadata={"kind": "personal_live_instalment", "id": str(inst.id), "user_id": str(request.user.id)},
        customer_email=request.user.email,
        customer="",
        success_url=f"{settings.FRONTEND_URL}/learn/live?paid=1",
        cancel_url=f"{settings.FRONTEND_URL}/learn/live",
        idempotency_key=f"personal_live_instalment_{inst.id}_{int(timezone.now().timestamp()) // 3600}",
    )
    with tenant_context(staff=True):
        PersonalLiveInstalment.objects.filter(pk=inst.pk).update(
            stripe_session_id=session["id"], updated_at=timezone.now()
        )
    return {"checkout_url": session["url"]}


@transaction.atomic
def instalment_paid(session: dict, meta: dict) -> None:
    with tenant_context(staff=True):
        PersonalLiveInstalment.objects.filter(
            pk=meta.get("id"), status=PersonalLiveInstalment.Status.PENDING
        ).update(status=PersonalLiveInstalment.Status.PAID, paid_at=timezone.now(), updated_at=timezone.now())


# ------------------------------------------------------------------ the learner's page


def my_seats(user, now=None) -> list[dict]:
    from .attendees import join_url, visible_sessions

    now = now or timezone.now()
    with tenant_context(staff=True):
        seats = list(
            PersonalLiveSeat.objects.filter(user=user, status=PersonalLiveSeat.Status.ACTIVE)
            .exclude(cohort__status=LiveCohort.Status.CANCELLED)
            .select_related("cohort__course")
            .prefetch_related("instalments")
            .order_by("-paid_at")[:50]
        )
        out = []
        for seat in seats:
            sessions = list(
                Session.objects.filter(cohort=seat.cohort)
                .exclude(status=Session.Status.CANCELLED)
                .order_by("sequence")
            )
            insts = list(seat.instalments.all())
            until = paid_until(seat, insts)
            visible = visible_sessions(sessions, full=False, now=now)
            out.append({
                "seat_id": seat.id,
                "cohort_id": seat.cohort_id,
                "course_title": seat.cohort.course.title,
                "course_slug": seat.cohort.course.slug,
                "delivery_mode": seat.cohort.delivery_mode,
                "starts_on": seat.cohort.scheduled_start,
                "ends_on": seat.cohort.scheduled_end,
                "paid_until": until,
                "sessions": [
                    {"sequence": s.sequence, "title": s.title or f"Session {s.sequence}",
                     "scheduled_at": s.scheduled_at.isoformat(), "duration_min": s.duration_min,
                     "delivery_mode": s.delivery_mode, "location": s.location, "status": s.status,
                     "join_url": None if until and s.scheduled_at >= until else join_url(s, now),
                     "locked": bool(until and s.scheduled_at >= until)}
                    for s in visible
                ],
                "more_sessions_hidden": len(visible) < len(sessions),
                "instalments": [
                    {"id": i.id, "sequence": i.sequence, "amount_minor": i.amount_minor, "due_at": i.due_at,
                     "covers_months": i.covers_months, "status": i.status, "paid_at": i.paid_at}
                    for i in sorted(insts, key=lambda r: r.sequence)
                ],
                "catch_up": [{**c, "scheduled_at": c["scheduled_at"].isoformat()} for c in catch_up_for(seat)],
            })  # fmt: skip
    return out
