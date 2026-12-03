"""C1 coach add-on: a learner buys a coach with a course (recorded or live, B2C or B2B).

* ``CoachingOffer``   per course: the GBP price and the number of 1:1 sessions included.
* ``CoachingPlan``    what one learner is entitled to; the admin assigns the coach.
* ``CoachingOrder``   coaching bought on its own (after the course started), B2C or for a company.
* ``CoachSlot``       a time the admin opens for a coach; a learner books it.
* ``CoachBooking``    one booked 1:1 session, using one session of the plan.
* ``CoachMessage``    the learner <-> coach thread of a plan.

Plans, orders, bookings and messages are mixed tenant rows (``core.rls.mixed``): the
learner (or buying company) sees them. A coach is not a member of the learner's company,
so coach screens read through ``coaching.coach_scope`` after checking the plan's coach.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q

from core.db import table
from core.models import BaseModel, MixedTenantModel

SCHEMA = "learning"


class CoachingOffer(BaseModel):
    course = models.OneToOneField("catalog.Course", on_delete=models.PROTECT, related_name="coaching_offer")
    price_minor = models.PositiveIntegerField()  # GBP pence, one-off
    sessions_included = models.PositiveSmallIntegerField()
    is_active = models.BooleanField(default=False)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        db_table = table(SCHEMA, "coaching_offers")


class CoachingOrder(MixedTenantModel):
    """``user`` is the buyer. Personal (org NULL): coaching for the buyer themselves.
    Company (org set): ``quantity`` coached places added to the company's pool for the course."""

    class Status(models.TextChoices):
        PENDING = "pending", "Waiting for payment"
        PAID = "paid", "Paid"
        EXPIRED = "expired", "Expired"

    course = models.ForeignKey("catalog.Course", on_delete=models.PROTECT, related_name="+")
    quantity = models.PositiveIntegerField(default=1)
    unit_minor = models.PositiveIntegerField()
    total_minor = models.PositiveIntegerField()
    sessions_included = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    stripe_session_id = models.CharField(max_length=255, blank=True)
    payment_intent = models.CharField(max_length=255, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = table(SCHEMA, "coaching_orders")
        indexes = [models.Index(fields=["org", "course", "status"], name="ix_coach_order_pool")]


class CoachingPlan(MixedTenantModel):
    """``user`` is the learner; ``org`` the company that paid (NULL for a personal purchase)."""

    class Status(models.TextChoices):
        AWAITING_COACH = "awaiting_coach", "Waiting for a coach"
        ACTIVE = "active", "Active"
        ENDED = "ended", "Ended"

    class Source(models.TextChoices):
        ORDER_ITEM = "order_item", "Bought with the course"
        COACHING_ORDER = "coaching_order", "Bought on its own"
        COMPANY_POOL = "company_pool", "Given by the company"

    course = models.ForeignKey("catalog.Course", on_delete=models.PROTECT, related_name="+")
    coach = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    sessions_total = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.AWAITING_COACH)
    source = models.CharField(max_length=16, choices=Source.choices)
    order_item = models.ForeignKey(
        "commerce.OrderItem", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    coaching_order = models.ForeignKey(
        CoachingOrder, on_delete=models.PROTECT, null=True, blank=True, related_name="plans"
    )
    given_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    assigned_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    ended_reason = models.CharField(max_length=32, blank=True)

    class Meta:
        db_table = table(SCHEMA, "coaching_plans")
        constraints = [
            models.UniqueConstraint(
                fields=["user", "course"],
                condition=Q(org__isnull=True) & ~Q(status="ended"),
                name="uq_coach_plan_personal",
            ),
            models.UniqueConstraint(
                fields=["org", "user", "course"],
                condition=Q(org__isnull=False) & ~Q(status="ended"),
                name="uq_coach_plan_company",
            ),
        ]
        indexes = [
            models.Index(fields=["status", "-id"], name="ix_coach_plan_queue"),
            models.Index(fields=["coach", "status"], name="ix_coach_plan_coach"),
            models.Index(fields=["org", "course"], name="ix_coach_plan_org_course"),
        ]


class CoachSlot(BaseModel):
    coach = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    join_url = models.URLField(max_length=2000, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = table(SCHEMA, "coach_slots")
        indexes = [models.Index(fields=["coach", "starts_at"], name="ix_coach_slots")]


class CoachBooking(MixedTenantModel):
    class Status(models.TextChoices):
        CONFIRMED = "confirmed", "Booked"
        COMPLETED = "completed", "Done"
        CANCELLED = "cancelled", "Cancelled"

    plan = models.ForeignKey(CoachingPlan, on_delete=models.PROTECT, related_name="bookings")
    slot = models.ForeignKey(CoachSlot, on_delete=models.PROTECT, related_name="bookings")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.CONFIRMED)
    counts = models.BooleanField(default=True)  # uses one of the plan's sessions
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = table(SCHEMA, "coach_bookings")
        constraints = [
            models.UniqueConstraint(
                fields=["slot"],
                condition=Q(status__in=["confirmed", "completed"]),
                name="uq_coach_slot_booked",
            )
        ]
        indexes = [models.Index(fields=["plan", "status"], name="ix_coach_booking_plan")]


class CoachMessage(MixedTenantModel):
    plan = models.ForeignKey(CoachingPlan, on_delete=models.PROTECT, related_name="messages")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    body = models.TextField(max_length=4000)

    class Meta:
        db_table = table(SCHEMA, "coach_messages")
        indexes = [models.Index(fields=["plan", "-id"], name="ix_coach_messages")]
