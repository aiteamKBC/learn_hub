"""Public catalog: browse, search and course pages. Works signed out; signed in, the
course page also says what the viewer has (enrolled, in cart, wishlisted)."""

from typing import Literal

from django.db.models import (
    BooleanField,
    Case,
    Count,
    DecimalField,
    Exists,
    F,
    IntegerField,
    OuterRef,
    Prefetch,
    Q,
    Subquery,
    Sum,
    Value,
    When,
)
from django.db.models.expressions import RawSQL
from django.db.models.functions import Coalesce
from ninja import Field, Query, Router, Schema

from apps.commerce import pricing
from core import cursor
from core.errors import ServiceError
from core.money import request_currency

from . import lms_catalog, media, programmes, recordings, selectors
from .access_duration import for_course as course_access_duration
from .cache import cached
from .models import Course, CourseInstructor, Lecture, RecordingSource
from .programme_api import router as programme_router
from .schemas import (
    CatalogStatsOut,
    CategoryOut,
    CoachCardOut,
    CourseCard,
    CourseDetail,
    CoursePage,
    FacultyMemberOut,
    PlaybackOut,
)


def _require(obj, message="Not found."):
    """One error shape for public lookups: a missing course/lecture raises the standard
    ServiceError envelope, not Django's bare {"detail": ...} 404."""
    if obj is None:
        raise ServiceError("not_found", message, status=404)
    return obj


router = Router(tags=["catalog"])


@router.get("/lms-covers/{source_id}", response={200: bytes, 302: None})
def lms_course_cover(request, source_id: str):
    from uuid import UUID

    from .lms_covers import redirect
    from .lms_models import LmsCourse

    try:
        identity = UUID(source_id)
    except ValueError:
        raise ServiceError("not_found", "This course image is unavailable.", status=404) from None
    row = LmsCourse.objects.filter(pk=identity, source_present=True).first()
    allowed = bool(
        row
        and not row.archived_at
        and (row.is_public or (row.mapping_info or {}).get("catalogue_preview") is True)
    )
    if row and not allowed and request.user.is_authenticated:
        from apps.learning.lms_models import LmsAccess

        allowed = LmsAccess.objects.filter(user=request.user, source_course=row, status="active").exists()
    if not allowed:
        raise ServiceError("not_found", "This course image is unavailable.", status=404)
    return redirect(row)


@router.get("/instructors", response=list[FacultyMemberOut])
def faculty_list(request, placement: Literal["directory", "home"] = "directory"):
    """The KBC faculty for the public instructors page and the home page section."""
    from . import faculty

    return [faculty.as_card(p) for p in faculty.public_faculty(home=placement == "home")]


@router.get("/instructors/{slug}/photo", response={200: bytes, 302: None})
def faculty_photo(request, slug: str):
    from . import faculty

    return faculty.photo_redirect(slug, preview=bool(request.user.is_authenticated and request.user.is_staff))


@router.get("/instructors/{slug}", response=FacultyMemberOut)
def faculty_detail(request, slug: str):
    from . import faculty

    return faculty.as_card(faculty.public_profile(slug))


@router.get("/coaches", response=list[CoachCardOut])
def coach_list(request):
    """The KBC skills coaches for the public co-instructors page."""
    from . import faculty

    return [faculty.as_coach(p) for p in faculty.public_coaches()]


@router.get("/coaches/{slug}/photo", response={200: bytes, 302: None})
def coach_photo(request, slug: str):
    from . import faculty

    return faculty.coach_photo_redirect(slug)


router.add_router("", programme_router)

SORTS = {  # name -> (field, cursor cast)
    "newest": "published_at",
    "popular": "student_count",
    "rating": "rating_avg",
}


class CourseFilters(Schema):
    q: str | None = None
    # where `q` looks: course titles, instructor names or topics (category).
    # Left empty, `q` is the broad full-text search.
    search_in: Literal["courses", "instructors", "topics"] | None = None
    category: str | None = None
    programme: str | None = None
    level: str | None = None
    price: str | None = None  # "free" | "paid"
    rating: float | None = Field(None, ge=0, le=5)  # minimum average rating
    sort: str = "popular"
    featured: bool = False
    # recorded | live: only courses the platform admin offers that way (a course can be both)
    delivery: Literal["recorded", "live", "both"] | None = None
    currency: str | None = None
    cursor: str | None = None
    limit: int = 24


