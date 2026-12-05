"""C1 coach add-on: reads, shaped for the API schemas in coaching_schemas.py."""

from __future__ import annotations

from django.utils import timezone

from . import coaching
from .coaching_models import CoachBooking, CoachingPlan, CoachSlot
from .models import Enrollment

LIST_CAP = 200


def _course(c) -> dict:
    return {"id": c.id, "title": c.title, "slug": c.slug}


def person(u) -> dict | None:
    if u is None:
        return None
    return {"id": u.id, "name": u.full_name or "Coach", "photo_url": u.avatar_url or ""}


def _company_names(org_ids) -> dict:
    from apps.org.models import Organization
    from core.tenancy import tenant_context

    ids = {i for i in org_ids if i}
    if not ids:
        return {}
    with tenant_context(staff=True):
        return dict(Organization.objects.filter(pk__in=ids).values_list("id", "name"))


def _bookings(plan: CoachingPlan, *, learner: bool) -> tuple[list, list]:
    now = timezone.now()
    with coaching.coach_scope():
        rows = list(plan.bookings.select_related("slot").order_by("slot__starts_at")[:LIST_CAP])
    upcoming, past = [], []
    for b in rows:
        s = b.slot
        live = b.status == CoachBooking.Status.CONFIRMED and s.ends_at > now
        item = {
            "id": b.id,
            "starts_at": s.starts_at,
            "ends_at": s.ends_at,
            "status": b.status,
            "join_url": s.join_url if live else "",
            "can_cancel": learner and live and s.starts_at > now,
            "late_cancel": learner and live and s.starts_at - now < coaching.CANCEL_NOTICE,
        }
        (upcoming if live else past).append(item)
    return upcoming, past[::-1]


def plan_summary(p: CoachingPlan, companies: dict | None = None) -> dict:
    return {
        "id": p.id,
        "course": _course(p.course),
        "coach": person(p.coach),
        "status": p.status,
        "sessions_total": p.sessions_total,
        "sessions_left": coaching.remaining(p),
        "company": (companies or {}).get(p.org_id, ""),
    }


def my_plans(user) -> list[dict]:
    rows = list(
        CoachingPlan.objects.filter(user_id=user.id)
        .select_related("course", "coach")
        .order_by("-id")[:LIST_CAP]
    )
    names = _company_names(p.org_id for p in rows)
    return [plan_summary(p, names) for p in rows]


def plan_detail(p: CoachingPlan) -> dict:
    upcoming, past = _bookings(p, learner=True)
    slots = [{"id": s.id, "starts_at": s.starts_at, "ends_at": s.ends_at} for s in coaching.open_slots(p)]
    if coaching.remaining(p) < 1:
        slots = []
    return {
        **plan_summary(p, _company_names([p.org_id])),
        "upcoming": upcoming,
        "past": past,
        "open_slots": slots,
    }


def thread(plan: CoachingPlan, user) -> list[dict]:
    return [
        {
            "id": m.id,
            "author": person(m.author),
            "mine": m.author_id == user.id,
            "body": m.body,
            "created_at": m.created_at,
        }
        for m in coaching.thread(plan=plan, user=user)
    ]


def offer_for_course(user, course_id) -> dict:
    offer = coaching.offer_for(course_id)
    if offer is None:
        return {"available": False}
    plan = coaching.live_plan(user_id=user.id, course_id=course_id, org_id=None)
    has = coaching.has_access(user_id=user.id, course_id=course_id, org_id=None)
    return {
        "available": True,
        "price_gbp_minor": offer.price_minor,
        "sessions": offer.sessions_included,
        "plan_id": plan.id if plan else None,
        "can_buy": has and plan is None,
    }


# ---------------------------------------------------------------- coach side
def _learner_row(p: CoachingPlan, enrol: dict, next_at: dict) -> dict:
    e = enrol.get((p.user_id, p.course_id, p.org_id))
    return {
        "plan_id": p.id,
        "learner": person(p.user),
        "learner_linkedin_url": p.user.linkedin_url,
        "course": _course(p.course),
        "status": p.status,
        "progress_pct": float(e["progress_pct"]) if e else 0.0,
        "last_active_at": e["last_accessed_at"] if e else None,
        "sessions_used": coaching.sessions_used(p),
        "sessions_total": p.sessions_total,
        "next_session_at": next_at.get(p.id),
    }


def _progress(plans) -> dict:
    users = {p.user_id for p in plans}
    courses = {p.course_id for p in plans}
    if not users:
        return {}
    rows = Enrollment.objects.filter(user_id__in=users, course_id__in=courses).exclude(status="superseded")
    return {
        (r["user_id"], r["course_id"], r["org_id"]): r
        for r in rows.values("user_id", "course_id", "org_id", "progress_pct", "last_accessed_at")
    }


