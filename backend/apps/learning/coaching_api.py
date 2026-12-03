"""C1 coach add-on: learner and coach endpoints, under /api/v1/learning/."""

from uuid import UUID

from . import coaching
from . import coaching_selectors as sel
from .coaching_schemas import (
    CoachingBookIn,
    CoachingCheckoutOut,
    CoachingCoachSlotsOut,
    CoachingDoneOut,
    CoachingLearnerDetailOut,
    CoachingLearnerListOut,
    CoachingMessageIn,
    CoachingMessageOut,
    CoachingOfferOut,
    CoachingPlanDetailOut,
    CoachingPlanListOut,
    CoachingThreadOut,
)


def register(router):
    # ------------------------------------------------------------ learner
    @router.get("/coaching", response=CoachingPlanListOut)
    def my_coaching(request):
        return {"items": sel.my_plans(request.user)}

    @router.get("/coaching/offer/{course_id}", response=CoachingOfferOut)
    def coaching_offer(request, course_id: UUID):
        return sel.offer_for_course(request.user, course_id)

    @router.post("/coaching/offer/{course_id}/checkout", response=CoachingCheckoutOut)
    def coaching_checkout(request, course_id: UUID):
        return {
            "checkout_url": coaching.start_coaching_order(user=request.user, course_id=course_id)[
                "checkout_url"
            ]
        }

    @router.get("/coaching/{plan_id}", response=CoachingPlanDetailOut)
    def coaching_plan(request, plan_id: UUID):
        return sel.plan_detail(coaching.learner_plan(user=request.user, plan_id=plan_id))

    @router.post("/coaching/{plan_id}/bookings", response=CoachingPlanDetailOut)
    def coaching_book(request, plan_id: UUID, body: CoachingBookIn):
        coaching.book(user=request.user, plan_id=plan_id, slot_id=body.slot_id)
        return sel.plan_detail(coaching.learner_plan(user=request.user, plan_id=plan_id))

    @router.post("/coaching/bookings/{booking_id}/cancel", response=CoachingDoneOut)
    def coaching_cancel(request, booking_id: UUID):
        coaching.cancel_booking(user=request.user, booking_id=booking_id)
        return {"ok": True}

    @router.get("/coaching/{plan_id}/messages", response=CoachingThreadOut)
    def coaching_thread(request, plan_id: UUID):
        plan = coaching.learner_plan(user=request.user, plan_id=plan_id)
        return {"items": sel.thread(plan, request.user)}

    @router.post("/coaching/{plan_id}/messages", response=CoachingMessageOut)
    def coaching_send(request, plan_id: UUID, body: CoachingMessageIn):
        plan = coaching.learner_plan(user=request.user, plan_id=plan_id)
        m = coaching.send_message(plan=plan, user=request.user, body=body.body)
        return {"id": m.id, "author": sel.person(request.user), "mine": True, "body": m.body,
                "created_at": m.created_at}  # fmt: skip

    # ------------------------------------------------------------ coach
    @router.get("/coach/learners", response=CoachingLearnerListOut)
    def coach_learners(request):
        return sel.coach_learners(request.user)

    @router.get("/coach/learners/{plan_id}", response=CoachingLearnerDetailOut)
    def coach_learner(request, plan_id: UUID):
        return sel.coach_learner(request.user, plan_id)

    @router.get("/coach/learners/{plan_id}/messages", response=CoachingThreadOut)
    def coach_thread(request, plan_id: UUID):
        plan = coaching.coach_plan(coach=request.user, plan_id=plan_id)
        return {"items": sel.thread(plan, request.user)}

    @router.post("/coach/learners/{plan_id}/messages", response=CoachingMessageOut)
    def coach_send(request, plan_id: UUID, body: CoachingMessageIn):
        plan = coaching.coach_plan(coach=request.user, plan_id=plan_id)
        m = coaching.send_message(plan=plan, user=request.user, body=body.body)
        return {"id": m.id, "author": sel.person(request.user), "mine": True, "body": m.body,
                "created_at": m.created_at}  # fmt: skip

    @router.post("/coach/bookings/{booking_id}/done", response=CoachingDoneOut)
    def coach_done(request, booking_id: UUID):
        coaching.mark_done(coach=request.user, booking_id=booking_id)
        return {"ok": True}

    @router.get("/coach/slots", response=CoachingCoachSlotsOut)
    def coach_slots(request):
        return {"items": sel.slots_of(request.user.id)}