def _public():
    rows = (
        Course.objects.select_related("catalogue_entry")
        .filter(deleted_at__isnull=True, owner_org_id__isnull=True)
        .filter(programmes.listable())
        .filter(Q(recording_source__isnull=True) | Q(recording_source__reviewed_at__isnull=False))
    )
    rows = rows.filter(programmes.lms_listing())
    return rows.filter(catalogue_entry__isnull=False) if programmes.kbc_only() else rows


def _instructor_names():
    links = (
        CourseInstructor.objects.filter(is_visible=True)
        .select_related("user", "user__instructor_profile")
        .order_by("position")
    )
    return Prefetch("instructor_links", queryset=links, to_attr="visible_instructors")


def _offerings():
    """Active ways a course is offered (recorded / live), set by the platform admin in
    Console > Company packages. Late import: corporate builds on the catalogue."""
    from apps.corporate.models import CorporateOffering

    return CorporateOffering.objects.filter(is_active=True)


def _recorded_ids():
    """Courses companies can buy as recorded seats (priced, not switched off by the admin)."""
    from apps.corporate.offerings import recorded_course_prices

    return recorded_course_prices().values("course_id")


def _cards(courses: list[Course], currency: dict, quotes: dict | None = None) -> list[dict]:
    """Price every course on the page with ONE quote (4 queries for any page size, plus
    one for how each is offered). Callers that already priced the courses pass quotes in."""
    if quotes is None:
        quotes = (
            pricing.quote([c.id for c in courses], currency["code"], resolved_currency=currency)
            if courses
            else {}
        )
    delivery: dict = {}
    sources = recordings.sources_for(courses)
    entries = programmes.entries_for(courses)
    lms_materials = lms_catalog.public_deliveries(courses)
    previews = lms_catalog.preview_deliveries([c for c in courses if c.id not in lms_materials])
    if courses:
        ids = [c.id for c in courses]
        for cid in _recorded_ids().filter(course_id__in=ids).values_list("course_id", flat=True):
            delivery.setdefault(cid, set()).add("recorded")
        for cid in (
            _offerings().filter(course_id__in=ids, delivery_type="live").values_list("course_id", flat=True)
        ):
            delivery.setdefault(cid, set()).add("live")
    out = []
    for c in courses:
        q = quotes.get(c.id)
        source = sources.get(c.id)
        entry = entries.get(c.id)
        info = programmes.entry_info(entry, c) if entry else {}
        if c.id in previews and not (c.status == "published" and c.live_version_id):
            # An LMS preview is information only until the course is fully published.
            info = {"provider": "", "academic_level": "", "study_duration": "", "study_format": "", **info,
                    "catalogue_only": True}  # fmt: skip
        if info.get("catalogue_only"):
            q = None
        if source and source.reviewed_at:
            delivery.setdefault(c.id, set()).add("recorded")
        out.append({
            "id": c.id, "slug": c.slug, "title": c.title, "subtitle": c.subtitle,
            "thumbnail_url": c.thumbnail_url or (recordings.image_url(source, "cover") if source else ""),
            "level": c.level, "category": c.category.name if c.category_id else None,
            "rating_avg": float(c.rating_avg), "rating_count": c.rating_count, "student_count": c.student_count,
            "lecture_count": c.lecture_count, "total_duration_sec": c.total_duration_sec,
            "instructors": ([source.presenter_name] if source and source.presenter_name and not getattr(c, "visible_instructors", []) else
                            [i.user.full_name for i in getattr(c, "visible_instructors", [])]),
            "price": {"currency": currency["code"], "exponent": currency["exponent"], **q} if q else None,
            "delivery": sorted(delivery.get(c.id, ())),
            "recording_year": source.recording_year if source else None,
            "instructor_avatars": ([recordings.image_url(source, "presenter")] if source and source.presenter_name and not getattr(c, "visible_instructors", []) else
                                   [i.user.avatar_url for i in getattr(c, "visible_instructors", [])]),
            **info,
        })  # fmt: skip
    return [
        lms_catalog.overlay(card, lms_materials.get(card["id"]) or previews.get(card["id"])) for card in out
    ]


