"""Pydantic In/Out schemas for the catalog API."""

from datetime import datetime
from uuid import UUID

from ninja import Schema

from .programme_schemas import CatalogueCourseProgramme, CatalogueOutlineOut


class CategoryOut(Schema):
    id: UUID
    slug: str
    name: str
    icon: str
    description: str | None
    image_url: str = ""
    overview: str = ""
    in_catalogue: bool = False


class PriceOut(Schema):
    currency: str
    exponent: int
    free: bool
    list_minor: int | None = None
    sale_minor: int | None = None  # set during a site-wide sale


class InstructorBrief(Schema):
    bio: str = ""
    role: str = ""
    id: UUID
    name: str
    headline: str = ""
    avatar_url: str = ""
    slug: str | None = None


class CourseCard(Schema):
    show_on_home: bool = True
    id: UUID
    slug: str
    title: str
    subtitle: str
    thumbnail_url: str
    level: str
    category: str | None
    rating_avg: float
    rating_count: int
    student_count: int
    lecture_count: int
    total_duration_sec: int
    instructors: list[str]
    price: PriceOut | None  # None: not sold individually (e.g. company course)
    # Delivery from corporate offerings and reviewed recording sources.
    delivery: list[str] = []
    recording_year: int | None = None
    instructor_avatars: list[str] = []
    catalogue_only: bool = False
    provider: str = ""
    academic_level: str = ""
    study_duration: str = ""
    study_format: str = ""


class CoursePage(Schema):
    items: list[CourseCard]
    next_cursor: str | None
    total: int | None = None  # on the first page only ("1,248 courses")


class CatalogStatsOut(Schema):
    """Real headline figures for the public home page (no hard-coded marketing numbers).

    `enrollments` is the sum of each course's denormalised `student_count`; a learner
    enrolled on three courses counts three times. It is not a unique-learner count: that
    would need a distinct user-id aggregation across enrolment rows, which is out of
    scope for this endpoint."""

    enrollments: int
    courses: int
    instructors: int
    rating_avg: float  # rating-count-weighted mean across the catalogue
    rating_count: int


class LectureOut(Schema):
    id: UUID  # the live lecture row's pk — the target_id for token unlock / access checks
    key: UUID
    title: str
    kind: str
    duration_sec: int
    is_preview: bool
    # B2C token monetization (additive). token_price is the price in tokens to unlock this
    # lecture on its own; None means it is not individually sold for tokens.
    token_price: int | None = None
    is_free_preview: bool = False
    excluded_from_subscription: bool = False


class SectionOut(Schema):
    id: UUID
    title: str
    lectures: list[LectureOut]


class ViewerOut(Schema):
    enrollment_id: UUID | None = None
    progress_pct: float | None = None
    in_cart: bool = False
    in_wishlist: bool = False
    is_instructor: bool = False
    plan_access: bool = False  # included in the viewer's active Personal Plan


class CourseDetail(CourseCard):
    certificate_available: bool  # completion issues a certificate, even without CPD
    language: str
    outcomes: list[str]
    description: str
    cpd_hours: float | None
    published_at: datetime | None
    updated_at: datetime
    topics: list[str]
    instructor_profiles: list[InstructorBrief]
    rating_breakdown: dict[str, int]  # {"5": 120, "4": 30, ...}
    sections: list[SectionOut]
    viewer: ViewerOut
    # B2C token monetization (additive). full_course_token_price: tokens to unlock the whole
    # course (None = not sold for tokens). in_subscription: included in the unlimited plan.
    full_course_token_price: int | None = None
    token_pricing_mode: str | None = None
    in_subscription: bool = True
    # How long a cash purchase grants access for, so the learner can see the replay window
    # before buying. None = open-ended access (no expiry configured).
    access_days: int | None = None
    outline: list[CatalogueOutlineOut] = []
    programmes: list[CatalogueCourseProgramme] = []
    outcomes: list[str] = []
    target_audience: list[str] = []


class PlaybackOut(Schema):
    kind: str  # "bunny" | "placeholder"
    url: str | None
    expires_at: int | None
    duration_sec: int


class VideoPartOut(Schema):
    """A named part of a video (a Bunny chapter): from `start` to the next part."""

    title: str
    start: int


class VideoMomentOut(Schema):
    """A key moment the instructor marked in a video (a Bunny moment)."""

    label: str
    timestamp: int


class FacultyMemberOut(Schema):
    website_url: str = ""
    """A public KBC instructor card (photo, role line, bio, LinkedIn)."""

    id: UUID
    slug: str
    name: str
    headline: str
    bio: str
    photo_url: str
    linkedin_url: str
    expertise: list[str]


class CoachCardOut(Schema):
    """A public KBC skills coach card (photo, name, role)."""

    id: UUID
    slug: str
    name: str
    role: str
    photo_url: str
