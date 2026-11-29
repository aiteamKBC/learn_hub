"""Console > Packages: staff manage the B2C cash course-bundles (CashPackage).

A package bundles courses for a direct cash price, reusing existing price storage. Learners buy it
on /packages; on payment each included course becomes a ContentEntitlement(source=cash_package).
This module is the staff CRUD that was missing, so bundles can be created without a seed.
"""

from typing import Literal
from uuid import UUID, uuid4

from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.shortcuts import get_object_or_404
from django.utils.text import slugify
from ninja import Field, Schema
from pydantic import StrictInt

from apps.catalog.models import Course, Lecture
from apps.commerce import pricing
from apps.commerce.models import (
    CashPackage,
    CashPackageCourse,
    CoursePrice,
    Currency,
    PriceTier,
    PriceTierAmount,
)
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


class PackageQuoteOut(Schema):
    currency: str
    exponent: int
    country: str
    amount_minor: int | None
    full_minor: int
    savings_minor: int | None
    savings_bps: int | None
    available: bool
    warning: str | None
    individual: dict[UUID, int]


class ConsolePackageOut(Schema):
    pricing_mode: Literal["fixed", "percentage"]
    discount_bps: int | None
    pricing: PackageQuoteOut | None = None
    pricing_warning: str | None = None
    currency_prices: dict[str, int] = Field(default_factory=dict)
    id: UUID
    name: str
    slug: str
    description: str
    price_tier_id: UUID | None
    price_gbp_minor: int | None
    # Sum of the included courses' own cash prices — lets the UI show the saving, and the
    # server blocks a bundle that costs more than buying the courses separately.
    courses_cash_total_minor: int
    is_active: bool
    course_count: int
    courses: list[ConsolePackageCourseOut]


class ConsolePackageIn(Schema):
    pricing_mode: Literal["fixed", "percentage"] = "fixed"
    discount_bps: int | None = Field(None, ge=1, le=9999, strict=True)
    model_config = {"extra": "forbid"}
    name: str = Field(..., min_length=2, max_length=200)
    description: str = Field("", max_length=4000)
    price_tier_id: UUID | None = None
    gbp_minor: int | None = Field(None, ge=1, le=10**7, strict=True)
    currency_prices: dict[str, StrictInt | None] = Field(default_factory=dict)
    course_ids: list[UUID] = Field(default_factory=list, max_length=500)


class ConsolePackagePatch(Schema):
    pricing_mode: Literal["fixed", "percentage"] | None = None
    discount_bps: int | None = Field(None, ge=1, le=9999, strict=True)
    model_config = {"extra": "forbid"}
    gbp_minor: int | None = Field(None, ge=1, le=10**7, strict=True)
    currency_prices: dict[str, StrictInt | None] | None = None
    name: str | None = Field(None, min_length=2, max_length=200)
    description: str | None = Field(None, max_length=4000)
    price_tier_id: UUID | None = None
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


def _validate_courses(course_ids: list) -> tuple[set, dict]:
    """Require every selected course to be published and sellable."""
    if not course_ids:
        raise ServiceError("no_courses", "Choose at least one published course for this package.")
    ids = set(_eligible().filter(pk__in=course_ids).values_list("id", flat=True))
    if ids != set(course_ids):
        raise ServiceError("invalid_courses", "Some chosen courses are not published and sellable.")
    snapshots = _snapshot_map(ids)
    if len(snapshots) != len(ids):
        raise ServiceError("missing_price", "Every package course needs an active individual purchase price.")
    return ids, snapshots


def _validate_overrides(changes):
    currencies = {c.code: c for c in Currency.objects.filter(code__in=changes, is_active=True)}
    for code, amount in changes.items():
        if code == "GBP" or code not in currencies:
            raise ServiceError("bad_currency", "Custom prices require an active non-GBP currency.")
        if amount is not None:
            if type(amount) is not int or not 1 <= amount <= 10**9:
                raise ServiceError("bad_amount", "Custom prices must be positive minor-unit amounts.")
            if currencies[code].stripe_supported:
                pricing.checkout_amount(amount, code, currency=currencies[code])


