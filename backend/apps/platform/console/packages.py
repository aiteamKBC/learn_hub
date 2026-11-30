"""Console > Packages: one set of courses for learners and companies (CashPackage).

Two optional prices: the personal price (a PriceTier, learners buy every course for
themselves) and the seat price (companies buy seats and pick a course for each one).

A package bundles several courses for a one-off cash price (via a PriceTier). Learners buy it
on /packages; on payment each included course becomes a ContentEntitlement(source=cash_package).
This module is the staff CRUD that was missing, so bundles can be created without a seed.
"""

from uuid import UUID

from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.shortcuts import get_object_or_404
from django.utils.text import slugify
from ninja import Field, Schema

from apps.catalog.models import Course, Lecture
from apps.commerce.models import CashPackage, CashPackageCourse, CoursePrice, PriceTier
from core import html
from core.errors import ServiceError

from ..services import audit_request
from .common import ConsoleIdOut, ConsoleOkOut, router, staff


# ----------------------------------------------------------------------- schemas
class ConsolePackageCourseOut(Schema):
    id: UUID
    title: str
    slug: str
    price_gbp_minor: int
    category: str = ""
    level: str = ""
    lecture_count: int = 0
    duration_sec: int = 0
    thumbnail_url: str = ""
    access_days: int | None = None


class EligibleCoursesOut(Schema):
    items: list[ConsolePackageCourseOut]
    total: int
    page: int
    pages: int


class ConsolePackageOut(Schema):
    id: UUID
    name: str
    slug: str
    description: str
    price_tier_id: UUID | None = None
    price_gbp_minor: int | None = None
    seat_price_minor: int | None = None
    # Sum of the included courses' own cash prices — lets the UI show the saving, and the
    # server blocks a bundle that costs more than buying the courses separately.
    courses_cash_total_minor: int
    is_active: bool
    course_count: int
    courses: list[ConsolePackageCourseOut]


class ConsolePackageIn(Schema):
    name: str = Field(..., min_length=2, max_length=200)
    description: str = Field("", max_length=4000)
    price_tier_id: UUID | None = None
    seat_price_minor: int | None = Field(None, ge=1, le=10_000_000)
    course_ids: list[UUID] = Field(default_factory=list, max_length=500)


class ConsolePackagePatch(Schema):
    name: str | None = Field(None, min_length=2, max_length=200)
    description: str | None = Field(None, max_length=4000)
    price_tier_id: UUID | None = None
    clear_personal_price: bool | None = None
    seat_price_minor: int | None = Field(None, ge=1, le=10_000_000)
    clear_seat_price: bool | None = None
    is_active: bool | None = None
    course_ids: list[UUID] | None = Field(None, max_length=500)


# ----------------------------------------------------------------------- helpers
def _eligible():
    live = Lecture.objects.filter(version_id=OuterRef("live_version_id"), kind=Lecture.Kind.LIVE_SESSION)
    return (
        Course.objects.filter(
            ownership__in=[Course.Ownership.PLATFORM, Course.Ownership.INSTRUCTOR],
            owner_org_id__isnull=True,
            deleted_at__isnull=True,
            status=Course.Status.PUBLISHED,
            live_version__isnull=False,
            price__is_free=False,
            price__tier__isnull=False,
            price__tier__is_active=True,
        )
        .annotate(has_live=Exists(live))
        .filter(has_live=False)
    )


def _course_row(course, price):
    return {
        "id": course.id,
        "title": course.title,
        "slug": course.slug,
        "price_gbp_minor": price,
        "category": course.category.name if course.category else "",
        "level": course.level,
        "lecture_count": course.lecture_count,
        "duration_sec": course.total_duration_sec,
        "thumbnail_url": course.thumbnail_url,
        "access_days": course.access_days,
    }


def _snapshot_map(course_ids) -> dict:
    """Each course's current GBP list price in pence, in ONE query (no N+1). Free/unpriced = 0."""
    rows = CoursePrice.objects.filter(course_id__in=course_ids).select_related("tier")
    return {
        cp.course_id: cp.tier.gbp_minor for cp in rows if not cp.is_free and cp.tier and cp.tier.is_active
    }


