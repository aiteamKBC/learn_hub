"""Authorised Source references for local commercial stage and token mappings."""

from copy import deepcopy

from core.errors import ServiceError

from .lms_catalog import purchase_bindings
from .lms_live import is_live
from .lms_models import LmsCourse

IDENTITY_FIELDS = (
    "module_id",
    "group_id",
    "cohort_id",
    "schedule_module_id",
    "delivery_kind",
    "start_date",
    "end_date",
)


def material_for(course, *, published=False, source_id=None):
    rows = LmsCourse.objects.filter(course=course, archived_at__isnull=True, source_present=True)
    if source_id:
        rows = rows.filter(pk=source_id)
    if published:
        rows = rows.filter(
            is_public=True,
            published_revision__supported=True,
            mapping_info__bunny_verification__eligible=True,
        )
    elif not source_id and rows.filter(is_public=True, published_revision__supported=True).exists():
        rows = rows.filter(
            is_public=True,
            published_revision__supported=True,
            mapping_info__bunny_verification__eligible=True,
        )
    rows = list(rows.select_related("connection", "latest_revision", "published_revision")[:2])
    if not rows:
        return None
    if len(rows) != 1:
        raise ServiceError("delivery_required", "Choose one LMS delivery for this course.", status=409)
    if not is_live(rows[0].latest_revision):
        raise ServiceError(
            "source_reference_required", "Partial purchases require current LMS references.", status=409
        )
    return rows[0]


def references(course, *, refresh=False, source_id=None):
    from apps.learning.lms_services import content_outline

    material = material_for(course, source_id=source_id)
    if not material:
        return None, None
    return material, content_outline(material, material.latest_revision, refresh=refresh)


def validate_ids(values, outline, *, allow_hidden=False):
    known = {
        row["id"]
        for row in outline["components"]
        if allow_hidden or not (row.get("local_hidden") or row.get("local_removed"))
    }
    if (
        not isinstance(values, list)
        or not 1 <= len(values) <= 10000
        or any(not isinstance(value, str) or not 1 <= len(value) <= 128 for value in values)
        or len(set(values)) != len(values)
        or not set(values) <= known
    ):
        raise ServiceError(
            "invalid_source_selection", "Choose current LMS activities without duplicates.", status=409
        )
    return sorted(values)


def approved_scope(course):
    saved = purchase_bindings([course]).get(course.pk)
    if not saved:
        return None
    return {
        "source_course_id": str(saved["lms_source_course_id"]),
        "source_revision_id": str(saved["lms_source_revision_id"]),
        "course_id": str(course.pk),
        "delivery": deepcopy(saved["lms_scope"]),
    }


def same_delivery(first, second):
    return all(str(first.get(key) or "") == str(second.get(key) or "") for key in IDENTITY_FIELDS)
