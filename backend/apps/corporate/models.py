from django.conf import settings
from django.db import models
from django.db.models import Q

from core.db import table
from core.models import BaseModel, TenantModel

User = settings.AUTH_USER_MODEL
SCHEMA = "corporate"


class CorporateOffering(BaseModel):
    class DeliveryType(models.TextChoices):
        RECORDED = "recorded", "Recorded Course Package"
        LIVE = "live", "Corporate Live Training"

    course = models.ForeignKey("catalog.Course", on_delete=models.PROTECT, related_name="+")
    delivery_type = models.CharField(max_length=10, choices=DeliveryType.choices)
    price_tier = models.ForeignKey("commerce.PriceTier", on_delete=models.PROTECT, related_name="+")
    is_active = models.BooleanField(default=True)
    custom_quote_enabled = models.BooleanField(default=False)
    # Programme length, from each employee's first session (recorded: first lesson
    # opened). Gives the completion date only; it never locks lessons. NULL = not set.
    access_months = models.PositiveIntegerField(null=True, blank=True)
    instalments_enabled = models.BooleanField(default=False)
    description = models.TextField(blank=True)

    class Meta:
        db_table = table(SCHEMA, "corporate_offerings")
        constraints = [
            models.UniqueConstraint(
                fields=["course", "delivery_type"],
                condition=Q(is_active=True),
                name="uq_offering_active_per_course_delivery",
            ),
        ]


