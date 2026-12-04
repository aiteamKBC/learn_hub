"""C1 coach add-on: the writes (see coaching_models.py for the data).

Rules (docs/milestones/C1-coaching-addon.md):
* An admin turns coaching on per course with a GBP price and a number of sessions.
* Bought with the course (B2C cart line), on its own later (CoachingOrder), or by a
  company for some of its seats (SeatPurchase.coached_seats / company CoachingOrder),
  then given to a person from the company's pool.
* The admin assigns (and may reassign) the coach. Only the admin opens slots.
* A plan works only while the learner still has access to the course; it ends with a
  refund, a seat release or a departure. Coaching bought on its own is never refunded.

Commerce and corporate sit above learning, so they are imported inside functions.
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import timedelta

from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from core.errors import ServiceError
from core.html import plain

from .coaching_models import CoachBooking, CoachingOffer, CoachingOrder, CoachingPlan, CoachMessage, CoachSlot
from .models import Enrollment

CANCEL_NOTICE = timedelta(hours=24)  # cancelling later than this still uses the session
MAX_SESSIONS = 50
MAX_PRICE_MINOR = 1_000_000  # £10,000


@contextmanager
def coach_scope():
    """A coach is not a member of the learner's company, so RLS hides the plan. Callers
    check ``plan.coach_id`` (or staff) themselves before reading inside this block."""
    from core.tenancy import tenant_context

    with tenant_context(staff=True):
        yield


# ---------------------------------------------------------------- offer (admin)
def offer_for(course_id) -> CoachingOffer | None:
    return CoachingOffer.objects.filter(course_id=course_id, is_active=True).first()


def require_offer(course_id) -> CoachingOffer:
    offer = offer_for(course_id)
    if offer is None:
        raise ServiceError("no_coaching", "Coaching is not available for this course.")
    return offer


def set_offer(*, course_id, price_minor: int, sessions_included: int, is_active: bool, by) -> CoachingOffer:
    from apps.catalog.models import Course

    if not Course.objects.filter(pk=course_id, deleted_at__isnull=True).exists():
        raise ServiceError("not_found", "Course not found.", status=404)
    if not 1 <= sessions_included <= MAX_SESSIONS:
        raise ServiceError("bad_sessions", f"Choose between 1 and {MAX_SESSIONS} sessions.")
    if not 1 <= price_minor <= MAX_PRICE_MINOR:
        raise ServiceError("bad_price", "Enter a price between £0.01 and £10,000.")
    offer, _ = CoachingOffer.objects.update_or_create(
        course_id=course_id,
        defaults={
            "price_minor": price_minor,
            "sessions_included": sessions_included,
            "is_active": is_active,
            "updated_by": by,
        },
    )
    return offer


# ---------------------------------------------------------------- access
def has_access(*, user_id, course_id, org_id) -> bool:
    """Does the learner still have the course (recorded enrolment or a live seat)?"""
    # read past RLS: a coach or a company admin checks a learner's access too
    with coach_scope():
        return _has_access(user_id=user_id, course_id=course_id, org_id=org_id)


def _has_access(*, user_id, course_id, org_id) -> bool:
    now = timezone.now()
    if (
        Enrollment.objects.filter(
            user_id=user_id,
            course_id=course_id,
            org_id=org_id,
            status__in=(Enrollment.Status.ACTIVE, Enrollment.Status.COMPLETED),
        )
        .filter(Q(access_expires_at__isnull=True) | Q(access_expires_at__gt=now))
        .exists()
    ):
        return True
    from apps.corporate.models import LiveAttendee, PersonalLiveSeat

    if org_id is None:
        return PersonalLiveSeat.objects.filter(
            user_id=user_id, course_id=course_id, status=PersonalLiveSeat.Status.ACTIVE
        ).exists()
    return LiveAttendee.objects.filter(
        user_id=user_id,
        cohort__course_id=course_id,
        cohort_company__org_id=org_id,
        status=LiveAttendee.Status.ACTIVE,
    ).exists()


def live_plan(*, user_id, course_id, org_id) -> CoachingPlan | None:
    return (
        CoachingPlan.objects.filter(user_id=user_id, course_id=course_id, org_id=org_id)
        .exclude(status=CoachingPlan.Status.ENDED)
        .first()
    )


def _usable(plan: CoachingPlan) -> CoachingPlan:
    """A plan is only used while the learner keeps the course. The explicit hooks
    (refund, seat release, departure) end it for good; this check blocks use in the
    meantime, so a path that forgot a hook still cannot leave coaching on."""
    if plan.status == CoachingPlan.Status.ENDED or not has_access(
        user_id=plan.user_id, course_id=plan.course_id, org_id=plan.org_id
    ):
        raise ServiceError("coaching_ended", "This coaching has ended.", status=403)
    return plan


def sessions_used(plan: CoachingPlan) -> int:
    """Booked, done, or cancelled too late: each uses a session."""
    with coach_scope():
        return plan.bookings.filter(counts=True).count()


# ---------------------------------------------------------------- plans
def _create_plan(*, user_id, course_id, org_id, sessions: int, source: str, by=None, **links) -> CoachingPlan:
    if live_plan(user_id=user_id, course_id=course_id, org_id=org_id):
        raise ServiceError("already_coached", "This person already has a coach for this course.")
    plan = CoachingPlan.objects.create(
        user_id=user_id,
        org_id=org_id,
        course_id=course_id,
        sessions_total=sessions,
        source=source,
        given_by=by,
        **links,
    )
    from apps.engagement.notify import notify_staff

    notify_staff(
        "coaching_awaiting_coach",
        {"course": _title(course_id)},
        url="/console/coaching",
        dedupe=f"coach-wait:{plan.id}",
    )
    return plan


def plan_from_order_item(item) -> CoachingPlan | None:
    """B2C: a paid order line that carried a coach. Called by commerce.fulfil_order."""
    if not item.coaching_minor and not item.coaching_sessions:
        return None
    existing = CoachingPlan.objects.filter(order_item=item).first()
    if existing:
        return existing
    return _create_plan(
        user_id=item.user_id,
        course_id=item.course_id,
        org_id=None,
        sessions=item.coaching_sessions,
        source=CoachingPlan.Source.ORDER_ITEM,
        order_item=item,
    )


def _title(course_id) -> str:
    from apps.catalog.models import Course

    return Course.objects.filter(pk=course_id).values_list("title", flat=True).first() or ""


@transaction.atomic
def assign_coach(*, plan_id, coach_id, by) -> CoachingPlan:
    """Admin: give the plan a coach, or move it to another one (history stays)."""
    from apps.identity.models import InstructorProfile, User

    plan = CoachingPlan.objects.select_for_update().filter(pk=plan_id).first()
    if plan is None:
        raise ServiceError("not_found", "Coaching not found.", status=404)
    _usable(plan)
    coach = User.objects.filter(pk=coach_id, is_active=True).first()
    approved = InstructorProfile.objects.filter(
        user_id=coach_id, status=InstructorProfile.Status.APPROVED
    ).exists()
    if coach is None or not (coach.is_staff or approved):
        raise ServiceError("bad_coach", "Choose an approved coach.")
    if coach.pk == plan.user_id:
        raise ServiceError("bad_coach", "A learner cannot coach themselves.")
    previous = plan.coach_id
    if previous == coach.pk:
        return plan
    plan.coach = coach
    plan.status = CoachingPlan.Status.ACTIVE
    plan.assigned_at = timezone.now()
    plan.save(update_fields=["coach", "status", "assigned_at", "updated_at"])
    if previous:  # a new coach: future sessions with the old one are cancelled, session given back
        for b in plan.bookings.filter(
            status=CoachBooking.Status.CONFIRMED, slot__starts_at__gt=timezone.now()
        ):
            _cancel_booking(b, counts=False)
    from apps.engagement.notify import notify

    title = _title(plan.course_id)
    notify([plan.user_id], "coaching_coach_assigned", {"course": title, "coach": coach.full_name or "Your coach"},
           url="/learn/coaching", dedupe=f"coach-assigned:{plan.id}:{coach.pk}")  # fmt: skip
    notify([coach.pk], "coaching_new_learner", {"course": title}, url="/coach",
           dedupe=f"coach-learner:{plan.id}:{coach.pk}")  # fmt: skip
    return plan


def _end(plan: CoachingPlan, reason: str) -> None:
    now = timezone.now()
    with coach_scope():
        for b in plan.bookings.filter(status=CoachBooking.Status.CONFIRMED, slot__starts_at__gt=now):
            _cancel_booking(b, counts=False)
        CoachingPlan.objects.filter(pk=plan.pk).exclude(status=CoachingPlan.Status.ENDED).update(
            status=CoachingPlan.Status.ENDED, ended_at=now, ended_reason=reason[:32], updated_at=now
        )
    plan.status, plan.ended_at, plan.ended_reason = CoachingPlan.Status.ENDED, now, reason[:32]


def end_for(*, user_id, course_id, org_id, reason: str) -> int:
    """The learner lost the course (refund, seat release, departure, live seat cancelled)."""
    plans = list(
        CoachingPlan.objects.filter(user_id=user_id, course_id=course_id, org_id=org_id).exclude(
            status=CoachingPlan.Status.ENDED
        )
    )
    for p in plans:
        _end(p, reason)
    return len(plans)


def end_without_access(*, user_id, org_id, reason: str) -> int:
    """After a seat release, departure or live-seat cancel: end every plan of this learner
    (in this company, or personal when org_id is None) whose course they no longer have."""
    ended = 0
    with coach_scope():
        plans = list(
            CoachingPlan.objects.filter(user_id=user_id, org_id=org_id).exclude(
                status=CoachingPlan.Status.ENDED
            )
        )
    for p in plans:
        if not has_access(user_id=p.user_id, course_id=p.course_id, org_id=p.org_id):
            _end(p, reason)
            ended += 1
    return ended


def end_for_order_item(item, reason: str = "refunded") -> None:
    for p in CoachingPlan.objects.filter(order_item=item).exclude(status=CoachingPlan.Status.ENDED):
        _end(p, reason)


# ---------------------------------------------------------------- company pool
def pool(*, org_id, course_id) -> dict:
    """Coached places a company has paid for on a course, and how many are given out.
    A place given to someone who later left comes back if no session was used."""
    from apps.corporate.models import SeatPurchase

    paid_seats = (
        SeatPurchase.objects.filter(
            org_id=org_id,
            offering__course_id=course_id,
            status__in=(SeatPurchase.Status.PAID, SeatPurchase.Status.PARTIAL),
        ).aggregate(n=Sum("coached_seats"))["n"]
        or 0
    )
    bought = (
        CoachingOrder.objects.filter(
            org_id=org_id, course_id=course_id, status=CoachingOrder.Status.PAID
        ).aggregate(n=Sum("quantity"))["n"]
        or 0
    )
    given = 0
    for p in CoachingPlan.objects.filter(
        org_id=org_id, course_id=course_id, source=CoachingPlan.Source.COMPANY_POOL
    ).only("id", "status"):
        if p.status != CoachingPlan.Status.ENDED or p.bookings.filter(counts=True).exists():
            given += 1
    total = paid_seats + bought
    return {"total": total, "given": given, "left": max(0, total - given)}


def _pool_sessions(*, org_id, course_id) -> int:
    """Sessions per place: what was paid for (latest purchase), else the current offer."""
    from apps.corporate.models import SeatPurchase

    last = (
        SeatPurchase.objects.filter(org_id=org_id, offering__course_id=course_id, coached_seats__gt=0)
        .order_by("-id")
        .values_list("coaching_sessions", flat=True)
        .first()
    )
    order = (
        CoachingOrder.objects.filter(org_id=org_id, course_id=course_id, status=CoachingOrder.Status.PAID)
        .order_by("-id")
        .values_list("sessions_included", flat=True)
        .first()
    )
    found = [s for s in (last, order) if s]
    if found:
        return max(found)
    return require_offer(course_id).sessions_included


@transaction.atomic
def give_from_pool(*, org_id, course_id, user_id, by) -> CoachingPlan:
    """Company admin: give one coached place to an employee who has the course."""
    from apps.corporate.models import SeatPurchase

    # serialise givers of the same company and course on the purchase rows
    list(SeatPurchase.objects.select_for_update().filter(org_id=org_id, offering__course_id=course_id))
    if pool(org_id=org_id, course_id=course_id)["left"] < 1:
        raise ServiceError("no_coached_places", "No coached places left. Buy more first.")
    if not has_access(user_id=user_id, course_id=course_id, org_id=org_id):
        raise ServiceError("no_access", "This person does not have the course yet.")
    return _create_plan(
        user_id=user_id,
        course_id=course_id,
        org_id=org_id,
        sessions=_pool_sessions(org_id=org_id, course_id=course_id),
        source=CoachingPlan.Source.COMPANY_POOL,
        by=by,
    )


# ---------------------------------------------------------------- coaching bought on its own
@transaction.atomic
def start_coaching_order(*, user, course_id, org_id=None, quantity: int = 1) -> dict:
    """Pay for coaching after the course started. Personal: for the buyer, who must have
    the course. Company: ``quantity`` places for the pool. Returns {"order", "checkout_url"}."""
    from django.conf import settings

    from apps.commerce import gateway

    offer = require_offer(course_id)
    if org_id is None:
        quantity = 1
        if not has_access(user_id=user.id, course_id=course_id, org_id=None):
            raise ServiceError("no_access", "Buy the course first.")
        if live_plan(user_id=user.id, course_id=course_id, org_id=None):
            raise ServiceError("already_coached", "You already have a coach for this course.")
        back = f"{settings.FRONTEND_URL}/learn/coaching"
    else:
        if not 1 <= quantity <= 500:
            raise ServiceError("bad_quantity", "Choose between 1 and 500 places.")
        back = f"{settings.FRONTEND_URL}/business/seats"
    total = offer.price_minor * quantity
    order = CoachingOrder.objects.create(
        user=user,
        org_id=org_id,
        course_id=course_id,
        quantity=quantity,
        unit_minor=offer.price_minor,
        total_minor=total,
        sessions_included=offer.sessions_included,
    )
    session = gateway.create_checkout_session(
        mode="payment",
        line_items=[
            {
                "quantity": quantity,
                "price_data": {
                    "currency": "gbp",
                    "unit_amount": offer.price_minor,
                    "product_data": {"name": f"Coaching: {_title(course_id)}"[:250]},
                },
            }
        ],
        metadata={"kind": "coaching_addon", "id": str(order.id)},
        customer_email=user.email,
        success_url=f"{back}?coaching=paid",
        cancel_url=back,
        idempotency_key=f"coaching-{order.id}",
    )
    CoachingOrder.objects.filter(pk=order.pk).update(stripe_session_id=session["id"])
    return {"order": order, "checkout_url": session["url"]}


@transaction.atomic
def fulfil_coaching_order(
    *, order_id, payment_intent: str = "", amount_minor=None, currency: str = ""
) -> None:
    """Webhook (kind=coaching_addon). Safe to call twice; a wrong amount is refused."""
    from core.tenancy import tenant_context

    with tenant_context(staff=True):
        order = CoachingOrder.objects.select_for_update().filter(pk=order_id).first()
        if order is None or order.status == CoachingOrder.Status.PAID:
            return
        if amount_minor != order.total_minor or currency.upper() != "GBP":
            raise ServiceError("amount_mismatch", "Paid amount does not match the coaching order.")
        order.status, order.paid_at, order.payment_intent = (
            CoachingOrder.Status.PAID,
            timezone.now(),
            payment_intent,
        )
        order.save(update_fields=["status", "paid_at", "payment_intent", "updated_at"])
        if order.org_id is None:
            _create_plan(
                user_id=order.user_id,
                course_id=order.course_id,
                org_id=None,
                sessions=order.sessions_included,
                source=CoachingPlan.Source.COACHING_ORDER,
                coaching_order=order,
            )


def coaching_line(course_id, quantity: int, title: str) -> tuple[dict, int, int]:
    """A Stripe line for ``quantity`` coached places on a course, bought together with
    the course itself (live booking). Returns (line, unit_minor, sessions)."""
    offer = require_offer(course_id)
    line = {
        "quantity": quantity,
        "price_data": {
            "currency": "gbp",
            "unit_amount": offer.price_minor,
            "product_data": {"name": f"Coaching: {title}"[:250]},
        },
    }
    return line, offer.price_minor, offer.sessions_included


def start_bundled_order(*, user, course_id) -> CoachingOrder:
    """B2C live: a personal coach paid in the same checkout as the live place. The
    learner has no access yet, so this skips the access check; the plan starts when the
    live place is paid (``fulfil_bundled_order``)."""
    offer = require_offer(course_id)
    if live_plan(user_id=user.id, course_id=course_id, org_id=None):
        raise ServiceError("already_coached", "You already have a coach for this course.")
    return CoachingOrder.objects.create(
        user=user,
        org_id=None,
        course_id=course_id,
        quantity=1,
        unit_minor=offer.price_minor,
        total_minor=offer.price_minor,
        sessions_included=offer.sessions_included,
    )


def fulfil_bundled_order(*, order_id, payment_intent: str = "") -> None:
    """The live place it came with was paid: mark the coaching paid and queue the plan
    for the admin to assign a coach. Safe to call twice."""
    from core.tenancy import tenant_context

    with transaction.atomic(), tenant_context(staff=True):
        order = CoachingOrder.objects.select_for_update().filter(pk=order_id).first()
        if order is None or order.status != CoachingOrder.Status.PENDING:
            return
        order.status, order.paid_at, order.payment_intent = (
            CoachingOrder.Status.PAID,
            timezone.now(),
            payment_intent,
        )
        order.save(update_fields=["status", "paid_at", "payment_intent", "updated_at"])
        if not live_plan(user_id=order.user_id, course_id=order.course_id, org_id=None):
            _create_plan(
                user_id=order.user_id,
                course_id=order.course_id,
                org_id=None,
                sessions=order.sessions_included,
                source=CoachingPlan.Source.COACHING_ORDER,
                coaching_order=order,
            )


def expire_coaching_order(order_id) -> None:
    from core.tenancy import tenant_context

    with tenant_context(staff=True):
        CoachingOrder.objects.filter(pk=order_id, status=CoachingOrder.Status.PENDING).update(
            status=CoachingOrder.Status.EXPIRED, updated_at=timezone.now()
        )


# ---------------------------------------------------------------- slots (admin) and bookings
def create_slot(*, coach_id, starts_at, ends_at, join_url: str, by) -> CoachSlot:
    from apps.identity.models import InstructorProfile, User

    if not (
        User.objects.filter(pk=coach_id, is_active=True, is_staff=True).exists()
        or InstructorProfile.objects.filter(
            user_id=coach_id, status=InstructorProfile.Status.APPROVED
        ).exists()
    ):
        raise ServiceError("bad_coach", "Choose an approved coach.")
    if ends_at <= starts_at or ends_at - starts_at > timedelta(hours=4):
        raise ServiceError("bad_time", "A session lasts between a few minutes and 4 hours.")
    if starts_at <= timezone.now():
        raise ServiceError("bad_time", "Choose a time in the future.")
    if CoachSlot.objects.filter(
        coach_id=coach_id, cancelled_at__isnull=True, starts_at__lt=ends_at, ends_at__gt=starts_at
    ).exists():
        raise ServiceError("slot_overlap", "This coach already has a slot at that time.")
    return CoachSlot.objects.create(
        coach_id=coach_id, starts_at=starts_at, ends_at=ends_at, join_url=join_url, created_by=by
    )


@transaction.atomic
def cancel_slot(*, slot_id) -> None:
    slot = CoachSlot.objects.select_for_update().filter(pk=slot_id, cancelled_at__isnull=True).first()
    if slot is None:
        raise ServiceError("not_found", "Slot not found.", status=404)
    slot.cancelled_at = timezone.now()
    slot.save(update_fields=["cancelled_at", "updated_at"])
    with coach_scope():
        for b in slot.bookings.filter(status=CoachBooking.Status.CONFIRMED):
            _cancel_booking(b, counts=False)
            from apps.engagement.notify import notify

            notify([b.user_id], "coaching_session_cancelled", {"when": _when(slot)}, url="/learn/coaching",
                   dedupe=f"coach-slot-cancel:{b.id}")  # fmt: skip


def _when(slot: CoachSlot) -> str:
    return timezone.localtime(slot.starts_at).strftime("%a %d %b, %H:%M")


def learner_plan(*, user, plan_id) -> CoachingPlan:
    plan = CoachingPlan.objects.filter(pk=plan_id, user_id=user.id).select_related("coach", "course").first()
    if plan is None:
        raise ServiceError("not_found", "Coaching not found.", status=404)
    return plan


def remaining(plan: CoachingPlan) -> int:
    return max(0, plan.sessions_total - sessions_used(plan))


def open_slots(plan: CoachingPlan):
    if plan.coach_id is None or plan.status != CoachingPlan.Status.ACTIVE:
        return CoachSlot.objects.none()
    return (
        CoachSlot.objects.filter(
            coach_id=plan.coach_id, cancelled_at__isnull=True, starts_at__gt=timezone.now()
        )
        .exclude(bookings__status__in=[CoachBooking.Status.CONFIRMED, CoachBooking.Status.COMPLETED])
        .order_by("starts_at")[:60]
    )


@transaction.atomic
def book(*, user, plan_id, slot_id) -> CoachBooking:
    plan = learner_plan(user=user, plan_id=plan_id)
    plan = CoachingPlan.objects.select_for_update().get(pk=plan.pk)
    _usable(plan)
    if plan.coach_id is None:
        raise ServiceError("no_coach_yet", "Your coach has not been assigned yet.")
    if remaining(plan) < 1:
        raise ServiceError("no_sessions_left", "You have used all your sessions.")
    slot = (
        CoachSlot.objects.select_for_update()
        .filter(pk=slot_id, coach_id=plan.coach_id, cancelled_at__isnull=True)
        .first()
    )
    if slot is None or slot.starts_at <= timezone.now():
        raise ServiceError("slot_gone", "This time is no longer available.")
    with coach_scope():  # another learner's booking of the same slot is hidden by RLS
        if slot.bookings.filter(
            status__in=[CoachBooking.Status.CONFIRMED, CoachBooking.Status.COMPLETED]
        ).exists():
            raise ServiceError("slot_gone", "This time is no longer available.")
    booking = CoachBooking.objects.create(plan=plan, slot=slot, user_id=plan.user_id, org_id=plan.org_id)
    from apps.engagement.notify import notify

    notify([plan.coach_id], "coaching_session_booked", {"when": _when(slot)}, url="/coach",
           dedupe=f"coach-booked:{booking.id}")  # fmt: skip
    return booking


def _cancel_booking(b: CoachBooking, *, counts: bool) -> None:
    now = timezone.now()
    CoachBooking.objects.filter(pk=b.pk).update(
        status=CoachBooking.Status.CANCELLED, cancelled_at=now, counts=counts, updated_at=now
    )


@transaction.atomic
def cancel_booking(*, user, booking_id) -> None:
    """Learner cancel. More than 24h before: the session is given back. Later: it is used."""
    b = (
        CoachBooking.objects.select_for_update()
        .filter(pk=booking_id, user_id=user.id, status=CoachBooking.Status.CONFIRMED)
        .select_related("slot", "plan")
        .first()
    )
    if b is None:
        raise ServiceError("not_found", "Booking not found.", status=404)
    if b.slot.starts_at <= timezone.now():
        raise ServiceError("too_late", "This session has already started.")
    late = b.slot.starts_at - timezone.now() < CANCEL_NOTICE
    _cancel_booking(b, counts=late)
    from apps.engagement.notify import notify

    if b.plan.coach_id:
        notify([b.plan.coach_id], "coaching_session_cancelled", {"when": _when(b.slot)}, url="/coach",
               dedupe=f"coach-cancel:{b.id}")  # fmt: skip


# ---------------------------------------------------------------- coach side
def coach_plan(*, coach, plan_id) -> CoachingPlan:
    with coach_scope():
        plan = CoachingPlan.objects.filter(pk=plan_id).select_related("user", "course").first()
    if plan is None or (plan.coach_id != coach.id and not coach.is_staff):
        raise ServiceError("not_found", "Learner not found.", status=404)
    return plan


@transaction.atomic
def mark_done(*, coach, booking_id) -> None:
    with coach_scope():
        b = (
            CoachBooking.objects.select_for_update()
            .filter(pk=booking_id)
            .select_related("plan", "slot")
            .first()
        )
        if b is None or b.plan.coach_id != coach.id:
            raise ServiceError("not_found", "Booking not found.", status=404)
        if b.status != CoachBooking.Status.CONFIRMED or b.slot.starts_at > timezone.now():
            raise ServiceError("not_yet", "Mark a session done once it has started.")
        CoachBooking.objects.filter(pk=b.pk).update(
            status=CoachBooking.Status.COMPLETED, updated_at=timezone.now()
        )


# ---------------------------------------------------------------- messages
def _participant(plan: CoachingPlan, user) -> bool:
    return user.id in (plan.user_id, plan.coach_id) or user.is_staff


def thread(*, plan: CoachingPlan, user):
    if not _participant(plan, user):
        raise ServiceError("not_found", "Coaching not found.", status=404)
    with coach_scope():
        return list(plan.messages.select_related("author").order_by("-id")[:200])[::-1]


@transaction.atomic
def send_message(*, plan: CoachingPlan, user, body: str) -> CoachMessage:
    if user.id not in (plan.user_id, plan.coach_id):
        raise ServiceError("not_found", "Coaching not found.", status=404)
    _usable(plan)
    text = plain(body or "").strip()
    if not text:
        raise ServiceError("empty", "Write a message first.")
    if len(text) > 4000:
        raise ServiceError("too_long", "Keep messages under 4,000 characters.")
    if plan.coach_id is None:
        raise ServiceError("no_coach_yet", "Your coach has not been assigned yet.")
    with coach_scope():
        msg = CoachMessage.objects.create(
            plan=plan, author=user, body=text, user_id=plan.user_id, org_id=plan.org_id
        )
    from apps.engagement.notify import notify

    to_coach = user.id == plan.user_id
    notify(
        [plan.coach_id if to_coach else plan.user_id],
        "coaching_new_message",
        {"name": user.full_name or "Someone"},
        url="/coach" if to_coach else "/learn/coaching",
    )
    return msg
