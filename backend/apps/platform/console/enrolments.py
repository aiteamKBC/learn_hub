"""Console > Enrolments: every personal and company course registration."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from ninja import Field, Schema

from apps.catalog.models import Course
from apps.identity.selectors import learner_accounts
from apps.learning import manual_access
from apps.learning.models import Enrollment
from apps.org.models import Organization, OrgMember
from core import cursor as keyset
from core.errors import ServiceError

from ..services import audit_request
from .common import ConsoleOkOut, clamp, router, staff


class ConsoleEnrolmentKpisOut(Schema):
    total: int
    active: int
    completed: int
    personal: int
    company: int
    cancelled: int


class ConsoleEnrolmentRowOut(Schema):
    id: UUID
    user_id: UUID
    student: str
    email: str
    course_id: UUID
    course: str
    company_id: UUID | None
    company: str | None
    scope: str
    source: str
    source_label: str
    status: str
    progress_pct: float
    enrolled_at: datetime
    last_accessed_at: datetime | None
    completed_at: datetime | None
    access_expires_at: datetime | None


class ConsoleEnrolmentPageOut(Schema):
    items: list[ConsoleEnrolmentRowOut]
    next_cursor: str | None


class ConsoleEnrolmentOptionOut(Schema):
    id: UUID
    label: str
    detail: str = ""


class ConsoleEnrolmentOptionsOut(Schema):
    students: list[ConsoleEnrolmentOptionOut]
    courses: list[ConsoleEnrolmentOptionOut]
    companies: list[ConsoleEnrolmentOptionOut]
    can_override_duration: bool


class ConsoleEnrolmentCreateIn(Schema):
    user_ids: list[UUID] = Field(..., min_length=1, max_length=50)
    course_ids: list[UUID] = Field(..., min_length=1, max_length=20)
    company_id: UUID | None = None
    reason: str = Field(..., min_length=3, max_length=300)
    duration: Literal["default", "custom", "unlimited"] = "default"
    days: int | None = Field(None, ge=1, le=36500)


class ConsoleEnrolmentCreatedOut(Schema):
    created: int
    skipped: int


class ConsoleEnrolmentPatchIn(Schema):
    action: Literal["revoke", "restore"]
    reason: str = Field(..., min_length=3, max_length=300)


class ConsolePickerPageOut(Schema):
    items: list[ConsoleEnrolmentOptionOut]
    next_cursor: str | None


@router.get("/enrolments/picker", response=ConsolePickerPageOut)
def enrolment_picker(request, kind: Literal["students", "courses"], q: str = "",
                     cursor: str | None = None, limit: int = 25):
    staff(request)
    limit = clamp(limit, 50)
    term = q.strip()
    if kind == "students":
        rows = learner_accounts().filter(is_active=True, anonymized_at__isnull=True)
        if term:
            rows = rows.filter(Q(full_name__icontains=term) | Q(email__icontains=term))
    else:
        rows = Course.objects.filter(status="published", deleted_at__isnull=True, live_version__isnull=False)
        if term:
            rows = rows.filter(title__icontains=term)
    after = keyset.decode(cursor, 1)
    if after:
        rows = rows.filter(id__lt=after[0])
    found = list(rows.order_by("-id")[:limit + 1])
    page = found[:limit]
    return {
        "items": [
            {"id": row.id, "label": (row.full_name or row.email) if kind == "students" else row.title,
             "detail": row.email if kind == "students" else f"{row.access_days} days" if row.access_days else "Unlimited"}
            for row in page
        ],
        "next_cursor": keyset.encode(page[-1].id) if len(found) > limit else None,
    }


def _filtered(q: str, status: str, scope: str, source: str, course: UUID | None, company: UUID | None):
    rows = Enrollment.objects.select_related("user", "course", "org").exclude(
        status=Enrollment.Status.SUPERSEDED
    )
    term = q.strip()
    if term:
        rows = rows.filter(
            Q(user__full_name__icontains=term)
            | Q(user__email__icontains=term)
            | Q(course__title__icontains=term)
            | Q(org__name__icontains=term)
        )
    if status:
        if status not in {choice for choice, _ in Enrollment.Status.choices} - {Enrollment.Status.SUPERSEDED}:
            raise ServiceError("bad_status", "Choose a valid enrolment status.")
        rows = rows.filter(status=status)
    if scope == "personal":
        rows = rows.filter(org__isnull=True)
    elif scope == "company":
        rows = rows.filter(org__isnull=False)
    elif scope:
        raise ServiceError("bad_scope", "Choose personal or company enrolments.")
    if source:
        if source not in {choice for choice, _ in Enrollment.Source.choices}:
            raise ServiceError("bad_source", "Choose a valid enrolment source.")
        rows = rows.filter(source=source)
    if course:
        rows = rows.filter(course_id=course)
    if company:
        rows = rows.filter(org_id=company)
    return rows


def _row(enrolment: Enrollment) -> dict:
    return {
        "id": enrolment.id,
        "user_id": enrolment.user_id,
        "student": enrolment.user.full_name or enrolment.user.email,
        "email": enrolment.user.email,
        "course_id": enrolment.course_id,
        "course": enrolment.course.title,
        "company_id": enrolment.org_id,
        "company": enrolment.org.name if enrolment.org_id else None,
        "scope": "company" if enrolment.org_id else "personal",
        "source": enrolment.source,
        "source_label": enrolment.get_source_display(),
        "status": enrolment.status,
        "progress_pct": float(enrolment.progress_pct),
        "enrolled_at": enrolment.enrolled_at,
        "last_accessed_at": enrolment.last_accessed_at,
        "completed_at": enrolment.completed_at,
        "access_expires_at": enrolment.access_expires_at,
    }


@router.get("/enrolments/kpis", response=ConsoleEnrolmentKpisOut)
def enrolment_kpis(request):
    staff(request)
    rows = Enrollment.objects.exclude(status=Enrollment.Status.SUPERSEDED).aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(status=Enrollment.Status.ACTIVE)),
        completed=Count("id", filter=Q(status=Enrollment.Status.COMPLETED)),
        personal=Count("id", filter=Q(org__isnull=True)),
        company=Count("id", filter=Q(org__isnull=False)),
        cancelled=Count("id", filter=Q(status__in=(Enrollment.Status.REVOKED, Enrollment.Status.EXPIRED))),
    )
    return rows


@router.get("/enrolments", response=ConsoleEnrolmentPageOut)
def enrolment_list(
    request,
    q: str = "",
    status: str = "",
    scope: str = "",
    source: str = "",
    course: UUID | None = None,
    company: UUID | None = None,
    cursor: str | None = None,
    limit: int = 25,
):
    staff(request)
    limit = clamp(limit)
    rows = _filtered(q, status, scope, source, course, company)
    after = keyset.decode(cursor, 1)
    if after:
        rows = rows.filter(id__lt=after[0])
    found = list(rows.order_by("-id")[: limit + 1])
    page = found[:limit]
    return {
        "items": [_row(item) for item in page],
        "next_cursor": keyset.encode(page[-1].id) if len(found) > limit else None,
    }


@router.get("/enrolments/options", response=ConsoleEnrolmentOptionsOut)
def enrolment_options(request):
    staff(request)
    courses = Course.objects.filter(status="published", deleted_at__isnull=True).order_by("title")[:2000]
    companies = Organization.objects.exclude(status=Organization.Status.CANCELLED).order_by("name")[:1000]
    return {
        "students": [],
        "can_override_duration": request.user.is_superuser,
        "courses": [{"id": course.id, "label": course.title, "detail": "Published"} for course in courses],
        "companies": [
            {"id": org.id, "label": org.name, "detail": org.get_status_display()} for org in companies
        ],
    }


@router.post("/enrolments", response=ConsoleEnrolmentCreatedOut)
@transaction.atomic
def create_enrolment(request, body: ConsoleEnrolmentCreateIn):
    staff(request)
    reason = body.reason.strip()
    if len(reason) < 3:
        raise ServiceError("reason_required", "Give an auditable reason for this grant.")
    manual_access.validate_duration(request.user, body.duration, body.days)
    user_ids, course_ids = sorted(set(body.user_ids)), sorted(set(body.course_ids))
    if len(user_ids) * len(course_ids) > 200:
        raise ServiceError("batch_too_large", "Choose at most 200 student/course combinations.")
    org = get_object_or_404(Organization, pk=body.company_id) if body.company_id else None
    if org and org.status == Organization.Status.CANCELLED:
        raise ServiceError("company_cancelled", "This company is cancelled.")
    created = skipped = 0
    for user_id in user_ids:
        user = get_object_or_404(learner_accounts(), pk=user_id, is_active=True, anonymized_at__isnull=True)
        if org and not OrgMember.objects.filter(org=org, user=user, removed_at__isnull=True).exists():
            raise ServiceError("not_company_member", "Every selected student must be an active company member.")
        for course_id in course_ids:
            course = get_object_or_404(Course, pk=course_id, status="published", deleted_at__isnull=True)
            enrolment, added = manual_access.grant(user=user, course=course, actor=request.user,
                                                  org=org, duration=body.duration, days=body.days)
            created += int(added)
            skipped += int(not added)
            audit_request(request, "enrolment.create" if added else "enrolment.skip", "enrollment",
                          str(enrolment.id), {"reason": reason, "user_id": str(user.id),
                          "course_id": str(course.id), "company_id": str(org.id) if org else None,
                          "duration": body.duration, "days": body.days,
                          "access_expires_at": enrolment.access_expires_at.isoformat() if enrolment.access_expires_at else None})
    return {"created": created, "skipped": skipped}


@router.patch("/enrolments/{enrolment_id}", response=ConsoleOkOut)
@transaction.atomic
def update_enrolment(request, enrolment_id: UUID, body: ConsoleEnrolmentPatchIn):
    staff(request)
    reason = body.reason.strip()
    if len(reason) < 3:
        raise ServiceError("reason_required", "Give an auditable reason for this change.")
    enrolment = get_object_or_404(Enrollment, pk=enrolment_id)
    before = enrolment.status
    enrolment = manual_access.change_access(enrollment=enrolment, action=body.action)
    audit_request(request, f"enrolment.{body.action}", "enrollment", str(enrolment.id),
                  {"reason": reason, "previous_status": before, "status": enrolment.status})
    return {"ok": True}


@router.get("/enrolments/{enrolment_id}", response=ConsoleEnrolmentRowOut)
def enrolment_detail(request, enrolment_id: UUID):
    staff(request)
    return _row(get_object_or_404(
        Enrollment.objects.select_related("user", "course", "org"), pk=enrolment_id
    ))
