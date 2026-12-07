"""Shared source-listing writes for the console and atomic review publication."""

from uuid import UUID

from django.shortcuts import get_object_or_404

from apps.catalog.lms_live import is_live
from apps.catalog.lms_models import LmsContentRevision, LmsCourse
from core import html
from core.errors import ServiceError


def update(row, changes):
    changes = dict(changes)
    for field in ("course_id", "programme_id", "category_id"):
        if changes.get(field):
            try:
                changes[field] = UUID(str(changes[field]))
            except (ValueError, TypeError):
                raise ServiceError("invalid_mapping", "Choose a valid catalogue item.") from None
    old_programme_id, old_course_id = row.programme_id, row.course_id
    if row.is_public and (
        ("course_id" in changes and changes["course_id"] != row.course_id)
        or ("delivery_kind" in changes and changes["delivery_kind"] != row.delivery_kind)
    ):
        from apps.catalog.lms_publishing import hide_listing

        hide_listing(row)
        row.is_public = False
    limits = {
        "title": 160,
        "caption": 240,
        "overview": 20000,
        "image_url": 500,
        "lecturer_name": 160,
        "lecturer_image_url": 500,
        "group_label": 160,
    }
    for field, value in changes.items():
        if field in limits:
            if value is None or len(value) > limits[field]:
                raise ServiceError("invalid_field", "A display field is invalid.")
            value = html.clean(value) if field == "overview" else html.plain(value)
        if field == "delivery_kind" and value not in LmsCourse.DeliveryKind.values:
            raise ServiceError("invalid_delivery", "Choose a valid delivery type.")
        if field == "featured" and value is None:
            raise ServiceError("invalid_field", "Choose whether to feature this course.")
        if field == "sort_order" and (value is None or not 0 <= value <= 100000):
            raise ServiceError("invalid_field", "Choose a display order between 0 and 100000.")
        if field in {"course_id", "programme_id", "category_id"} and value is not None:
            model = row._meta.get_field(field[:-3]).remote_field.model
            related = get_object_or_404(model, pk=value)
            if getattr(related, "deleted_at", None) or getattr(related, "archived_at", None):
                raise ServiceError("unavailable_mapping", "Choose an active catalogue item.")
        setattr(row, field, value)
    row.manual_fields = sorted(set(row.manual_fields) | set(changes))
    from apps.catalog.lms_registry import apply_placement

    apply_placement(row, old_programme_id=old_programme_id, old_course_id=old_course_id)
    row.save(update_fields=[*changes, "manual_fields", "mapping_info", "is_public", "updated_at"])
    return row


def publish(row, *, visible, revision_id=None, actor, preview=False):
    """Show or hide a source listing.

    preview=True lists the course on the public catalogue as information only ("Not open
    for enrolment") before it passes the publication checks. It never sells: the
    catalogue course stays unpublished and is_public stays False, so every sale and
    access path (which needs a published course and revision) is unchanged."""
    if visible and preview:
        if not row.source_present or row.archived_at:
            raise ServiceError("unavailable", "Restore this course before showing it.", status=409)
        if not row.course_id:
            raise ServiceError(
                "course_mapping_required", "Choose a catalogue course before showing it.", status=409
            )
        if row.is_public:
            return row
        row.mapping_info = {**row.mapping_info, "catalogue_preview": True}
        row.save(update_fields=["mapping_info", "updated_at"])
        return row
    row.mapping_info = {k: v for k, v in row.mapping_info.items() if k != "catalogue_preview"}
    if visible:
        from .lms_bunny import require_eligible

        require_eligible(row)
        revision = get_object_or_404(
            LmsContentRevision, pk=revision_id or row.latest_revision_id, source_course=row
        )
        from apps.catalog.lms_readiness import review

        unready = (
            not row.source_present
            or row.archived_at
            or not revision.supported
            or row.delivery_kind == "review"
            or (not is_live(revision) and row.delivery_kind != "recorded")
        )
        errors, delivery_scope = [], None
        if not unready:
            # Check the stored content first: it is fast and fails early. Only a course
            # that passes is re-read from the LMS (slow) to confirm before publishing.
            errors, delivery_scope = review(row, revision)
            if not errors:
                errors, delivery_scope = review(row, revision, refresh=True)
        if unready or errors:
            raise ServiceError(
                "not_ready",
                "Resolve the source content and delivery review before publication.",
                status=409,
                details={"issues": errors},
            )
        row.published_revision = revision
        if delivery_scope:
            row.mapping_info = {**row.mapping_info, "delivery_scope": delivery_scope}
        if is_live(revision):
            from apps.catalog.lms_publishing import publish_listing

            publish_listing(row, actor=actor)
    row.is_public = visible
    row.save(update_fields=["published_revision", "is_public", "mapping_info", "updated_at"])
    if not visible:
        from apps.catalog.lms_publishing import hide_listing

        hide_listing(row)
    return row