@router.get("/categories", response=list[CategoryOut], auth=None)
@cached("categories")
def categories(request):
    return programmes.visible_categories().filter(parent__isnull=True).order_by("sort_order", "name")


@router.get("/stats", response=CatalogStatsOut, auth=None)
def stats(request):
    """Real marketplace headline figures for the public home page, derived from the live
    catalogue only (no hard-coded numbers). Includes reviewed external lecturers."""
    pub = _public()
    agg = pub.aggregate(
        courses=Count("id", distinct=True),
        # `student_count` is denormalised per course, so a learner on three courses is
        # counted three times. That is an enrolment total, not a unique-learner count.
        enrollments=Coalesce(Sum("student_count"), 0),
        rating_total=Coalesce(Sum("rating_count"), 0),
        weighted=Coalesce(
            Sum(
                F("rating_avg") * F("rating_count"),
                output_field=DecimalField(max_digits=18, decimal_places=2),
            ),
            Value(0, output_field=DecimalField(max_digits=18, decimal_places=2)),
        ),
    )
    accounts = list(
        CourseInstructor.objects.filter(is_visible=True, course__in=pub)
        .values_list("user_id", "user__full_name")
        .distinct()
    )
    account_names = {recordings.name_key(name) for _, name in accounts if name.strip()}
    external_names = {
        recordings.name_key(name)
        for name in RecordingSource.objects.filter(course__in=pub, reviewed_at__isnull=False)
        .exclude(presenter_name="")
        .values_list("presenter_name", flat=True)
    }
    instructors = len(accounts) + len(external_names - account_names)
    rating_count = agg["rating_total"] or 0
    rating_avg = round(float(agg["weighted"]) / rating_count, 2) if rating_count else 0.0
    return {
        "enrollments": agg["enrollments"] or 0,
        "courses": agg["courses"] or 0,
        "instructors": instructors,
        "rating_avg": rating_avg,
        "rating_count": rating_count,
    }


