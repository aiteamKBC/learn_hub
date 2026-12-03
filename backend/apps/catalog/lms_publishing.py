"""Publish a source-backed catalogue listing without creating local lessons."""

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from core.errors import ServiceError

from .lms_models import LmsCourse
from .models import CatalogueEntry, Category, Course, CourseVersion


@transaction.atomic
def publish_listing(row, *, actor):
    if not row.course_id:
        raise ServiceError(
            "course_mapping_required", "Choose a catalogue course before publishing.", status=409
        )
    course = Course.objects.select_for_update().get(pk=row.course_id)
    if course.versions.filter(sections__isnull=False).exists():
        raise ServiceError(
            "local_curriculum_exists",
            "Map this material to a separate catalogue course to preserve its existing lessons and learners.",
            status=409,
        )
    if row.category_id and not row.category.is_active:
        raise ServiceError("inactive_category", "Choose an active category before publishing.", status=409)
    if (
        LmsCourse.objects.filter(course=course, is_public=True, archived_at__isnull=True, source_present=True)
        .exclude(pk=row.pk)
        .exists()
    ):
        raise ServiceError(
            "delivery_required",
            "Another delivery is published for this course. Hide it or map this delivery to a separate course.",
            status=409,
        )
    if course.deleted_at or course.status == "archived":
        raise ServiceError(
            "unavailable_mapping", "Restore the catalogue course before publishing.", status=409
        )
    from apps.commerce.models import CoursePrice

    if not CoursePrice.objects.filter(course=course).exists():
        raise ServiceError(
            "price_required", "Set the course price or mark it free before publishing.", status=409
        )
    if not course.live_version_id:
        number = (course.versions.aggregate(n=Max("number"))["n"] or 0) + 1
        course.live_version = CourseVersion.objects.create(
            course=course,
            number=number,
            status="published",
            published_at=timezone.now(),
            reviewed_by=actor,
            reviewed_at=timezone.now(),
            change_summary="LMS source reference. Curriculum is read from the authoritative LMS; no local lesson copy.",
        )
    course.status = "published"
    course.published_at = course.published_at or timezone.now()
    from apps.learning.lms_services import content_outline

    course.lecture_count = sum(
        not item.get("local_hidden") and not item.get("local_removed")
        for item in content_outline(row, row.latest_revision)["components"]
    )
    for source, target in (
        ("title", "title"),
        ("caption", "subtitle"),
        ("overview", "description"),
        ("image_url", "thumbnail_url"),
    ):
        if getattr(row, source):
            setattr(course, target, getattr(row, source))
    from .lms_covers import image_url

    course.thumbnail_url = image_url(row)
    if row.category_id:
        course.category_id = row.category_id
        Category.objects.filter(pk=row.category_id).update(in_catalogue=True)
    course.save()


def hide_listing(row):
    if not row.course_id:
        return
    others = LmsCourse.objects.filter(
        course_id=row.course_id, is_public=True, archived_at__isnull=True, source_present=True
    ).exclude(pk=row.pk)
    if not others.exists():
        external = Course.objects.filter(
            pk=row.course_id, live_version__change_summary__startswith="LMS source reference."
        )
        if row.mapping_info.get("created_product"):
            external.update(status="unlisted", updated_at=timezone.now())
            CatalogueEntry.objects.filter(course_id=row.course_id).update(is_public=False)
        else:
            external.update(status="draft", updated_at=timezone.now())