def _fixed_price(*, base, source=None, changes=None):
    """Copy on edit, so no shared template or existing reservation is mutated."""
    changes = changes or {}
    _validate_overrides(changes)
    tier = PriceTier.objects.create(name=f"Package-{uuid4().hex}", gbp_minor=base, is_template=False)
    if source:
        PriceTierAmount.objects.bulk_create([
            PriceTierAmount(tier=tier, currency_id=row.currency_id, amount_minor=row.amount_minor,
                            is_locked=row.is_locked, fx_rate=row.fx_rate)
            for row in source.amounts.all()
        ])
    for code, amount in changes.items():
        if amount is None:
            PriceTierAmount.objects.filter(tier=tier, currency_id=code).delete()
        else:
            pricing.set_tier_amount(tier=tier, code=code, amount_minor=amount, lock=True)
    pricing.reprice_tier(tier)
    return tier


def _input_price(body, *, existing=None):
    if body.gbp_minor is not None and body.price_tier_id is not None:
        raise ServiceError("bad_price", "Enter a base price or choose a template, not both.")
    source = existing
    base = body.gbp_minor
    if body.price_tier_id:
        template = get_object_or_404(PriceTier, pk=body.price_tier_id, is_active=True, is_template=True)
        base = template.gbp_minor
    if base is None:
        base = source.gbp_minor if source else None
    if not base or not 1 <= base <= 10**7:
        raise ServiceError("price_required", "Enter a positive GBP price.")
    return base, source


def _mode_config(body, *, existing=None):
    """Validate the effective mode before any price writes, including sparse PATCHes."""
    sent = body.model_fields_set
    mode = body.pricing_mode if "pricing_mode" in sent or existing is None else existing.pricing_mode
    if mode not in ("fixed", "percentage"):
        raise ServiceError("bad_mode", "Choose fixed or percentage pricing.")
    if mode == "percentage":
        if body.gbp_minor is not None or getattr(body, "price_tier_id", None) is not None or body.currency_prices:
            raise ServiceError("bad_price", "Percentage packages cannot have fixed prices or currency overrides.")
        discount = body.discount_bps if "discount_bps" in sent else (
            existing.discount_bps if existing and existing.pricing_mode == "percentage" else None
        )
        if type(discount) is not int or not 1 <= discount <= 9999:
            raise ServiceError("bad_discount", "Enter a discount from 0.01% to 99.99%.")
        return mode, discount
    if body.discount_bps is not None:
        raise ServiceError("bad_price", "Fixed packages cannot also apply a percentage discount.")
    return mode, None


class PackagePreviewIn(Schema):
    pricing_mode: Literal["fixed", "percentage"] = "fixed"
    discount_bps: int | None = Field(None, ge=1, le=9999, strict=True)
    model_config = {"extra": "forbid"}
    package_id: UUID | None = None
    course_ids: list[UUID] = Field(..., min_length=1, max_length=500)
    gbp_minor: int | None = Field(None, ge=1, le=10**7, strict=True)
    currency_prices: dict[str, StrictInt | None] = Field(default_factory=dict)
    currency: str = Field("GBP", pattern="^[A-Z]{3}$")
    country: str = Field("", pattern="^([A-Z]{2})?$")


@router.post("/packages/preview", response=PackageQuoteOut)
def preview_package(request, body: PackagePreviewIn):
    staff(request)
    mode, discount = _mode_config(body)
    ids, _ = _validate_courses(body.course_ids)
    _validate_overrides(body.currency_prices)
    pkg = get_object_or_404(CashPackage.objects.select_related("price_tier"), pk=body.package_id) if body.package_id else None
    return pricing.quote_package(ids, body.currency, tier=pkg.price_tier if pkg and mode == "fixed" else None,
                                 mode=mode, discount_bps=discount, gbp_minor=body.gbp_minor, overrides=body.currency_prices, country=body.country,
                                 comparison_only=mode == "fixed" and body.gbp_minor is None)


def _set_courses(pkg: CashPackage, ids: set, snapshots: dict) -> None:
    """Change membership without rewriting retained allocation-reference snapshots."""
    CashPackageCourse.objects.filter(package=pkg).exclude(course_id__in=ids).delete()
    have = {r.course_id: r for r in CashPackageCourse.objects.filter(package=pkg)}
    to_create = []
    for cid in ids:
        snap = snapshots.get(cid, 0)
        if cid not in have:
            to_create.append(CashPackageCourse(package=pkg, course_id=cid, snapshot_gbp_minor=snap))
    if to_create:
        CashPackageCourse.objects.bulk_create(to_create)