def _validate_courses(course_ids: list) -> tuple[list, dict]:
    """Require every selected course to be published and sellable. Keeps the chosen order."""
    if not course_ids:
        raise ServiceError("no_courses", "Choose at least one published course for this package.")
    ids = list(dict.fromkeys(course_ids))
    found = set(_eligible().filter(pk__in=ids).values_list("id", flat=True))
    if found != set(ids):
        raise ServiceError("invalid_courses", "Some chosen courses are not published and sellable.")
    snapshots = _snapshot_map(ids)
    if len(snapshots) != len(ids):
        raise ServiceError("missing_price", "Every package course needs an active cash price tier.")
    return ids, snapshots


def _guard_price(tier: PriceTier | None, snapshots: dict) -> None:
    """A bundle must never cost MORE than buying its courses separately (it'd be pointless)."""
    if tier is None:
        return
    total = sum(snapshots.values())
    if tier.gbp_minor > total:
        raise ServiceError(
            "price_too_high",
            f"Bundle price £{tier.gbp_minor / 100:.2f} is more than buying the courses separately "
            f"(£{total / 100:.2f}). Choose a lower price so the bundle is a saving.",
        )


def _set_courses(pkg: CashPackage, ids, snapshots: dict) -> None:
    """Replace the package's course set and REFRESH every snapshot to today's price (so revenue
    share doesn't drift when a course's price later changes)."""
    CashPackageCourse.objects.filter(package=pkg).exclude(course_id__in=ids).delete()
    have = {r.course_id: r for r in CashPackageCourse.objects.filter(package=pkg)}
    to_create, to_update = [], []
    for pos, cid in enumerate(ids):
        snap = snapshots.get(cid, 0)
        if cid in have:
            row = have[cid]
            if (row.snapshot_gbp_minor, row.position) != (snap, pos):
                row.snapshot_gbp_minor, row.position = snap, pos
                to_update.append(row)
        else:
            to_create.append(
                CashPackageCourse(package=pkg, course_id=cid, snapshot_gbp_minor=snap, position=pos)
            )
    if to_create:
        CashPackageCourse.objects.bulk_create(to_create)
    if to_update:
        CashPackageCourse.objects.bulk_update(to_update, ["snapshot_gbp_minor", "position"])


def _row(pkg: CashPackage) -> dict:
    courses = list(
        CashPackageCourse.objects.filter(package=pkg)
        .select_related("course", "course__category")
        .order_by("position", "course__title")
    )
    return {
        "id": pkg.id,
        "name": pkg.name,
        "slug": pkg.slug,
        "description": pkg.description,
        "price_tier_id": pkg.price_tier_id,
        "price_gbp_minor": pkg.price_tier.gbp_minor if pkg.price_tier else None,
        "seat_price_minor": pkg.seat_price_minor,
        "courses_cash_total_minor": sum(item.snapshot_gbp_minor for item in courses),
        "is_active": pkg.is_active,
        "course_count": len(courses),
        "courses": [_course_row(item.course, item.snapshot_gbp_minor) for item in courses],
    }


def _need_a_price(tier, seat) -> None:
    if tier is None and not seat:
        raise ServiceError("no_price", "Set a personal price, a company seat price, or both.")


def _need_courses(ids: list) -> None:
    if len(ids) < 2:
        raise ServiceError("bad_courses", "A package needs at least two courses.")


def _unique_slug(name: str) -> str:
    base = slugify(name)[:110] or "package"
    slug, i = base, 2
    while CashPackage.objects.filter(slug=slug).exists():
        slug = f"{base}-{i}"[:120]
        i += 1
    return slug


