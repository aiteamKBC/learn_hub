"""Staff-managed prices for explicit Source activity IDs."""

from django.db import transaction
from django.shortcuts import get_object_or_404

from core import html
from core.errors import ServiceError

from .lms_models import LmsCourse
from .lms_offer_models import LmsTokenOffer
from .lms_selection import approved_scope, references, validate_ids


def save(*, by, source_id, offer_id=None, expected_version, title, component_ids, token_price, is_active):
    if not by.is_active or not by.is_staff:
        raise ServiceError("forbidden", "Only course administrators can configure these prices.", status=403)
    title = html.plain(title, 160).strip()
    if (
        not title
        or isinstance(token_price, bool)
        or not isinstance(token_price, int)
        or not 1 <= token_price <= 1_000_000_000
    ):
        raise ServiceError("invalid_offer", "Enter a title and a positive token price.")
    if offer_id and not is_active:
        saved = get_object_or_404(LmsTokenOffer, pk=offer_id, source_course_id=source_id)
        if sorted(component_ids) == sorted(saved.component_ids):
            # Stopping new sales must keep working during Source outages or
            # after an activity/mapping is removed. Preserve its saved IDs.
            with transaction.atomic():
                saved = LmsTokenOffer.objects.select_for_update().get(pk=saved.pk)
                if saved.version != expected_version:
                    raise ServiceError(
                        "offer_changed", "This offer changed. Reload before hiding it.", status=409
                    )
                saved.title, saved.token_price, saved.is_active = title, token_price, False
                saved.version += 1
                saved.save(update_fields=["title", "token_price", "is_active", "version", "updated_at"])
                return saved
    material = get_object_or_404(
        LmsCourse.objects.select_related("course"),
        pk=source_id,
        archived_at__isnull=True,
        source_present=True,
    )
    if not material.course_id or material.course.owner_org_id:
        raise ServiceError(
            "course_mapping_required", "Choose a personal catalogue course for this LMS delivery.", status=409
        )
    _, outline = references(material.course, refresh=True, source_id=material.pk)
    ids = validate_ids(component_ids, outline)
    scope = approved_scope(material.course) if is_active else None
    if is_active and (not scope or scope["source_course_id"] != str(material.pk)):
        raise ServiceError(
            "source_not_published", "Publish the LMS course before enabling its token offers.", status=409
        )
    return write_reviewed(
        material=material,
        offer_id=offer_id,
        expected_version=expected_version,
        title=title,
        ids=ids,
        token_price=token_price,
        is_active=is_active,
    )


def write_reviewed(*, material, offer_id, expected_version, title, ids, token_price, is_active):
    """Internal batch writer after one current Source selection/publication review."""
    with transaction.atomic():
        row = (
            get_object_or_404(LmsTokenOffer.objects.select_for_update(), pk=offer_id, source_course=material)
            if offer_id
            else None
        )
        if (row.version if row else 0) != expected_version:
            raise ServiceError(
                "offer_changed", "This price or selection changed. Reload it before saving.", status=409
            )
        if row and (row.component_ids != ids or row.course_id != material.course_id):
            from apps.learning.lms_sale_models import LmsSaleBinding

            if LmsSaleBinding.objects.filter(scope__offer_id=str(row.pk)).exists():
                row.is_active = False
                row.version += 1
                row.save(update_fields=["is_active", "version", "updated_at"])
                row = None
        if row is None:
            row = LmsTokenOffer(source_course=material, course=material.course, version=0)
        row.course, row.title, row.component_ids = material.course, title, ids
        row.token_price, row.is_active, row.version = token_price, is_active, row.version + 1
        row.save()
        return row