class CorporateQuote(TenantModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SENT = "sent", "Sent to company"
        ACCEPTED = "accepted", "Accepted & paid"
        EXPIRED = "expired", "Expired"
        DECLINED = "declined", "Declined"
        VOIDED = "voided", "Voided by admin"

    buyer = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    valid_until = models.DateTimeField()
    currency = models.CharField(max_length=3)
    total_minor = models.IntegerField(default=0)
    stripe_invoice_id = models.CharField(max_length=255, blank=True)
    stripe_invoice_url = models.CharField(max_length=1024, blank=True)
    notes = models.TextField(blank=True)
    created_by_staff = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        db_table = table(SCHEMA, "corporate_quotes")
        indexes = [
            models.Index(fields=["org", "status"], name="ix_quote_org_status"),
        ]


class QuoteItem(TenantModel):
    quote = models.ForeignKey(CorporateQuote, on_delete=models.CASCADE, related_name="items")
    offering = models.ForeignKey(CorporateOffering, on_delete=models.PROTECT, related_name="+")
    quantity = models.PositiveIntegerField()
    unit_price_minor = models.IntegerField()
    line_total_minor = models.IntegerField()

    class Meta:
        db_table = table(SCHEMA, "quote_items")


class SeatPurchase(TenantModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending payment"
        PARTIAL_PAID = "partial_paid", "Partly paid"
        PAID = "paid", "Paid"
        REFUNDED = "refunded", "Fully refunded"
        PARTIAL = "partial", "Partially refunded"
        EXPIRED = "expired", "Payment expired"
        VOIDED = "voided", "Voided"

    offering = models.ForeignKey(CorporateOffering, on_delete=models.PROTECT, related_name="+")
    buyer = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    quantity = models.PositiveIntegerField()
    unit_price_minor = models.IntegerField()
    currency = models.CharField(max_length=3)
    total_minor = models.IntegerField()
    gbp_total_minor = models.IntegerField()
    fx_rate = models.DecimalField(max_digits=12, decimal_places=6, default=1)

    class PaymentPlan(models.TextChoices):
        FULL = "full", "Paid in full"
        INSTALMENTS = "instalments", "Paid in instalments"

    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    payment_plan = models.CharField(max_length=12, choices=PaymentPlan.choices, default=PaymentPlan.FULL)
    # Agreed programme length for this company's agreement; overrides the package's
    # default (offering.access_months). NULL = use the package default.
    programme_months = models.PositiveIntegerField(null=True, blank=True)
    stage_access_enabled = models.BooleanField(default=False)
    stripe_session_id = models.CharField(max_length=255, blank=True)
    stripe_invoice_id = models.CharField(max_length=255, blank=True)
    payment_intent = models.CharField(max_length=255, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    refunded_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    quote = models.ForeignKey(
        CorporateQuote,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    # Employees named while buying (email, full_name, job_title). Sent as a SeatRequest
    # only once payment succeeds (fulfillment.py); never used before that.
    # db_default too: code that does not know this column (other branches on a shared
    # database) can still create purchases
    planned_employees = models.JSONField(
        default=list, blank=True, db_default=models.Value([], output_field=models.JSONField())
    )
    # C1: how many of these seats include a coach, at what GBP price each (pence)
    coached_seats = models.PositiveIntegerField(default=0, db_default=0)
    coaching_unit_minor = models.PositiveIntegerField(default=0, db_default=0)
    coaching_sessions = models.PositiveSmallIntegerField(default=0, db_default=0)
    # One Stripe payment can cover seats in several courses (a basket or a bundle):
    # every purchase in it shares this id. Empty for single-course purchases.
    checkout_group = models.UUIDField(null=True, blank=True, db_index=True)
    bundle = models.ForeignKey(  # older purchases only: bundles are packages now
        "CourseBundle", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    package = models.ForeignKey(
        "commerce.CashPackage", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    class Meta:
        db_table = table(SCHEMA, "seat_purchases")
        indexes = [
            models.Index(fields=["org", "offering", "status"], name="ix_sp_org_offering"),
            models.Index(fields=["stripe_session_id"], name="ix_sp_stripe_session"),
        ]


class SeatInstalment(TenantModel):
    """One scheduled payment of an instalment purchase (schedule set by platform staff).

    covers_months is this instalment's own paid period. It starts when the company's
    payment succeeds (paid_at, never backdated): each seat staff chose for it
    (InstalmentCover) has access until paid_at + covers_months. When every instalment
    is paid for a seat there is no end date, as with full payment.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Not sent yet"
        SENT = "sent", "Invoice sent"
        PAID = "paid", "Paid"
        FAILED = "failed", "Payment failed"
        VOID = "void", "Cancelled"

    seat_purchase = models.ForeignKey(SeatPurchase, on_delete=models.PROTECT, related_name="instalments")
    sequence = models.PositiveIntegerField()
    amount_minor = models.IntegerField()
    currency = models.CharField(max_length=3)
    due_at = models.DateTimeField()
    covers_months = models.PositiveIntegerField()
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.PENDING)
    stripe_invoice_id = models.CharField(max_length=255, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = table(SCHEMA, "seat_instalments")
        constraints = [
            models.UniqueConstraint(fields=["seat_purchase", "sequence"], name="uq_instalment_sequence"),
        ]
        indexes = [models.Index(fields=["org", "seat_purchase", "status"], name="ix_instalment_purchase")]


class SeatAllocation(TenantModel):
    class Status(models.TextChoices):
        ALLOCATED = "allocated", "Seat assigned, enrollment pending"
        ACTIVE = "active", "Enrollment created"
        REVOKED = "revoked", "Admin revoked"
        RELEASED = "released", "Released for reassignment"

    seat_purchase = models.ForeignKey(SeatPurchase, on_delete=models.PROTECT, related_name="allocations")
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ALLOCATED)
    allocated_at = models.DateTimeField(auto_now_add=True)
    activated_at = models.DateTimeField(null=True, blank=True)
    released_at = models.DateTimeField(null=True, blank=True)
    released_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    release_reason = models.TextField(blank=True)
    programme_started_at = models.DateTimeField(null=True, blank=True)  # first session; set once
    enrollment = models.ForeignKey(
        "learning.Enrollment",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        db_table = table(SCHEMA, "seat_allocations")
        constraints = [
            models.UniqueConstraint(
                fields=["seat_purchase", "user"],
                condition=Q(status__in=["allocated", "active"]),
                name="uq_alloc_active_per_purchase_user",
            ),
        ]
        indexes = [
            models.Index(fields=["org", "seat_purchase", "status"], name="ix_alloc_purchase_status"),
        ]


class InstalmentCover(TenantModel):
    """Platform staff choose which seats an instalment pays for (one row per seat).

    Only covered seats get that instalment's paid period. Unique per instalment and
    seat, so the same payment can never credit the same person twice.
    """

    instalment = models.ForeignKey(SeatInstalment, on_delete=models.PROTECT, related_name="covers")
    allocation = models.ForeignKey(SeatAllocation, on_delete=models.PROTECT, related_name="instalment_covers")
    added_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")

    class Meta:
        db_table = table(SCHEMA, "instalment_covers")
        constraints = [
            models.UniqueConstraint(fields=["instalment", "allocation"], name="uq_instalment_cover"),
        ]
        indexes = [models.Index(fields=["org", "allocation"], name="ix_cover_allocation")]


class StageInstalment(TenantModel):
    """A fixed payment schedule for a staged recorded-course agreement."""

    class Status(models.TextChoices):
        PENDING = "pending", "Not sent yet"
        REQUESTED = "requested", "Payment requested"
        SENT = "sent", "Invoice sent"
        PAID = "paid", "Paid"
        FAILED = "failed", "Payment failed"
        VOID = "void", "Cancelled"

    seat_purchase = models.ForeignKey(
        SeatPurchase, on_delete=models.PROTECT, related_name="stage_instalments"
    )
    sequence = models.PositiveIntegerField()
    amount_minor = models.IntegerField()
    currency = models.CharField(max_length=3)
    due_at = models.DateTimeField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    stripe_invoice_id = models.CharField(max_length=255, blank=True)
    invoice_attempt = models.PositiveIntegerField(default=0)
    payment_requested_at = models.DateTimeField(null=True, blank=True)
    payment_reference = models.CharField(max_length=255, blank=True, unique=True, null=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = table(SCHEMA, "stage_instalments")
        constraints = [
            models.UniqueConstraint(fields=["seat_purchase", "sequence"], name="uq_stage_instalment_sequence")
        ]
        indexes = [models.Index(fields=["org", "seat_purchase", "status"], name="ix_stage_inst_purchase")]


class SeatPurchaseStage(TenantModel):
    """A named curriculum stage on one new staged agreement, assigned to one payment."""

    seat_purchase = models.ForeignKey(SeatPurchase, on_delete=models.PROTECT, related_name="stages")
    instalment = models.ForeignKey(StageInstalment, on_delete=models.PROTECT, related_name="stages")
    title = models.CharField(max_length=120)
    sequence = models.PositiveIntegerField()

    class Meta:
        db_table = table(SCHEMA, "seat_purchase_stages")
        constraints = [
            models.UniqueConstraint(fields=["seat_purchase", "sequence"], name="uq_purchase_stage_sequence")
        ]
        indexes = [models.Index(fields=["org", "seat_purchase"], name="ix_purchase_stages")]


class StageLecture(TenantModel):
    """Stable curriculum lecture keys grouped inside an agreement stage."""

    stage = models.ForeignKey(SeatPurchaseStage, on_delete=models.PROTECT, related_name="lectures")
    lecture_key = models.UUIDField()

    class Meta:
        db_table = table(SCHEMA, "stage_lectures")
        constraints = [models.UniqueConstraint(fields=["stage", "lecture_key"], name="uq_stage_lecture")]
        indexes = [models.Index(fields=["org", "lecture_key"], name="ix_stage_lecture_key")]


class PurchaseAttachment(TenantModel):
    """A file kept with a company purchase (contract, PO, invoice copy...).

    Stored in the private Azure container under corporate/<org>/<purchase>/; only
    signed, short-lived links ever leave the server.
    """

    class Status(models.TextChoices):
        UPLOADING = "uploading", "Uploading"
        READY = "ready", "Ready"

    seat_purchase = models.ForeignKey(SeatPurchase, on_delete=models.PROTECT, related_name="attachments")
    storage_key = models.CharField(max_length=500)
    filename = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=127)
    size_bytes = models.BigIntegerField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.UPLOADING)
    uploaded_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    uploaded_by_staff = models.BooleanField(default=False)

    class Meta:
        db_table = table(SCHEMA, "purchase_attachments")
        indexes = [models.Index(fields=["org", "seat_purchase", "status"], name="ix_attachment_purchase")]


class SeatRequest(TenantModel):
    """An employer's list of employees for paid recorded seats (typed in, or a CSV file).

    Seats come only from paid purchases, so nothing is sent before payment. When the
    platform setting `corporate.invite_approval_required` is on, the request waits for a
    platform admin; otherwise it is approved at once. Changing the setting never touches
    requests already waiting."""

    class Status(models.TextChoices):
        PENDING_APPROVAL = "pending_approval", "Waiting for admin approval"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    class Source(models.TextChoices):
        MANUAL = "manual", "Typed in"
        CSV = "csv", "CSV file"

    offering = models.ForeignKey(CorporateOffering, on_delete=models.PROTECT, related_name="+")
    status = models.CharField(max_length=16, choices=Status.choices)
    source = models.CharField(max_length=8, choices=Source.choices, default=Source.MANUAL)
    submitted_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    auto_approved = models.BooleanField(default=False)  # approval was not required when sent
    review_note = models.TextField(blank=True)

    class Meta:
        db_table = table(SCHEMA, "seat_requests")
        indexes = [models.Index(fields=["status", "-created_at"], name="ix_seat_request_status")]


class PendingSeat(TenantModel):
    """A recorded-course seat held for one employee of a SeatRequest. It reserves the
    seat (counted as given). Awaiting: the request waits for approval. Pending: invited by
    email, waiting for them to join; when they accept, the seat is given and the course
    opens. Cancelling (or a rejected request) frees the seat again."""

    class Status(models.TextChoices):
        AWAITING = "awaiting", "Waiting for admin approval"
        PENDING = "pending", "Waiting for the person to join"
        FULFILLED = "fulfilled", "Seat given"
        CANCELLED = "cancelled", "Cancelled"

    seat_purchase = models.ForeignKey(SeatPurchase, on_delete=models.PROTECT, related_name="pending_seats")
    request = models.ForeignKey(
        SeatRequest, on_delete=models.PROTECT, null=True, blank=True, related_name="rows"
    )
    invite = models.ForeignKey(
        "org.Invite", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    email = models.EmailField(max_length=320)
    full_name = models.CharField(max_length=200, blank=True)
    job_title = models.CharField(max_length=120, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    allocation = models.ForeignKey(
        SeatAllocation, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = table(SCHEMA, "pending_seats")
        constraints = [
            models.UniqueConstraint(
                "seat_purchase",
                models.functions.Lower("email"),
                condition=Q(status="pending"),
                name="uq_pending_seat_per_purchase_email",
            ),
        ]
        indexes = [models.Index(fields=["org", "status"], name="ix_pending_seat_org_status")]


class AllocationEvent(TenantModel):
    class Action(models.TextChoices):
        ALLOCATED = "allocated", "Seat allocated"
        ACTIVATED = "activated", "Enrollment created"
        REVOKED = "revoked", "Seat revoked"
        RELEASED = "released", "Released for reassignment"
        REASSIGNED = "reassigned", "Reassigned to another employee"

    allocation = models.ForeignKey(SeatAllocation, on_delete=models.PROTECT, related_name="events")
    action = models.CharField(max_length=16, choices=Action.choices)
    actor = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    target_user = models.ForeignKey(User, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    previous_user = models.ForeignKey(User, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    note = models.TextField(blank=True)

    class Meta:
        db_table = table(SCHEMA, "allocation_events")
        indexes = [
            models.Index(fields=["org", "allocation"], name="ix_ae_org_alloc"),
        ]


# ================================================================ B2B-03: Live Training Models


class TrainingRequest(TenantModel):
    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Submitted"
        UNDER_REVIEW = "under_review", "Under review"
        SCHEDULING = "scheduling", "Scheduling in progress"
        OFFERED = "offered", "Cohort offered"
        ACCEPTED = "accepted", "Company accepted"
        DECLINED = "declined", "Company declined"
        EXPIRED = "expired", "Request expired"
        CANCELLED = "cancelled", "Cancelled"

    course = models.ForeignKey("catalog.Course", on_delete=models.PROTECT, related_name="+")
    requester = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    requested_seats = models.PositiveIntegerField()
    preferred_intake = models.CharField(max_length=50, blank=True)
    preferred_delivery_mode = models.CharField(max_length=12, blank=True)
    company_message = models.TextField(blank=True, max_length=2000)
    admin_reply = models.TextField(blank=True, max_length=2000)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SUBMITTED)
    admin_notes = models.TextField(blank=True)
    status_label = models.CharField(max_length=64, blank=True)

    class Meta:
        db_table = table(SCHEMA, "training_requests")
        indexes = [
            models.Index(fields=["org", "status"], name="ix_treq_org_status"),
            models.Index(fields=["course", "status"], name="ix_treq_course_status"),
        ]


class LiveCohort(BaseModel):
    class Status(models.TextChoices):
        FORMING = "forming", "Forming (gathering interest)"
        CONFIRMED = "confirmed", "Schedule confirmed"
        PENDING_PAY = "pending_pay", "Awaiting company payments"
        IN_PROGRESS = "in_progress", "In progress"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    class DeliveryMode(models.TextChoices):
        ONLINE = "online", "Online (Zoom)"
        IN_PERSON = "in_person", "In-person"
        HYBRID = "hybrid", "Hybrid"

    course = models.ForeignKey("catalog.Course", on_delete=models.PROTECT, related_name="+")
    title = models.CharField(max_length=200, blank=True)
    intake = models.CharField(max_length=50, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.FORMING)
    delivery_mode = models.CharField(max_length=12, choices=DeliveryMode.choices)
    min_learners = models.PositiveIntegerField(default=1)
    max_learners = models.PositiveIntegerField()
    current_seats = models.PositiveIntegerField(default=0)
    scheduled_start = models.DateField(null=True, blank=True)
    scheduled_end = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    # set: a private intake for one company only (never offered to other companies)
    private_org = models.ForeignKey(
        "org.Organization", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    class Meta:
        db_table = table(SCHEMA, "live_cohorts")
        indexes = [
            models.Index(fields=["course", "status"], name="ix_cohort_course_status"),
            models.Index(fields=["intake"], name="ix_cohort_intake"),
        ]


class CohortCompany(TenantModel):
    class Status(models.TextChoices):
        INTERESTED = "interested", "Interest registered"
        OFFERED = "offered", "Cohort offered to company"
        PENDING_PAY = "pending_pay", "Awaiting payment"
        INCLUDED = "included", "Included in Team subscription"
        PAID = "paid", "Payment confirmed"
        ACTIVE = "active", "Learners enrolled"
        COMPLETED = "completed", "Cohort completed"
        CANCELLED = "cancelled", "Company cancelled"
        WITHDRAWN = "withdrawn", "Admin withdrew company"

    cohort = models.ForeignKey(LiveCohort, on_delete=models.PROTECT, related_name="companies")
    training_request = models.ForeignKey(
        TrainingRequest,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    seat_purchase = models.ForeignKey(
        SeatPurchase,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    included_subscription = models.ForeignKey(
        "commerce.Subscription",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="included_live_bookings",
    )
    included_period_end = models.DateTimeField(null=True, blank=True)
    included_seats = models.PositiveIntegerField(default=0)
    approved_seats = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.INTERESTED)
    payment_deadline = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = table(SCHEMA, "cohort_companies")
        constraints = [
            models.UniqueConstraint(fields=["cohort", "org"], name="uq_cohort_company"),
        ]
        indexes = [
            models.Index(
                fields=["included_subscription", "included_period_end", "status"],
                name="ix_cc_inc_period_status",
            ),
        ]


class Session(BaseModel):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        IN_PROGRESS = "in_progress", "In progress"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"
        RESCHEDULED = "rescheduled", "Rescheduled"

    cohort = models.ForeignKey(LiveCohort, on_delete=models.PROTECT, related_name="sessions")
    sequence = models.PositiveIntegerField()
    title = models.CharField(max_length=200, blank=True)
    scheduled_at = models.DateTimeField()
    duration_min = models.PositiveIntegerField()
    delivery_mode = models.CharField(max_length=12, choices=LiveCohort.DeliveryMode.choices)
    location = models.CharField(max_length=500, blank=True)
    zoom_meeting_id = models.CharField(max_length=64, blank=True)
    zoom_join_url = models.CharField(max_length=1024, blank=True)
    zoom_host_url = models.CharField(max_length=1024, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SCHEDULED)
    actual_start = models.DateTimeField(null=True, blank=True)
    actual_end = models.DateTimeField(null=True, blank=True)
    reschedule_note = models.TextField(blank=True)

    class Meta:
        db_table = table(SCHEMA, "sessions")
        constraints = [
            models.UniqueConstraint(fields=["cohort", "sequence"], name="uq_session_sequence"),
        ]
        indexes = [
            models.Index(fields=["cohort", "scheduled_at"], name="ix_session_schedule"),
        ]


class SessionLesson(BaseModel):
    """A recorded lesson (by lecture key, so it survives new course versions) that covers
    what a live session teaches. Someone who joins the intake late can watch it instead,
    and finishing every linked lesson counts as attending that session."""

    session = models.ForeignKey(Session, on_delete=models.CASCADE, related_name="lessons")
    lecture_key = models.UUIDField()
    position = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = table(SCHEMA, "session_lessons")
        constraints = [
            models.UniqueConstraint(fields=["session", "lecture_key"], name="uq_session_lesson"),
        ]


class Tutor(BaseModel):
    class Type(models.TextChoices):
        INTERNAL = "internal", "Internal"
        EXTERNAL = "external", "External"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending approval"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        SUSPENDED = "suspended", "Suspended"

    user = models.OneToOneField(User, on_delete=models.PROTECT, related_name="tutor_profile")
    type = models.CharField(max_length=10, choices=Type.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    approved_at = models.DateTimeField(null=True, blank=True)
    bio = models.TextField(blank=True)
    specializations = models.JSONField(default=list, blank=True)

    class Meta:
        db_table = table(SCHEMA, "tutors")


class TutorAssignment(BaseModel):
    tutor = models.ForeignKey(Tutor, on_delete=models.PROTECT, related_name="assignments")
    cohort = models.ForeignKey(LiveCohort, on_delete=models.PROTECT, related_name="tutor_assignments")
    assigned_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="+")
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = table(SCHEMA, "tutor_assignments")
        constraints = [
            models.UniqueConstraint(fields=["tutor", "cohort"], name="uq_tutor_cohort"),
        ]


# ================================================================ B2B-07: Cancellations / Policies


class CancellationRequest(TenantModel):
    class Type(models.TextChoices):
        COHORT_CANCEL = "cohort_cancel", "Cohort cancellation"
        RECORDED_REFUND = "recorded_refund", "Recorded package refund"
        POSTPONEMENT = "postponement", "Cohort postponement"

    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Submitted"
        UNDER_REVIEW = "under_review", "Under review"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        PROCESSED = "processed", "Refund processed"

    type = models.CharField(max_length=20, choices=Type.choices)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SUBMITTED)
    requester = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    seat_purchase = models.ForeignKey(
        SeatPurchase,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    cohort_company = models.ForeignKey(
        "CohortCompany",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    reason = models.TextField()
    admin_notes = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    refund_amount_minor = models.IntegerField(null=True, blank=True)
    refund_currency = models.CharField(max_length=3, blank=True)
    stripe_refund_id = models.CharField(max_length=255, blank=True)
    refunded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = table(SCHEMA, "cancellation_requests")
        indexes = [
            models.Index(fields=["org", "status"], name="ix_cancel_org_status"),
        ]


class DeparturePolicy(TenantModel):
    class Action(models.TextChoices):
        REVOKE_ALL = "revoke_all", "Revoke all active enrollments"
        PRESERVE_COMPLETED = "preserve_completed", "Keep completed, revoke active"
        ADMIN_DECIDES = "admin_decides", "Admin decides per case"

    action = models.CharField(max_length=20, choices=Action.choices, default=Action.ADMIN_DECIDES)
    set_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="+")
    notes = models.TextField(blank=True)

    class Meta:
        db_table = table(SCHEMA, "departure_policies")
        constraints = [
            models.UniqueConstraint(fields=["org"], name="uq_departure_policy_org"),
        ]


# ================================================================ B2B-05: Zoom + Attendance Models


class ZoomEvent(BaseModel):
    event_id = models.CharField(max_length=64, unique=True)
    event_type = models.CharField(max_length=64)
    meeting_id = models.CharField(max_length=64, db_index=True)
    account_id = models.CharField(max_length=64, blank=True)
    payload = models.JSONField()
    received_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    error = models.TextField(blank=True)

    class Meta:
        db_table = table(SCHEMA, "zoom_events")


class SessionAttendance(BaseModel):
    class MatchStatus(models.TextChoices):
        VERIFIED = "verified", "Confidently matched"
        UNRESOLVED = "unresolved", "Needs admin review"
        REJECTED = "rejected", "Admin rejected match"

    class Source(models.TextChoices):
        ZOOM_WEBHOOK = "zoom_webhook", "Zoom webhook (auto)"
        MANUAL_ADMIN = "manual_admin", "Manual entry by admin"
        MANUAL_TUTOR = "manual_tutor", "Manual entry by tutor"

    session = models.ForeignKey(Session, on_delete=models.PROTECT, related_name="attendance_records")
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    org = models.ForeignKey("org.Organization", on_delete=models.PROTECT, related_name="+")
    source = models.CharField(max_length=16, choices=Source.choices)
    match_status = models.CharField(max_length=12, choices=MatchStatus.choices, default=MatchStatus.VERIFIED)
    join_at = models.DateTimeField()
    leave_at = models.DateTimeField(null=True, blank=True)
    duration_seconds = models.PositiveIntegerField(default=0)
    is_verified = models.BooleanField(default=False)
    verified_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    zoom_event = models.ForeignKey(
        ZoomEvent, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    zoom_participant_email = models.CharField(max_length=255, blank=True)
    zoom_display_name = models.CharField(max_length=255, blank=True)

    class Meta:
        db_table = table(SCHEMA, "session_attendance")
        indexes = [
            models.Index(fields=["session", "user"], name="ix_att_session_user"),
            models.Index(fields=["org", "user", "session"], name="ix_att_org_user"),
        ]


# ================================================================ Live attendees (company picks who attends)


class LiveAttendee(TenantModel):
    """One employee a company has named for its paid places in a live cohort.

    The company admin adds people after paying, up to CohortCompany.approved_seats.
    RLS (core.rls.membership): the company sees its own rows, the employee sees their
    own row (so their schedule works in any workspace), staff see all.
    """

    class Status(models.TextChoices):
        ACTIVE = "active", "Attending"
        REMOVED = "removed", "Removed"

    cohort_company = models.ForeignKey(CohortCompany, on_delete=models.PROTECT, related_name="attendees")
    cohort = models.ForeignKey(LiveCohort, on_delete=models.PROTECT, related_name="+")
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    added_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="+")
    removed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = table(SCHEMA, "live_attendees")
        constraints = [
            models.UniqueConstraint(
                fields=["cohort", "user"], condition=models.Q(status="active"), name="uq_live_attendee_active"
            ),
        ]
        indexes = [
            models.Index(fields=["org", "cohort_company"], name="ix_attendee_org_cc"),
            models.Index(fields=["user", "status"], name="ix_attendee_user"),
        ]


class CourseBundle(BaseModel):
    """A set of courses the platform admin sells to companies at one seat price. The
    company splits its seats between the courses however it likes."""

    title = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    seat_price_minor = models.PositiveIntegerField()  # GBP pence per seat, any course
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = table(SCHEMA, "course_bundles")


class BundleCourse(BaseModel):
    bundle = models.ForeignKey(CourseBundle, on_delete=models.CASCADE, related_name="items")
    course = models.ForeignKey("catalog.Course", on_delete=models.PROTECT, related_name="+")
    position = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = table(SCHEMA, "bundle_courses")
        constraints = [models.UniqueConstraint(fields=["bundle", "course"], name="uq_bundle_course")]


class LiveCourseTerms(BaseModel):
    """How companies pay for a live course, set by the platform admin (one row per course).

    A seat is paid in parts: a deposit at booking that covers the first `deposit_months`
    of the course, then instalments, each covering some months. Months are counted from
    the start of the intake. The seat price is deposit + every instalment. A company can
    also ask for a private intake at `private_price_minor` (split in the same proportions).
    """

    course = models.OneToOneField("catalog.Course", on_delete=models.PROTECT, related_name="+")
    programme_months = models.PositiveIntegerField()  # length of the course
    deposit_months = models.PositiveIntegerField()  # months the deposit pays for
    deposit_minor = models.PositiveIntegerField()  # GBP pence per seat
    # [{"months": 2, "amount_minor": 20000}, ...] in payment order, per seat
    instalments = models.JSONField(default=list, blank=True)
    private_price_minor = models.PositiveIntegerField(null=True, blank=True)  # whole private intake
    # live certificates: a part (one paid period) is earned at this attendance %
    certificate_attendance_pct = models.PositiveSmallIntegerField(default=80, db_default=80)
    updated_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")

    class Meta:
        db_table = table(SCHEMA, "live_course_terms")

    @property
    def seat_price_minor(self) -> int:
        return self.deposit_minor + sum(int(i["amount_minor"]) for i in self.instalments or [])


class LiveBooking(TenantModel):
    """A company's seats on a live course, paid by deposit then instalments.

    Paid deposit -> waiting for an intake -> placed in the next public intake that has not
    started (CohortCompany + LiveAttendee). `terms` is a copy of the course's payment plan
    at booking time, so a later change by the admin does not alter what was agreed.
    """

    class Status(models.TextChoices):
        PENDING_PAYMENT = "pending_payment", "Waiting for the deposit"
        WAITING_INTAKE = "waiting_intake", "Waiting for the next intake"
        PLACED = "placed", "Placed in an intake"
        CANCELLED = "cancelled", "Cancelled"

    course = models.ForeignKey("catalog.Course", on_delete=models.PROTECT, related_name="+")
    buyer = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    quantity = models.PositiveIntegerField()
    terms = models.JSONField(default=dict)  # copy of LiveCourseTerms at booking
    deposit_purchase = models.ForeignKey(SeatPurchase, on_delete=models.PROTECT, related_name="+")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING_PAYMENT)
    cohort = models.ForeignKey(LiveCohort, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    cohort_company = models.ForeignKey(
        CohortCompany, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    placed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = table(SCHEMA, "live_bookings")
        indexes = [models.Index(fields=["course", "status"], name="ix_lb_course_status")]


class LiveBookingPerson(TenantModel):
    """An employee named for a live booking. Invited after the deposit; attends once they
    have joined the company AND the booking is placed in an intake."""

    class Status(models.TextChoices):
        NAMED = "named", "Named, deposit not paid"
        INVITED = "invited", "Invited"
        JOINED = "joined", "Joined"
        CANCELLED = "cancelled", "Cancelled"

    booking = models.ForeignKey(LiveBooking, on_delete=models.CASCADE, related_name="people")
    email = models.EmailField(max_length=320)
    full_name = models.CharField(max_length=200, blank=True)
    job_title = models.CharField(max_length=120, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.NAMED)
    user = models.ForeignKey(User, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    attendee = models.ForeignKey(
        LiveAttendee, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        db_table = table(SCHEMA, "live_booking_people")


class PrivateIntakeRequest(TenantModel):
    """Live courses, option 2: a company asks for an intake of its own (no money yet).

    The platform admin approves it with a start date (a private LiveCohort is created) or
    rejects it. Once approved, the company names its employees and pays the deposit; the
    private price is split into deposit and instalments in the same proportions as a seat.
    """

    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Waiting for LearnHub"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        BOOKED = "booked", "Booked"
        CANCELLED = "cancelled", "Cancelled"

    course = models.ForeignKey("catalog.Course", on_delete=models.PROTECT, related_name="+")
    requester = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    expected_people = models.PositiveIntegerField(null=True, blank=True)
    message = models.TextField(blank=True, max_length=2000)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.SUBMITTED)
    price_minor = models.PositiveIntegerField()  # the private price when asked
    admin_reply = models.TextField(blank=True, max_length=2000)
    decided_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    decided_at = models.DateTimeField(null=True, blank=True)
    cohort = models.ForeignKey(LiveCohort, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    booking = models.ForeignKey(
        LiveBooking, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        db_table = table(SCHEMA, "private_intake_requests")
        indexes = [models.Index(fields=["status", "created_at"], name="ix_pir_status")]


def _live_certificate_code() -> str:
    from apps.learning.models import certificate_code

    return "LV-" + certificate_code()[3:]


class LiveCertificate(TenantModel):
    """A live course certificate. One per paid period ("part") the employee attended
    enough of, then one final certificate once every part is earned. Never deleted.
    RLS (membership): the company sees its own, the employee sees their own, staff all."""

    class Kind(models.TextChoices):
        PART = "part", "Part certificate"
        FINAL = "final", "Certificate of completion"

    attendee = models.ForeignKey(LiveAttendee, on_delete=models.PROTECT, related_name="+")
    cohort = models.ForeignKey(LiveCohort, on_delete=models.PROTECT, related_name="+")
    course = models.ForeignKey("catalog.Course", on_delete=models.PROTECT, related_name="+")
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    kind = models.CharField(max_length=8, choices=Kind.choices)
    part_no = models.PositiveSmallIntegerField(default=0)  # 1..n for parts, 0 for the final one
    months_from = models.PositiveSmallIntegerField(default=0)
    months_to = models.PositiveSmallIntegerField(default=0)
    sessions = models.PositiveSmallIntegerField(default=0)
    attended = models.PositiveSmallIntegerField(default=0)
    recipient_name = models.CharField(max_length=200)
    course_title = models.CharField(max_length=160)
    verification_code = models.CharField(max_length=20, unique=True, default=_live_certificate_code)
    issued_at = models.DateTimeField()

    class Meta:
        db_table = table(SCHEMA, "live_certificates")
        constraints = [
            models.UniqueConstraint(fields=["attendee", "kind", "part_no"], name="uq_live_cert_part"),
        ]
        indexes = [models.Index(fields=["org", "cohort"], name="ix_live_cert_cohort")]


# ================================================================ B2C: personal live seats


class PersonalLiveSeat(BaseModel):
    """One individual (no company) booked into a live intake. Same plan as a company seat:
    a deposit at booking, then instalments counted from the intake start. Joining a running
    intake (before its middle) pays any instalments already due in the same checkout.
    RLS: the learner reads their own rows; only staff or jobs write."""

    class Status(models.TextChoices):
        PENDING_PAYMENT = "pending_payment", "Waiting for payment"
        ACTIVE = "active", "Attending"
        CANCELLED = "cancelled", "Cancelled"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    cohort = models.ForeignKey(LiveCohort, on_delete=models.PROTECT, related_name="personal_seats")
    course = models.ForeignKey("catalog.Course", on_delete=models.PROTECT, related_name="+")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING_PAYMENT)
    terms = models.JSONField(default=dict)  # the plan when booked (LiveCourseTerms snapshot)
    first_payment_minor = models.PositiveIntegerField(default=0)  # deposit + instalments already due
    currency = models.CharField(max_length=3, default="GBP")
    stripe_session_id = models.CharField(max_length=255, blank=True)
    payment_intent = models.CharField(max_length=255, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)  # also when they joined the intake

    class Meta:
        db_table = table(SCHEMA, "personal_live_seats")
        constraints = [
            models.UniqueConstraint(
                fields=["cohort", "user"], condition=Q(status="active"), name="uq_personal_live_seat"
            ),
        ]
        indexes = [models.Index(fields=["user", "status"], name="ix_pls_user_status")]


class PersonalLiveInstalment(BaseModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Due"
        PAID = "paid", "Paid"

    seat = models.ForeignKey(PersonalLiveSeat, on_delete=models.CASCADE, related_name="instalments")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    sequence = models.PositiveSmallIntegerField()
    amount_minor = models.PositiveIntegerField()
    due_at = models.DateTimeField()
    covers_months = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.PENDING)
    paid_at = models.DateTimeField(null=True, blank=True)
    stripe_session_id = models.CharField(max_length=255, blank=True)

    class Meta:
        db_table = table(SCHEMA, "personal_live_instalments")
        constraints = [
            models.UniqueConstraint(fields=["seat", "sequence"], name="uq_pli_sequence"),
        ]