# ----------------------------------------------------------------------- endpoints
@router.get("/packages/eligible-courses", response=EligibleCoursesOut)
def eligible_courses(request, q: str = "", page: int = 1, limit: int = 20):
    staff(request)
    page, limit = max(1, page), min(50, max(1, limit))
    qs = _eligible().select_related("price__tier", "category").order_by("title", "id")
    if q.strip():
        qs = qs.filter(Q(title__icontains=q.strip()) | Q(category__name__icontains=q.strip()))
    total = qs.count()
    rows = qs[(page - 1) * limit : page * limit]
    return {
        "items": [_course_row(c, c.price.tier.gbp_minor) for c in rows],
        "total": total,
        "page": page,
        "pages": max(1, (total + limit - 1) // limit),
    }


@router.get("/packages", response=list[ConsolePackageOut])
def list_packages(request):
    staff(request)
    pkgs = CashPackage.objects.select_related("price_tier").order_by("-is_active", "name")
    return [_row(p) for p in pkgs]


@router.post("/packages", response=ConsoleIdOut)
@transaction.atomic
def create_package(request, body: ConsolePackageIn):
    staff(request)
    tier = get_object_or_404(PriceTier, pk=body.price_tier_id, is_active=True) if body.price_tier_id else None
    _need_a_price(tier, body.seat_price_minor)
    ids, snapshots = _validate_courses(body.course_ids)
    _need_courses(ids)
    _guard_price(tier, snapshots)
    pkg = CashPackage.objects.create(
        name=html.plain(body.name, 200),
        slug=_unique_slug(body.name),
        description=html.plain(body.description, 4000),
        price_tier=tier,
        seat_price_minor=body.seat_price_minor,
        is_active=True,
        created_by=request.user,
    )
    _set_courses(pkg, ids, snapshots)
    audit_request(
        request,
        "cash_package.create",
        "cash_package",
        pkg.id,
        {
            "name": pkg.name,
            "price_tier_id": str(tier.id) if tier else None,
            "seat_price_minor": pkg.seat_price_minor,
            "course_ids": len(ids),
        },
    )
    return {"id": pkg.id}


@router.patch("/packages/{package_id}", response=ConsoleOkOut)
@transaction.atomic
def update_package(request, package_id: UUID, body: ConsolePackagePatch):
    staff(request)
    pkg = get_object_or_404(CashPackage, pk=package_id)
    sent = body.dict(exclude_unset=True)

    # Work out the resulting tier + course set, then guard the price BEFORE saving anything.
    if body.clear_personal_price:
        tier = None
    elif sent.get("price_tier_id"):
        tier = get_object_or_404(PriceTier, pk=sent["price_tier_id"], is_active=True)
    else:
        tier = pkg.price_tier
    if body.clear_seat_price:
        seat = None
    else:
        seat = sent.get("seat_price_minor") or pkg.seat_price_minor
    _need_a_price(tier, seat)
    if sent.get("course_ids") is not None:
        ids, snapshots = _validate_courses(sent["course_ids"])
        _need_courses(ids)
    else:
        ids, snapshots = _validate_courses(
            list(
                CashPackageCourse.objects.filter(package=pkg)
                .order_by("position")
                .values_list("course_id", flat=True)
            )
        )
    _guard_price(tier, snapshots)

    if sent.get("name") is not None:
        pkg.name = html.plain(sent["name"], 200)
    if sent.get("description") is not None:
        pkg.description = html.plain(sent["description"], 4000)
    pkg.price_tier = tier
    pkg.seat_price_minor = seat
    if sent.get("is_active") is not None:
        pkg.is_active = sent["is_active"]
    pkg.save()
    _set_courses(pkg, ids, snapshots)  # also refreshes snapshots to today's prices
    audit_request(
        request,
        "cash_package.update",
        "cash_package",
        pkg.id,
        {k: (len(v) if isinstance(v, list) else str(v)) for k, v in sent.items()},
    )
    return {"ok": True}


@router.delete("/packages/{package_id}", response=ConsoleOkOut)
def delete_package(request, package_id: UUID):
    """Soft delete: deactivate so existing buyers keep their entitlements."""
    staff(request)
    pkg = get_object_or_404(CashPackage, pk=package_id)
    if pkg.is_active:
        pkg.is_active = False
        pkg.save(update_fields=["is_active", "updated_at"])
    audit_request(request, "cash_package.deactivate", "cash_package", pkg.id, {})
    return {"ok": True}
