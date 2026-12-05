"""C1 coach add-on: API schemas (names start with ``Coaching`` and are unique)."""

from datetime import datetime
from uuid import UUID

from ninja import Field, Schema


class CoachingCourseRef(Schema):
    id: UUID
    title: str
    slug: str


class CoachingPersonRef(Schema):
    id: UUID
    name: str
    photo_url: str = ""


class CoachingSlotOut(Schema):
    id: UUID
    starts_at: datetime
    ends_at: datetime


class CoachingBookingOut(Schema):
    id: UUID
    starts_at: datetime
    ends_at: datetime
    status: str
    join_url: str = ""  # shown only for a booked, upcoming session
    can_cancel: bool = False
    late_cancel: bool = False  # cancelling now still uses the session


class CoachingPlanSummaryOut(Schema):
    id: UUID
    course: CoachingCourseRef
    coach: CoachingPersonRef | None = None
    status: str
    sessions_total: int
    sessions_left: int
    company: str = ""


class CoachingPlanListOut(Schema):
    items: list[CoachingPlanSummaryOut]


class CoachingPlanDetailOut(CoachingPlanSummaryOut):
    upcoming: list[CoachingBookingOut]
    past: list[CoachingBookingOut]
    open_slots: list[CoachingSlotOut]


class CoachingBookIn(Schema):
    slot_id: UUID


class CoachingMessageIn(Schema):
    body: str = Field(..., min_length=1, max_length=4000)


class CoachingMessageOut(Schema):
    id: UUID
    author: CoachingPersonRef
    mine: bool
    body: str
    created_at: datetime


class CoachingThreadOut(Schema):
    items: list[CoachingMessageOut]


class CoachingOfferOut(Schema):
    """What the course page shows about adding a coach."""

    available: bool
    price_gbp_minor: int = 0
    sessions: int = 0
    plan_id: UUID | None = None  # already has a coach for this course
    can_buy: bool = False  # has the course and no coach yet


class CoachingCheckoutOut(Schema):
    checkout_url: str


class CoachingDoneOut(Schema):
    ok: bool


# ---------------------------------------------------------------- coach side
class CoachingLearnerOut(Schema):
    plan_id: UUID
    learner: CoachingPersonRef
    learner_linkedin_url: str = ""
    course: CoachingCourseRef
    status: str
    progress_pct: float
    last_active_at: datetime | None = None
    sessions_used: int
    sessions_total: int
    next_session_at: datetime | None = None


class CoachingLearnerListOut(Schema):
    is_coach: bool
    items: list[CoachingLearnerOut]


class CoachingLearnerDetailOut(CoachingLearnerOut):
    upcoming: list[CoachingBookingOut]
    past: list[CoachingBookingOut]


class CoachingCoachSlotOut(CoachingSlotOut):
    booked_by: str = ""


class CoachingCoachSlotsOut(Schema):
    items: list[CoachingCoachSlotOut]


# ---------------------------------------------------------------- console
class CoachingOfferAdminOut(Schema):
    course_id: UUID
    enabled: bool
    price_gbp_minor: int | None = None
    sessions: int | None = None


class CoachingOfferAdminIn(Schema):
    enabled: bool
    price_gbp_minor: int = Field(..., ge=1, le=1_000_000)
    sessions: int = Field(..., ge=1, le=50)


class CoachingQueueItemOut(Schema):
    id: UUID
    learner: CoachingPersonRef
    learner_email: str
    course: CoachingCourseRef
    coach: CoachingPersonRef | None = None
    status: str
    source: str
    company: str = ""
    sessions_total: int
    sessions_used: int
    created_at: datetime


class CoachingQueueOut(Schema):
    items: list[CoachingQueueItemOut]
    next_cursor: str | None = None


class CoachingAssignIn(Schema):
    coach_id: UUID


class CoachingCoachChoiceOut(Schema):
    id: UUID
    name: str
    photo_url: str = ""
    learners: int


class CoachingCoachChoicesOut(Schema):
    items: list[CoachingCoachChoiceOut]


class CoachingSlotIn(Schema):
    coach_id: UUID
    starts_at: datetime
    ends_at: datetime
    join_url: str = Field("", max_length=2000)


class CoachingAdminSlotOut(Schema):
    id: UUID
    coach: CoachingPersonRef
    starts_at: datetime
    ends_at: datetime
    join_url: str
    booked_by: str = ""


class CoachingAdminSlotsOut(Schema):
    items: list[CoachingAdminSlotOut]


# ---------------------------------------------------------------- company
class CoachingPoolPersonOut(Schema):
    user_id: UUID
    name: str
    email: str
    plan_status: str = ""  # "" = no coach yet
    coach_name: str = ""


class CoachingPoolOut(Schema):
    course: CoachingCourseRef
    price_gbp_minor: int
    sessions: int
    total: int
    given: int
    left: int
    people: list[CoachingPoolPersonOut]


class CoachingPoolListOut(Schema):
    items: list[CoachingPoolOut]


class CoachingGiveIn(Schema):
    user_id: UUID


class CoachingBuyPlacesIn(Schema):
    quantity: int = Field(..., ge=1, le=500)