@router.get("/courses", response=CoursePage, auth=None)
@cached("courses")
def list_courses(request, f: Query[CourseFilters]):
    """Browse and search. Search ranks by relevance (full-text index); browsing pages by
    keyset on the chosen sort."""
    limit = max(1, min(f.limit, 60))
    currency = request_currency(request, f.currency)
    qs = _public().select_related("category").prefetch_related(_instructor_names())
    if f.featured:
        from .lms_models import LmsCourse

        placements = LmsCourse.objects.filter(
            course_id=OuterRef("pk"),
            is_public=True,
            featured=True,
            source_present=True,
            archived_at__isnull=True,
        ).order_by("sort_order", "id")
        qs = qs.annotate(home_order=Subquery(placements.values("sort_order")[:1])).filter(
            home_order__isnull=False
        )
    if f.category:
        qs = qs.filter(category__slug=f.category)
    if f.programme:
        from .models import LearningPathItem

        programme_courses = LearningPathItem.objects.filter(
            path__slug=f.programme,
            path__status="published",
            path__owner_org_id__isnull=True,
            path__programme__isnull=False,
        ).values("course_id")
        qs = qs.filter(pk__in=programme_courses)
    if f.level:
        qs = qs.filter(level=f.level)
    if f.price == "free":
        qs = qs.filter(price__is_free=True)
    elif f.price == "paid":
        qs = qs.filter(price__is_free=False)
    if f.rating:
        qs = qs.filter(rating_avg__gte=f.rating)
    # each tab is exclusive: recorded only, live only, or both together
    if f.delivery:
        live = Exists(_offerings().filter(course_id=OuterRef("pk"), delivery_type="live"))
        recorded = Q(pk__in=_recorded_ids()) | Q(recording_source__reviewed_at__isnull=False)
        if f.delivery == "recorded":
            qs = qs.filter(recorded).exclude(live)
        elif f.delivery == "live":
            qs = qs.filter(live).exclude(recorded)
        else:
            qs = qs.filter(recorded).filter(live)

    if f.q and f.q.strip() and f.search_in:
        term = f.q.strip()[:100]
        if f.search_in == "instructors":
            names = CourseInstructor.objects.filter(course_id=OuterRef("pk"), is_visible=True)
            qs = qs.filter(
                Q(Exists(names.filter(user__full_name__icontains=term)))
                | Q(recording_source__presenter_name__icontains=term)
            )
            starts = Q(Exists(names.filter(user__full_name__istartswith=term))) | Q(
                recording_source__presenter_name__istartswith=term
            )
        elif f.search_in == "topics":
            qs = qs.filter(category__name__icontains=term)
            starts = Q(category__name__istartswith=term)
        else:
            qs = qs.filter(title__icontains=term)
            starts = Q(title__istartswith=term)
        first = Case(When(starts, then=Value(0)), default=Value(1), output_field=IntegerField())
        offset = int((cursor.decode(f.cursor, 1) or [0])[0])
        total = qs.count() if not offset else None
        rows = list(qs.annotate(first=first).order_by("first", "title", "id")[offset : offset + limit + 1])
        nxt = cursor.encode(offset + limit) if len(rows) > limit else None
        return {"items": _cards(rows[:limit], currency), "next_cursor": nxt, "total": total}

    if f.q and f.q.strip():
        term = f.q.strip()[:100]
        tsq = "websearch_to_tsquery('english', %s)"
        qs = qs.annotate(
            rank=RawSQL(f'ts_rank("catalog"."courses".search, {tsq})', (term,)),  # noqa: S611 - parameterised
            matches=RawSQL(f'"catalog"."courses".search @@ {tsq}', (term,), output_field=BooleanField()),  # noqa: S611
        ).filter(
            Q(matches=True)
            | Q(title__trigram_similar=term)
            # partial words, so the live search finds "health" from "heal" or even "h"
            | Q(title__icontains=term)
            | Q(subtitle__icontains=term)
            | Q(category__name__icontains=term)
            | Q(recording_source__presenter_name__icontains=term)
            | Exists(
                CourseInstructor.objects.filter(
                    course_id=OuterRef("pk"), is_visible=True, user__full_name__icontains=term
                )
            )
        )
        offset = int((cursor.decode(f.cursor, 1) or [0])[0])
        if offset > 240:
            raise ServiceError("too_deep", "Refine your search to see more results.")
        total = qs.count() if not offset else None
        rows = list(qs.order_by("-rank", "-student_count", "-id")[offset : offset + limit + 1])
        nxt = cursor.encode(offset + limit) if len(rows) > limit else None
        return {"items": _cards(rows[:limit], currency), "next_cursor": nxt, "total": total}

    if f.featured:
        after = cursor.decode(f.cursor, 2)
        total = qs.count() if not after else None
        if after:
            value, last_id = after
            qs = qs.filter(Q(home_order__gt=value) | Q(home_order=value, id__gt=last_id))
        rows = list(qs.order_by("home_order", "id")[: limit + 1])
        page = rows[:limit]
        nxt = cursor.encode(page[-1].home_order, page[-1].pk) if len(rows) > limit else None
        return {"items": _cards(page, currency), "next_cursor": nxt, "total": total}
    field = SORTS.get(f.sort, "student_count")
    after = cursor.decode(f.cursor, 2)
    qs = qs.filter(**{f"{field}__isnull": False}).order_by(F(field).desc(), "-id")
    total = qs.count() if not after else None
    if after:
        value, last_id = after
        qs = qs.filter(Q(**{f"{field}__lt": value}) | Q(**{field: value, "id__lt": last_id}))
    rows = list(qs[: limit + 1])
    page = rows[:limit]
    nxt = cursor.encode(getattr(page[-1], field), page[-1].id) if len(rows) > limit else None
    return {"items": _cards(page, currency), "next_cursor": nxt, "total": total}


def _plan_covers(user, course) -> bool:
    """True when the learner's live personal plan includes this course (the plan's own
    course list when it has one, otherwise the course's "in subscription" flag)."""
    from apps.commerce.models import Subscription
    from apps.commerce.services import plan_covers

    sub = (
        Subscription.objects.filter(
            user=user,
            org__isnull=True,
            plan__audience="personal",
            plan__kind="unlimited_b2c",
            status__in=["trialing", "active"],
        )
        .select_related("plan")
        .order_by("-current_period_end")
        .first()
    )
    return sub is not None and plan_covers(sub.plan, course)


