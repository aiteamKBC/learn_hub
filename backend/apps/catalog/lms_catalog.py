"""Public display overlays for explicitly approved local LMS mappings."""

from collections import Counter

from .lms_models import LmsCourse


def public_deliveries(courses):
    rows = list(
        LmsCourse.objects.filter(
            course_id__in=[course.pk for course in courses],
            is_public=True,
            archived_at__isnull=True,
            source_present=True,
            published_revision__supported=True,
        ).defer("source_metadata", "manual_fields")
    )
    counts = Counter(row.course_id for row in rows)
    # An ambiguous batch never silently replaces a catalogue item's presentation.
    return {row.course_id: row for row in rows if counts[row.course_id] == 1}


def overlay(card, material):
    if not material:
        return card
    return {
        **card,
        "title": material.title or card["title"],
        "subtitle": material.caption or card["subtitle"],
        "thumbnail_url": material.image_url or card["thumbnail_url"],
        "instructors": [material.lecturer_name] if material.lecturer_name else card["instructors"],
        "instructor_avatars": [material.lecturer_image_url]
        if material.lecturer_name
        else card["instructor_avatars"],
        "delivery": sorted(set(card["delivery"]) | {material.delivery_kind}),
    }