def _row(pkg: CashPackage) -> dict:
    courses = list(
        CashPackageCourse.objects.filter(package=pkg)
        .select_related("course", "course__category")
    )
    calculated, warning = None, None
    try:
        ids = [item.course_id for item in courses]
        if not ids or _eligible().filter(pk__in=ids).count() != len(ids):
            raise ServiceError("invalid_courses", "Some package courses are no longer available for individual purchase.")
        calculated = pricing.quote_package(ids, "GBP", tier=pkg.price_tier, mode=pkg.pricing_mode, discount_bps=pkg.discount_bps, country="")
    except ServiceError as exc:
        warning = exc.message
    current = calculated["individual"] if calculated else {}
    return {
        "pricing_mode": pkg.pricing_mode,
        "discount_bps": pkg.discount_bps,
        "pricing": calculated,
        "pricing_warning": warning,
        "currency_prices": dict(pkg.price_tier.amounts.filter(is_locked=True).exclude(currency_id="GBP").values_list("currency_id", "amount_minor")) if pkg.price_tier_id else {},
        "id": pkg.id,
        "name": pkg.name,
        "slug": pkg.slug,
        "description": pkg.description,
        "price_tier_id": pkg.price_tier_id,
        "price_gbp_minor": pkg.price_tier.gbp_minor if pkg.price_tier_id else (calculated["amount_minor"] if calculated else None),
        "courses_cash_total_minor": calculated["full_minor"] if calculated else 0,
        "is_active": pkg.is_active,
        "course_count": len(courses),
        "courses": [_course_row(item.course, current.get(item.course_id, 0)) for item in courses],
    }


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
    mode, discount = _mode_config(body)
    ids, snapshots = _validate_courses(body.course_ids)
    tier = None
    if mode == "fixed":
        base, source = _input_price(body)
        tier = _fixed_price(base=base, source=source, changes=body.currency_prices)
    pricing.quote_package(ids, "GBP", tier=tier, mode=mode, discount_bps=discount, country="")
    pkg = CashPackage.objects.create(
        name=html.plain(body.name, 200),
        slug=_unique_slug(body.name),
        description=html.plain(body.description, 4000),
        price_tier=tier,
        pricing_mode=mode,
        discount_bps=discount,
        is_active=True,
        created_by=request.user,
    )
    _set_courses(pkg, ids, snapshots)
    audit_request(
        request,
        "cash_package.create",
        "cash_package",
        pkg.id,
        {"name": pkg.name, "price_tier_id": str(tier.id) if tier else None, "pricing_mode": mode, "discount_bps": discount, "course_ids": len(ids)},
    )
    return {"id": pkg.id}


@router.patch("/packages/{package_id}", response=ConsoleOkOut)
@transaction.atomic
def update_package(request, package_id: UUID, body: ConsolePackagePatch):
    staff(request)
    # Lock only the package: the nullable price-tier join cannot be FOR UPDATE on PostgreSQL.
    pkg = get_object_or_404(CashPackage.objects.select_for_update(of=("self",)).select_related("price_tier"), pk=package_id)
    sent = body.dict(exclude_unset=True)

    mode, discount = _mode_config(body, existing=pkg)
    tier = pkg.price_tier if mode == "fixed" else None
    pricing_changed = any(key in sent for key in ("pricing_mode", "discount_bps", "gbp_minor", "currency_prices", "price_tier_id"))
    if mode == "fixed" and pricing_changed:
        if any(sent.get(key) is None for key in ("gbp_minor", "currency_prices", "price_tier_id") if key in sent):
            raise ServiceError("bad_price", "Fixed price fields cannot be null.")
        base, source = _input_price(body, existing=tier)
        tier = _fixed_price(base=base, source=source, changes=body.currency_prices)
    # Deactivation always works, including after a constituent becomes unavailable.
    ids, snapshots = None, None
    if sent.get("course_ids") is not None:
        ids, snapshots = _validate_courses(sent["course_ids"])
    elif pricing_changed or sent.get("is_active") is True:
        _validate_courses(list(CashPackageCourse.objects.filter(package=pkg).values_list("course_id", flat=True)))

    if sent.get("name") is not None:
        pkg.name = html.plain(sent["name"], 200)
    if sent.get("description") is not None:
        pkg.description = html.plain(sent["description"], 4000)
    if pricing_changed or ids is not None:
        quote_ids = ids if ids is not None else list(CashPackageCourse.objects.filter(package=pkg).values_list("course_id", flat=True))
        pricing.quote_package(quote_ids, "GBP", tier=tier, mode=mode, discount_bps=discount, country="")
    pkg.price_tier = tier
    pkg.pricing_mode = mode
    pkg.discount_bps = discount
    if sent.get("is_active") is not None:
        pkg.is_active = sent["is_active"]
    pkg.save()
    if ids is not None:
        _set_courses(pkg, ids, snapshots)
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