@router.get("/courses/{slug}", response=CourseDetail, auth=None)
def course_detail(request, slug: str, currency: str | None = None):
    """The course landing page. A company's private course is visible only inside that
    company (RLS), so a guessed slug just returns 404."""
    course = _require(
        Course.objects.select_related("category", "live_version", "cash_price_tier", "catalogue_entry")
        .prefetch_related(_instructor_names(), "topics")
        .filter(slug=slug, deleted_at__isnull=True)
        .filter(programmes.listable())
        .filter(Q(recording_source__isnull=True) | Q(recording_source__reviewed_at__isnull=False))
        .filter(programmes.lms_listing())
        .first(),
        "Course not found.",
    )
    cur = request_currency(request, currency)
    card = _cards([course], cur)[0]
    if course.owner_org_id is not None:
        card["price"] = None
    sections = [
        {"id": s.id, "title": s.title, "lectures": [
            {"id": lec.id, "key": lec.lecture_key, "title": lec.title, "kind": lec.kind,
             "duration_sec": lec.duration_sec, "is_preview": lec.is_preview,
             "token_price": lec.token_price, "is_free_preview": lec.is_free_preview,
             "excluded_from_subscription": lec.excluded_from_subscription} for lec in s.lectures.all()]}
        for s in (selectors.curriculum(course.live_version) if course.live_version_id else [])
    ]  # fmt: skip
    from apps.engagement.models import Review

    breakdown = {str(r["rating"]): r["n"] for r in Review.objects.filter(course=course, status="published")
                 .values("rating").annotate(n=Count("id"))}  # fmt: skip
    viewer = {}
    user = request.user
    if user.is_authenticated:
        from apps.commerce.models import CartItem, WishlistItem
        from apps.learning.models import Enrollment

        e = (
            # personal access counts in every workspace; company access only in that company
            Enrollment.objects.filter(Q(org__isnull=True) | Q(org_id=getattr(request, "org_id", None)),
                                      user=user, course=course, status__in=["active", "completed"])
            .order_by(F("org_id").desc(nulls_last=True)).values("id", "progress_pct").first()
        )  # fmt: skip
        viewer = {
            "enrollment_id": e["id"] if e else None,
            "progress_pct": float(e["progress_pct"]) if e else None,
            "in_cart": CartItem.objects.filter(user=user, course=course).exists(),
            "in_wishlist": WishlistItem.objects.filter(user=user, course=course).exists(),
            "is_instructor": any(i.user_id == user.id for i in course.visible_instructors),
            "plan_access": bool(
                not card.get("catalogue_only")
                and not e
                and course.owner_org_id is None
                and _plan_covers(user, course)
            ),
        }
    profiles = []
    for link in course.visible_instructors:
        p = getattr(link.user, "instructor_profile", None)
        profiles.append({"id": link.user_id, "name": link.user.full_name, "avatar_url": link.user.avatar_url,
                         "headline": p.headline if p else "", "bio": p.bio if p else "", "slug": p.public_slug if p and p.status == "approved" and link.user.is_active else None})  # fmt: skip
    source = recordings.sources_for([course]).get(course.id)
    material = lms_catalog.public_deliveries([course]).get(course.id)
    from .lms_course_setup import role_map

    roles = role_map(material)
    for profile in profiles:
        profile["role"] = roles.get(str(profile["id"]), "instructor")
    if source and source.presenter_name and not profiles:
        profiles = [
            {
                "id": source.id,
                "name": source.presenter_name,
                "avatar_url": recordings.image_url(source, "presenter"),
                "headline": "",
                "slug": None,
            }
        ]
    from apps.commerce import conversion

    if material and material.lecturer_name and not profiles:
        profiles = [
            {
                "id": material.pk,
                "name": material.lecturer_name,
                "avatar_url": material.lecturer_image_url,
                "headline": "",
                "slug": None,
            }
        ]

    try:
        derived_token_price = conversion.course_token_price(course)
    except conversion.NoTokenRate:
        derived_token_price = None
    reviewed_lms_tokens = bool(material and material.mapping_info.get("token_policy"))
    if reviewed_lms_tokens:
        from apps.learning.lms_token_sales import owned_access

        from .lms_token_campaigns import quote

        _, selected = owned_access(request.user, material.pk)
        terms = quote(material, request.user, selected)
        derived_token_price = terms["price"] if terms else None
    from .models import LearningPathItem

    entry = programmes.entries_for([course]).get(course.id)
    outline = entry.outline if entry else []
    if material and material.published_revision_id:
        from apps.learning.lms_services import content_outline

        source_outline = content_outline(material, material.published_revision)
        outline = [
            {
                "title": week["title"],
                "description": ", ".join(
                    c["title"] for c in source_outline["components"] if c["week_id"] == week["id"]
                ),
            }
            for week in source_outline["weeks"]
        ]
    memberships = LearningPathItem.objects.filter(
        course=course,
        path__status="published",
        path__owner_org_id__isnull=True,
        path__programme__isnull=False,
    ).select_related("path")
    return {
        **card, "description": (material.overview if material and material.overview else course.description), "cpd_hours": float(course.cpd_hours) if course.cpd_hours else None,
        "published_at": course.published_at, "updated_at": course.updated_at,
        "topics": [t.name for t in course.topics.all()], "instructor_profiles": profiles,
        "rating_breakdown": breakdown, "sections": sections, "viewer": viewer,
        "full_course_token_price": derived_token_price,
        "reviewed_lms_token_pricing": reviewed_lms_tokens,
        "token_pricing_mode": course.token_pricing_mode, "in_subscription": course.in_subscription,
        "access_days": course.access_days,
        "access_duration": course_access_duration(course),
        "outline": outline,
        "programmes": [{"slug":item.path.slug,"title":item.path.title} for item in memberships],
        "outcomes": course.outcomes,
        "target_audience": course.target_audience,
    }  # fmt: skip


