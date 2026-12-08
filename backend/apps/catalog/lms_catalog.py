"""Public display overlays for explicitly approved local LMS mappings."""

from collections import Counter

from django.db.models import F

from .lms_models import LmsCourse


def public_deliveries(courses):
    rows = list(
        LmsCourse.objects.filter(
            course_id__in=[course.pk for course in courses],
            is_public=True,
            archived_at__isnull=True,
            source_present=True,
            published_revision__supported=True,
            mapping_info__bunny_verification__eligible=True,
        )
        .select_related("latest_revision")
        .annotate(source_cover_url=F("source_metadata__cover_image_url"))
        .defer("source_metadata", "manual_fields", "mapping_info", "latest_revision__payload")
    )
    counts = Counter(row.course_id for row in rows)
    # An ambiguous batch never silently replaces a catalogue item's presentation.
    return {row.course_id: row for row in rows if counts[row.course_id] == 1}


def preview_deliveries(courses):
    """LMS previews (information only) for courses with no published delivery."""
    from .programmes import lms_previews

    if not courses:
        return {}
    rows = list(
        lms_previews([course.pk for course in courses])
        .select_related("latest_revision")
        .annotate(source_cover_url=F("source_metadata__cover_image_url"))
        .defer("source_metadata", "manual_fields", "mapping_info", "latest_revision__payload")
    )
    counts = Counter(row.course_id for row in rows)
    return {row.course_id: row for row in rows if counts[row.course_id] == 1}


def overlay(card, material):
    if not material:
        return card
    from .lms_covers import image_url

    return {
        **card,
        "title": material.title or card["title"],
        "subtitle": material.caption or card["subtitle"],
        "thumbnail_url": image_url(material) or card["thumbnail_url"],
        "show_on_home": material.featured,
        "instructors": card["instructors"] or ([material.lecturer_name] if material.lecturer_name else []),
        "instructor_avatars": card["instructor_avatars"]
        or ([material.lecturer_image_url] if material.lecturer_name else []),
        "delivery": [material.delivery_kind],
    }


def purchase_bindings(courses, *, user=None):
    """Reserve the approved source identity before a payment can be created."""
    from core.errors import ServiceError

    from .models import Course

    by_id = {c.pk: c for c in courses}
    rows = list(
        LmsCourse.objects.filter(
            course_id__in=by_id,
            is_public=True,
            archived_at__isnull=True,
            source_present=True,
            published_revision__supported=True,
            mapping_info__bunny_verification__eligible=True,
        ).select_related("published_revision")
    )
    counts = Counter(row.course_id for row in rows)
    if any(count > 1 for count in counts.values()):
        raise ServiceError(
            "delivery_required", "Choose one published delivery before taking payment.", status=409
        )
    expected = set(
        Course.objects.filter(
            pk__in=by_id, live_version__change_summary__startswith="LMS source reference."
        ).values_list("id", flat=True)
    )
    if expected - set(counts):
        raise ServiceError(
            "source_delivery_unavailable", "This course is temporarily unavailable for purchase.", status=409
        )
    result = {}
    for row in rows:
        if row.published_revision.source_course_id != row.pk:
            raise ServiceError("invalid_binding", "The course delivery needs review.", status=409)
        if row.delivery_kind in {"live", "mix"} and not row.mapping_info.get("delivery_scope"):
            raise ServiceError(
                "delivery_required", "Review the current delivery before taking payment.", status=409
            )
        fresh_scope = None
        from .lms_live import is_live

        if (
            is_live(row.published_revision)
            or row.delivery_kind in {"live", "mix"}
            or row.source_metadata.get("session_count")
            or set(row.source_metadata.get("component_types", []))
            & {
                "live_session",
                "recording_placeholder",
            }
        ):
            from .lms_readiness import review

            errors, fresh_scope = review(row, row.published_revision)
            if errors:
                raise ServiceError(
                    "source_delivery_not_ready",
                    "The course content or delivery needs review before purchase. Please try again later.",
                    status=409,
                )
        from apps.learning.lms_delivery import scope_for

        from .access_duration import for_course

        duration = for_course(by_id[row.course_id])

        result[row.course_id] = {
            "lms_source_course_id": row.pk,
            "lms_source_revision_id": row.published_revision_id,
            "lms_scope": {
                **(fresh_scope or scope_for(row)),
                "approved": True,
                "delivery_kind": row.delivery_kind,
                "access_days": by_id[row.course_id].access_days,
                **({"access_duration": duration} if duration else {}),
            },
        }
        if user is not None:
            from apps.learning.lms_sale_access import ensure_compatible

            ensure_compatible(
                user=user,
                full_purchase=True,
                scope={
                    "source_course_id": str(row.pk),
                    "source_revision_id": str(row.published_revision_id),
                    "course_id": str(row.course_id),
                    "delivery": result[row.course_id]["lms_scope"],
                },
            )
    return result