def _next_sessions(plans) -> dict:
    now = timezone.now()
    out = {}
    for b in (
        CoachBooking.objects.filter(
            plan__in=plans, status=CoachBooking.Status.CONFIRMED, slot__starts_at__gt=now
        )
        .order_by("slot__starts_at")
        .values("plan_id", "slot__starts_at")
    ):
        out.setdefault(b["plan_id"], b["slot__starts_at"])
    return out


def coach_learners(coach) -> dict:
    """Only the coach's own learners (checked by coach_id), read past RLS."""
    with coaching.coach_scope():
        plans = list(
            CoachingPlan.objects.filter(coach_id=coach.id)
            .exclude(status=CoachingPlan.Status.ENDED)
            .select_related("user", "course")
            .order_by("-assigned_at", "-id")[:LIST_CAP]
        )
        enrol, next_at = _progress(plans), _next_sessions(plans)
        items = [_learner_row(p, enrol, next_at) for p in plans]
    is_coach = bool(items) or _is_coach(coach)
    return {"is_coach": is_coach, "items": items}


def _is_coach(user) -> bool:
    with coaching.coach_scope():
        return (
            CoachSlot.objects.filter(coach_id=user.id).exists()
            or CoachingPlan.objects.filter(coach_id=user.id).exists()
        )


def coach_learner(coach, plan_id) -> dict:
    p = coaching.coach_plan(coach=coach, plan_id=plan_id)
    with coaching.coach_scope():
        row = _learner_row(p, _progress([p]), _next_sessions([p]))
    upcoming, past = _bookings(p, learner=False)
    return {**row, "upcoming": upcoming, "past": past}


def slots_of(coach_id, *, upcoming_only=True) -> list[dict]:
    now = timezone.now()
    with coaching.coach_scope():
        rows = CoachSlot.objects.filter(coach_id=coach_id, cancelled_at__isnull=True)
        if upcoming_only:
            rows = rows.filter(ends_at__gt=now)
        rows = list(rows.order_by("starts_at")[:LIST_CAP])
        booked = {
            b["slot_id"]: b["user__full_name"]
            for b in CoachBooking.objects.filter(
                slot__in=rows, status__in=[CoachBooking.Status.CONFIRMED, CoachBooking.Status.COMPLETED]
            ).values("slot_id", "user__full_name")
        }
    return [
        {"id": s.id, "starts_at": s.starts_at, "ends_at": s.ends_at, "join_url": s.join_url,
         "booked_by": booked.get(s.id, "")}
        for s in rows
    ]  # fmt: skip


# ---------------------------------------------------------------- company
def company_pools(org_id) -> list[dict]:
    """Each course where the company bought coached places (or can buy them), with the
    employees who have the course and whether they have a coach."""
    from apps.corporate.models import LiveAttendee, SeatPurchase

    from .coaching_models import CoachingOffer, CoachingOrder

    course_ids = set(
        SeatPurchase.objects.filter(org_id=org_id, coached_seats__gt=0).values_list(
            "offering__course_id", flat=True
        )
    ) | set(CoachingOrder.objects.filter(org_id=org_id, status="paid").values_list("course_id", flat=True))
    offers = {
        o.course_id: o
        for o in CoachingOffer.objects.filter(course_id__in=course_ids).select_related("course")
    }
    out = []
    for cid, offer in offers.items():
        people = {}
        for e in Enrollment.objects.filter(
            org_id=org_id, course_id=cid, status__in=("active", "completed")
        ).select_related("user")[:LIST_CAP]:
            people[e.user_id] = e.user
        for a in LiveAttendee.objects.filter(
            org_id=org_id, cohort__course_id=cid, status="active"
        ).select_related("user")[:LIST_CAP]:
            people[a.user_id] = a.user
        plans = {
            p.user_id: p
            for p in CoachingPlan.objects.filter(org_id=org_id, course_id=cid)
            .exclude(status=CoachingPlan.Status.ENDED)
            .select_related("coach")
        }
        counts = coaching.pool(org_id=org_id, course_id=cid)
        out.append(
            {
                "course": _course(offer.course),
                "price_gbp_minor": offer.price_minor,
                "sessions": offer.sessions_included,
                **counts,
                "people": [
                    {
                        "user_id": u.id,
                        "name": u.full_name or u.email,
                        "email": u.email,
                        "plan_status": plans[u.id].status if u.id in plans else "",
                        "coach_name": (
                            plans[u.id].coach.full_name if u.id in plans and plans[u.id].coach else ""
                        ),
                    }
                    for u in sorted(people.values(), key=lambda x: (x.full_name or x.email).casefold())
                ],
            }
        )
    return sorted(out, key=lambda r: r["course"]["title"].casefold())
