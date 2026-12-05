"""Instructor directory editing, without account invitations or financial changes."""

from typing import Literal
from uuid import UUID

from django.db import transaction
from django.db.models import Count, Max, Q
from django.shortcuts import get_object_or_404
from ninja import Field, File, Schema
from ninja.files import UploadedFile

from apps.catalog import instructor_profiles as profiles
from apps.catalog.models import Course, CourseInstructor
from apps.identity.models import InstructorProfile
from core.errors import ServiceError

from ..services import audit_request
from .common import router, staff


class ConsoleTeacherCourseOut(Schema):
    id: UUID
    title: str
    is_visible: bool
    can_edit: bool


class ConsoleTeacherOut(Schema):
    id: UUID
    name: str
    email: str
    headline: str
    bio: str
    photo_url: str
    website_url: str
    linkedin_url: str
    expertise: list[str]
    status: str
    account_active: bool
    show_on_home: bool
    show_in_directory: bool
    home_order: int
    missing: list[str]
    courses: int
    assignments: list[ConsoleTeacherCourseOut] = []
    version: str
    slug: str | None


class ConsoleTeacherPageOut(Schema):
    items: list[ConsoleTeacherOut]
    next_cursor: str | None
    total: int


class ConsoleTeacherWrite(Schema):
    name: str = Field(..., min_length=1, max_length=200)
    email: str = Field("", max_length=320)
    headline: str = Field("", max_length=160)
    bio: str = Field("", max_length=5000)
    photo_url: str = Field("", max_length=200)
    website_url: str = Field("", max_length=500)
    linkedin_url: str = Field("", max_length=500)
    expertise: list[str] = Field(default_factory=list, max_length=20)
    show_on_home: bool = False
    show_in_directory: bool = False
    home_order: int = Field(0, ge=0, le=9999)
    expected_version: str = ""


class ConsoleTeacherPhotoOut(Schema):
    url: str


@router.post("/instructor-profiles/photo", response=ConsoleTeacherPhotoOut)
def teacher_photo(request, file: File[UploadedFile]):
    from apps.catalog import programmes

    staff(request)
    if file.size > programmes.IMAGE_LIMIT:
        raise ServiceError("bad_image", "Choose a photo no larger than 2 MB.")
    url = programmes.store_image(file.read(), alt="Instructor portrait")
    audit_request(request, "instructor.photo_upload", "catalogue_image", url.rsplit("/", 1)[-1], {})
    return {"url": url}


def _rows():
    return InstructorProfile.objects.select_related("user").filter(user__anonymized_at__isnull=True)


def _out(p, assignments=None, count=0):
    from apps.catalog.faculty import EMAIL_DOMAIN

    return {
        "id": p.user_id,
        "name": p.user.full_name,
        "email": "" if p.user.email.endswith("@" + EMAIL_DOMAIN) else p.user.email,
        "headline": p.headline,
        "bio": p.bio,
        "photo_url": p.user.avatar_url,
        "website_url": p.website_url,
        "linkedin_url": (p.social_links or {}).get("linkedin", ""),
        "expertise": p.expertise or [],
        "status": p.status,
        "account_active": p.user.is_active,
        **profiles.placements(p),
        "missing": profiles.missing(p),
        "courses": count,
        "assignments": assignments or [],
        "version": profiles.version(p),
        "slug": p.public_slug,
    }


@router.get("/instructor-profiles", response=ConsoleTeacherPageOut)
def teacher_list(
    request, q: str = "", placement: Literal["", "home", "directory", "needs_details"] = "", cursor: str = ""
):
    from apps.catalog.faculty import placement_query

    staff(request)
    rows = _rows()
    if q.strip():
        rows = rows.filter(
            Q(user__full_name__icontains=q.strip()[:100]) | Q(headline__icontains=q.strip()[:100])
        )
    if placement in {"home", "directory"}:
        rows = rows.filter(placement_query(placement))
    elif placement == "needs_details":
        rows = rows.filter(Q(user__full_name="") | Q(headline="") | Q(bio="") | Q(user__avatar_url=""))
    total = rows.count()
    if cursor:
        try:
            rows = rows.filter(user_id__gt=UUID(cursor))
        except ValueError as exc:
            raise ServiceError("bad_cursor", "Invalid page cursor.") from exc
    page = list(
        rows.annotate(
            n=Count("user__course_links", filter=Q(user__course_links__course__deleted_at__isnull=True))
        ).order_by("user_id")[:61]
    )
    return {
        "items": [_out(p, count=p.n) for p in page[:60]],
        "total": total,
        "next_cursor": str(page[59].user_id) if len(page) > 60 else None,
    }


@router.post("/instructor-profiles", response=ConsoleTeacherOut)
def teacher_create(request, body: ConsoleTeacherWrite):
    staff(request)
    p = profiles.save(values=body.dict())
    audit_request(
        request,
        "instructor.profile_create",
        "user",
        str(p.user_id),
        {"home": body.show_on_home, "directory": body.show_in_directory},
    )
    return _out(p)


@router.get("/instructor-profiles/{uuid:user_id}", response=ConsoleTeacherOut)
def teacher_detail(request, user_id: UUID):
    staff(request)
    p = get_object_or_404(_rows(), user_id=user_id)
    links = list(
        CourseInstructor.objects.filter(user_id=user_id, course__deleted_at__isnull=True)
        .select_related("course")
        .order_by("course__title")
    )
    return _out(
        p,
        assignments=[
            {
                "id": link.course_id,
                "title": link.course.title,
                "is_visible": link.is_visible,
                "can_edit": link.can_edit,
            }
            for link in links
        ],
        count=len(links),
    )


@router.patch("/instructor-profiles/{uuid:user_id}", response=ConsoleTeacherOut)
def teacher_update(request, user_id: UUID, body: ConsoleTeacherWrite):
    staff(request)
    get_object_or_404(_rows(), user_id=user_id)
    profiles.save(values=body.dict(), user_id=user_id)
    audit_request(
        request,
        "instructor.profile_edit",
        "user",
        str(user_id),
        {"home": body.show_on_home, "directory": body.show_in_directory},
    )
    return teacher_detail(request, user_id)


class ConsoleTeacherAssignIn(Schema):
    course_id: UUID
    is_visible: bool = True


@router.post("/instructor-profiles/{uuid:user_id}/courses", response=ConsoleTeacherOut)
@transaction.atomic
def teacher_assign(request, user_id: UUID, body: ConsoleTeacherAssignIn):
    staff(request)
    p = get_object_or_404(_rows().select_for_update(), user_id=user_id)
    if body.is_visible and (p.status != "approved" or not p.user.is_active):
        raise ServiceError(
            "profile_inactive", "An active, approved instructor is required for public course display."
        )
    course = get_object_or_404(Course.objects.select_for_update(), pk=body.course_id, deleted_at__isnull=True)
    if body.is_visible and profiles.missing(p):
        raise ServiceError("profile_incomplete", "Complete the profile before showing it on a course.")
    last_position = CourseInstructor.objects.filter(course=course).aggregate(value=Max("position"))["value"]
    link, created = CourseInstructor.objects.get_or_create(
        course=course,
        user_id=user_id,
        defaults={
            "can_edit": False,
            "is_visible": body.is_visible,
            "position": 0 if last_position is None else last_position + 1,
        },
    )
    if not created:
        link.is_visible = body.is_visible
        link.save(update_fields=["is_visible", "updated_at"])
    audit_request(
        request,
        "instructor.profile_course",
        "course",
        str(course.id),
        {"user_id": str(user_id), "visible": body.is_visible},
    )
    return teacher_detail(request, user_id)
