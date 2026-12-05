"""Console > Coaching (C1): coaching per course, the assign queue and coach slots.
Only staff create slots and assign coaches (client decision 2026-12-03)."""

from uuid import UUID

from django.db.models import Count, Q

from apps.identity.models import User
from apps.learning import coaching
from apps.learning import coaching_selectors as sel
from apps.learning.coaching_models import CoachingOffer, CoachingPlan
from apps.learning.coaching_schemas import (
    CoachingAdminSlotsOut,
    CoachingAssignIn,
    CoachingCoachChoicesOut,
    CoachingDoneOut,
    CoachingOfferAdminIn,
    CoachingOfferAdminOut,
    CoachingQueueOut,
    CoachingSlotIn,
)
from core.errors import ServiceError

from ..services import audit_request
from .common import clamp, router, staff


def _offer_out(course_id, offer) -> dict:
    if offer is None:
        return {"course_id": course_id, "enabled": False}
    return {
        "course_id": course_id,
        "enabled": offer.is_active,
        "price_gbp_minor": offer.price_minor,
        "sessions": offer.sessions_included,
    }


@router.get("/coaching/offers/{course_id}", response=CoachingOfferAdminOut)
def coaching_offer(request, course_id: UUID):
    staff(request)
    return _offer_out(course_id, CoachingOffer.objects.filter(course_id=course_id).first())


@router.put("/coaching/offers/{course_id}", response=CoachingOfferAdminOut)
def save_coaching_offer(request, course_id: UUID, body: CoachingOfferAdminIn):
    staff(request)
    offer = coaching.set_offer(
        course_id=course_id,
        price_minor=body.price_gbp_minor,
        sessions_included=body.sessions,
        is_active=body.enabled,
        by=request.user,
    )
    audit_request(request, "coaching_offer_saved", "course", course_id, data=body.dict())
    return _offer_out(course_id, offer)


@router.get("/coaching/plans", response=CoachingQueueOut)
def coaching_queue(
    request,
    status: str = "awaiting_coach",
    cursor: str | None = None,
    limit: int = 30,
    course_id: UUID | None = None,
):
    staff(request)
    rows = CoachingPlan.objects.select_related("user", "course", "coach").order_by("-id")
    if course_id:  # one course's learners (Instructors > Co-instructors)
        rows = rows.filter(course_id=course_id)
    if status in CoachingPlan.Status.values:
        rows = rows.filter(status=status)
    if cursor:
        rows = rows.filter(id__lt=cursor)
    limit = clamp(limit, 100)
    page = list(rows[: limit + 1])
    more = len(page) > limit
    page = page[:limit]
    names = sel._company_names(p.org_id for p in page)
    items = [
        {
            "id": p.id,
            "learner": sel.person(p.user),
            "learner_email": p.user.email,
            "course": {"id": p.course.id, "title": p.course.title, "slug": p.course.slug},
            "coach": sel.person(p.coach),
            "status": p.status,
            "source": p.source,
            "company": names.get(p.org_id, ""),
            "sessions_total": p.sessions_total,
            "sessions_used": coaching.sessions_used(p),
            "created_at": p.created_at,
        }
        for p in page
    ]
    return {"items": items, "next_cursor": str(page[-1].id) if more and page else None}


@router.post("/coaching/plans/{plan_id}/assign", response=CoachingDoneOut)
def coaching_assign(request, plan_id: UUID, body: CoachingAssignIn):
    staff(request)
    coaching.assign_coach(plan_id=plan_id, coach_id=body.coach_id, by=request.user)
    audit_request(
        request, "coaching_coach_assigned", "coaching_plan", plan_id, data={"coach_id": str(body.coach_id)}
    )
    return {"ok": True}


@router.get("/coaching/coaches", response=CoachingCoachChoicesOut)
def coaching_coaches(request, q: str = ""):
    """Approved coaches: the KBC coaching team first, then anyone else approved."""
    staff(request)
    rows = User.objects.filter(is_active=True).filter(
        Q(is_staff=True) | Q(instructor_profile__status="approved")
    )
    if q.strip():
        rows = rows.filter(full_name__icontains=q.strip()[:160])
    rows = rows.annotate(
        n=Count("id", filter=Q(instructor_profile__social_links__sections__contains=["coaches"]))
    ).order_by("-n", "full_name", "id")[:40]
    rows = list(rows)
    counts = dict(
        CoachingPlan.objects.filter(coach__in=rows)
        .exclude(status=CoachingPlan.Status.ENDED)
        .values_list("coach_id")
        .annotate(c=Count("id"))
    )
    return {
        "items": [
            {
                "id": u.id,
                "name": u.full_name or u.email,
                "photo_url": u.avatar_url or "",
                "learners": counts.get(u.id, 0),
            }
            for u in rows
        ]
    }


@router.get("/coaching/slots", response=CoachingAdminSlotsOut)
def coaching_slots(request, coach_id: UUID):
    staff(request)
    coach = User.objects.filter(pk=coach_id).first()
    if coach is None:
        raise ServiceError("not_found", "Coach not found.", status=404)
    return {"items": [{**s, "coach": sel.person(coach)} for s in sel.slots_of(coach_id)]}


@router.post("/coaching/slots", response=CoachingDoneOut)
def coaching_add_slot(request, body: CoachingSlotIn):
    staff(request)
    slot = coaching.create_slot(
        coach_id=body.coach_id,
        starts_at=body.starts_at,
        ends_at=body.ends_at,
        join_url=body.join_url,
        by=request.user,
    )
    audit_request(
        request, "coaching_slot_created", "coach_slot", slot.id, data={"coach_id": str(body.coach_id)}
    )
    return {"ok": True}


@router.post("/coaching/slots/{slot_id}/cancel", response=CoachingDoneOut)
def coaching_cancel_slot(request, slot_id: UUID):
    staff(request)
    coaching.cancel_slot(slot_id=slot_id)
    audit_request(request, "coaching_slot_cancelled", "coach_slot", slot_id)
    return {"ok": True}