@router.get("/courses/{slug}/source-images/{kind}", response=bytes, auth=None)
def recording_source_image(request, slug: str, kind: Literal["cover", "presenter"]):
    fields = ("cover_image", "cover_mime") if kind == "cover" else ("presenter_image", "presenter_mime")
    source = _require(
        RecordingSource.objects.only(*fields).filter(course__in=_public(), course__slug=slug).first(),
        "Image not found.",
    )
    return recordings.image_response(source, kind)


@router.get("/courses/{slug}/related", response=list[CourseCard], auth=None)
def related_courses(request, slug: str, currency: str | None = None):
    """Suggest other published courses by shared category first, then shared topics.

    These are catalog relationships, not generated recommendations: every result shares
    the course category or at least one explicit topic with the course being viewed.
    """
    course = _require(
        Course.objects.select_related("category")
        .prefetch_related("topics")
        .filter(slug=slug, deleted_at__isnull=True)
        .filter(programmes.listable())
        .filter(Q(recording_source__isnull=True) | Q(recording_source__reviewed_at__isnull=False))
        .filter(programmes.lms_listing())
        .first(),
        "Course not found.",
    )
    topic_ids = [topic.id for topic in course.topics.all()]
    related_to = Q()
    if course.category_id:
        related_to |= Q(category_id=course.category_id)
    if topic_ids:
        related_to |= Q(topics__id__in=topic_ids)
    if not course.category_id and not topic_ids:
        return []

    qs = (
        _public()
        .filter(related_to)
        .exclude(pk=course.pk)
        .annotate(
            matching_topics=Count("topics", filter=Q(topics__id__in=topic_ids), distinct=True),
            same_category=(
                Case(
                    When(category_id=course.category_id, then=Value(1)),
                    default=Value(0),
                    output_field=IntegerField(),
                )
                if course.category_id
                else Value(0)
            ),
        )
        .select_related("category")
        .prefetch_related(_instructor_names())
        .order_by("-same_category", "-matching_topics", "-rating_avg", "-student_count", "title", "id")[:8]
    )
    currency_info = request_currency(request, currency)
    return _cards(list(qs), currency_info)


@router.get("/courses/{slug}/preview/{lecture_key}", response=PlaybackOut, auth=None)
def preview(request, slug: str, lecture_key: str):
    """Free sample lectures play without enrolling."""
    lecture = _require(
        Lecture.objects.select_related("video__library")
        .filter(
            version__course__slug=slug, version__course__live_version=F("version"), lecture_key=lecture_key,
            is_preview=True, kind="video",
        )
        .filter(Q(version__course__recording_source__isnull=True) | Q(
            version__course__recording_source__reviewed_at__isnull=False,
            version__course__status="published", version__course__deleted_at__isnull=True,
            version__course__owner_org_id__isnull=True,
        ))
        .first(),
        "Preview not found.",
    )  # fmt: skip
    return media.playback(lecture.video)
