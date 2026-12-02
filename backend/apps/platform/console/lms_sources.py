"""Manage local catalogue references and read current source content for review."""

import os
from datetime import datetime
from urllib.parse import quote
from uuid import UUID

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Schema

from apps.catalog.lms_live import is_live, live_enabled
from apps.catalog.lms_models import LmsConnection, LmsContentRevision, LmsCourse
from apps.catalog.lms_source import SourceError
from apps.catalog.lms_sync import sync_source
from apps.identity.models import User
from apps.learning import lms_services
from apps.learning.lms_models import LmsAccess
from core import html
from core.errors import ServiceError

from ..services import audit_request
from .common import router, staff


class ConsoleLmsRowOut(Schema):
    id: UUID
    external_id: str
    source_title: str
    title: str
    caption: str
    source_present: bool
    is_public: bool
    archived: bool
    delivery_kind: str
    has_content: bool
    week_count: int
    component_count: int
    readiness_errors: list[str]
    latest_revision_id: UUID | None
    published_revision_id: UUID | None
    course_id: UUID | None
    programme_id: UUID | None
    category_id: UUID | None
    content_storage: str
    mapping_method: str
    source_programme: str
    featured: bool
    sort_order: int


class ConsoleLmsPageOut(Schema):
    items: list[ConsoleLmsRowOut]
    next_cursor: str | None
    source_id: str
    configured: bool
    last_success_at: str | None
    last_error_code: str
    total: int
    synchronising: bool


class ConsoleLmsDetailOut(ConsoleLmsRowOut):
    overview: str
    image_url: str
    lecturer_name: str
    lecturer_image_url: str
    group_label: str
    manual_fields: list[str]
    reference_id: str


class ConsoleLmsPatchIn(Schema):
    title: str | None = None
    caption: str | None = None
    overview: str | None = None
    image_url: str | None = None
    lecturer_name: str | None = None
    lecturer_image_url: str | None = None
    group_label: str | None = None
    delivery_kind: str | None = None
    course_id: UUID | None = None
    programme_id: UUID | None = None
    category_id: UUID | None = None
    featured: bool | None = None
    sort_order: int | None = None


class ConsoleLmsSyncIn(Schema):
    module_ids: list[str] = []
    full: bool = False
    background: bool = True


class ConsoleLmsSyncOut(Schema):
    new_courses: int
    new_revisions: int
    inventory_items: int
    content_modules: int
    requests: int
    response_bytes: int
    retries: int
    queued: bool = False


class ConsoleLmsPublishIn(Schema):
    visible: bool
    revision_id: UUID | None = None


class ConsoleLmsGrantIn(Schema):
    user_id: UUID
    grant_key: str


class ConsoleLmsGrantOut(Schema):
    id: UUID
    user_id: UUID
    source_course_id: UUID
    revision_id: UUID
    status: str


class ConsoleLmsAccessRowOut(ConsoleLmsGrantOut):
    learner_name: str
    learner_email: str
    granted_at: datetime
    delivery_start_date: str | None
    delivery_end_date: str | None
    access_expires_at: datetime | None


class ConsoleLmsDeliveryRefreshIn(Schema):
    reason: str
    expected_fingerprint: str


class ConsoleLmsDeliveryPreviewOut(Schema):
    current_start: str | None
    current_end: str | None
    proposed_start: str | None
    proposed_end: str | None
    access_expires_at: datetime | None
    fingerprint: str


class ConsoleLmsAccessPageOut(Schema):
    items: list[ConsoleLmsAccessRowOut]
    next_cursor: str | None


class ConsoleLmsArchiveIn(Schema):
    archived: bool


class ConsoleLmsPreviewItemOut(Schema):
    id: str
    title: str
    week_title: str
    kind: str
    body: str
    asset_count: int
    question_count: int


class ConsoleLmsPreviewOut(Schema):
    revision_id: UUID
    items: list[ConsoleLmsPreviewItemOut]
    next_cursor: str | None


def _row(row):
    rev = row.latest_revision
    return {
        "id": row.pk,
        "external_id": row.external_id,
        "source_title": row.source_title,
        "title": row.title,
        "caption": row.caption,
        "source_present": row.source_present,
        "is_public": row.is_public,
        "archived": bool(row.archived_at),
        "delivery_kind": row.delivery_kind,
        "has_content": bool(rev),
        "week_count": rev.week_count if rev else 0,
        "component_count": rev.component_count if rev else 0,
        "readiness_errors": rev.readiness_errors if rev else ["not_synchronised"],
        "latest_revision_id": row.latest_revision_id,
        "published_revision_id": row.published_revision_id,
        "course_id": row.course_id,
        "programme_id": row.programme_id,
        "category_id": row.category_id,
        "content_storage": "source"
        if rev and rev.fingerprint == "lms-authoritative-content-v2"
        else "historical",
        "mapping_method": row.mapping_info.get("method", "manual"),
        "source_programme": row.mapping_info.get("source_programme", ""),
        "featured": row.featured,
        "sort_order": row.sort_order,
    }


@router.get("/lms-sources", response=ConsoleLmsPageOut)
def lms_list(request, cursor: UUID | None = None, q: str = "", state: str = "", delivery: str = ""):
    staff(request)
    query = (
        LmsCourse.objects.select_related("latest_revision")
        .defer("latest_revision__payload", "source_metadata")
        .order_by("id")
    )
    if q:
        query = query.filter(
            Q(external_id__icontains=q[:160])
            | Q(source_title__icontains=q[:160])
            | Q(title__icontains=q[:160])
            | Q(group_label__icontains=q[:160])
        )
    if state == "active":
        query = query.filter(source_present=True, archived_at__isnull=True)
    elif state == "published":
        query = query.filter(is_public=True, source_present=True, archived_at__isnull=True)
    elif state == "archived":
        query = query.filter(Q(archived_at__isnull=False) | Q(source_present=False))
    if delivery:
        query = query.filter(delivery_kind=delivery)
    total = query.count()
    if cursor:
        query = query.filter(id__gt=cursor)
    rows = list(query[:101])
    connection = LmsConnection.objects.filter(source_id=os.getenv("LMS_SOURCE_ID", "")).first()
    from apps.catalog.lms_jobs import request_key

    return {
        "items": [_row(row) for row in rows[:100]],
        "next_cursor": str(rows[99].pk) if len(rows) > 100 else None,
        "source_id": os.getenv("LMS_SOURCE_ID", ""),
        "configured": bool(os.getenv("LMS_SOURCE_TOKEN")),
        "last_success_at": connection.last_success_at.isoformat()
        if connection and connection.last_success_at
        else None,
        "last_error_code": connection.last_error_code if connection else "",
        "total": total,
        "synchronising": bool(
            cache.get(request_key(os.getenv("LMS_SOURCE_ID", "")))
            or (
                connection
                and connection.sync_lease
                and connection.lease_expires_at
                and connection.lease_expires_at > timezone.now()
            )
        ),
    }


@router.post("/lms-sources/sync", response=ConsoleLmsSyncOut)
def lms_sync(request, data: ConsoleLmsSyncIn):
    staff(request)
    if len(data.module_ids) > 10:
        raise ServiceError("invalid_scope", "Synchronise at most ten selected materials.")
    try:
        if live_enabled() and data.background and not settings.DEBUG:
            from apps.catalog.lms_jobs import request_catalogue_sync

            result = request_catalogue_sync(request.user)
            audit_request(
                request, "lms_source.refresh_requested", "lms_connection", os.getenv("LMS_SOURCE_ID", ""), {}
            )
            return result
        result = sync_source(content_module_ids=data.module_ids, full=data.full)
        audit_request(
            request,
            "lms_source.synchronised",
            "lms_connection",
            os.getenv("LMS_SOURCE_ID", ""),
            {"content_modules": result["content_modules"], "inventory_items": result["inventory_items"]},
        )
        return result
    except SourceError as exc:
        raise ServiceError(
            exc.code,
            "The source could not complete the refresh. Your catalogue and saved learner records are preserved.",
            status=502,
        ) from None


@router.get("/lms-sources/{source_id}", response=ConsoleLmsDetailOut)
def lms_detail(request, source_id: UUID):
    staff(request)
    row = get_object_or_404(
        LmsCourse.objects.select_related("latest_revision").defer(
            "latest_revision__payload", "source_metadata"
        ),
        pk=source_id,
    )
    fields = _row(row)
    if row.latest_revision and is_live(row.latest_revision) and row.source_present:
        try:
            from apps.catalog.lms_readiness import review

            fields["readiness_errors"], _ = review(row, row.latest_revision)
        except ServiceError:
            fields["readiness_errors"] = ["source_temporarily_unavailable"]
    return {
        **fields,
        "reference_id": row.mapping_info.get("reference_id", ""),
        **{
            key: getattr(row, key)
            for key in (
                "overview",
                "image_url",
                "lecturer_name",
                "lecturer_image_url",
                "group_label",
                "manual_fields",
            )
        },
    }


@router.get("/lms-sources/{source_id}/preview", response=ConsoleLmsPreviewOut)
def lms_preview(request, source_id: UUID, revision_id: UUID | None = None, cursor: str | None = None):
    staff(request)
    row = get_object_or_404(LmsCourse, pk=source_id)
    revision = get_object_or_404(
        LmsContentRevision, pk=revision_id or row.latest_revision_id, source_course=row
    )
    content = lms_services.content_outline(row, revision)
    weeks = {week["id"]: week for week in content["weeks"]}
    quizzes = {str(quiz["id"]): quiz for quiz in content["quizzes"]}
    components = content["components"]
    if cursor:
        index = next((i for i, item in enumerate(components) if item["id"] == cursor), None)
        if index is None:
            raise ServiceError("invalid_cursor", "This preview page is unavailable.")
        components = components[index + 1 :]
    return {
        "revision_id": revision.pk,
        "next_cursor": components[19]["id"] if len(components) > 20 else None,
        "items": [
            {
                "id": item["id"],
                "title": html.plain(item["title"]),
                "week_title": html.plain(weeks[item["week_id"]]["title"]),
                "kind": item["type"],
                "body": lms_services.activity_body(item),
                "asset_count": len(item.get("assets", [])),
                "question_count": len(
                    quizzes.get(str(item["settings"].get("linkedQuizId")), {}).get("questions", [])
                )
                or int((item.get("quiz_summary") or {}).get("question_count") or 0),
            }
            for item in components[:20]
        ],
    }


class ConsoleLmsActivityPreviewOut(Schema):
    id: str
    title: str
    body: str
    kind: str
    asset_count: int
    question_count: int


@router.get("/lms-sources/{source_id}/preview/{component_id}", response=ConsoleLmsActivityPreviewOut)
def lms_activity_preview(request, source_id: UUID, component_id: str):
    staff(request)
    row = get_object_or_404(LmsCourse, pk=source_id)
    from types import SimpleNamespace

    item = lms_services.component_for(
        SimpleNamespace(source_course=row, revision=row.latest_revision), component_id
    )
    return {
        "id": item["id"],
        "title": html.plain(item["title"]),
        "body": lms_services.activity_body(
            item,
            image_url=lambda asset_id: (
                f"/api/v1/console/lms-sources/{row.pk}/preview/{quote(component_id, safe='')}/images/{asset_id}"
            ),
        ),
        "kind": item["type"],
        "asset_count": len(item.get("assets", [])),
        "question_count": len((item.get("quiz") or {}).get("questions", [])),
    }


@router.get(
    "/lms-sources/{source_id}/preview/{component_id}/images/{asset_id}", response={200: bytes, 302: None}
)
def lms_preview_image(request, source_id: UUID, component_id: str, asset_id: str):
    from types import SimpleNamespace

    from django.http import HttpResponseRedirect

    from apps.catalog.lms_live import LiveSource
    from apps.catalog.lms_source import SourceConfig

    staff(request)
    row = get_object_or_404(LmsCourse.objects.select_related("connection", "latest_revision"), pk=source_id)
    if not row.latest_revision or not is_live(row.latest_revision):
        raise ServiceError("not_found", "This picture is unavailable.", status=404)
    item = lms_services.component_for(
        SimpleNamespace(source_course=row, revision=row.latest_revision), component_id
    )
    if not any(a["id"] == asset_id and a["kind"] == "image" for a in item.get("assets", [])):
        raise ServiceError("not_found", "This picture is not part of the activity.", status=404)
    config = SourceConfig.from_env()
    if config.source_id != row.connection.source_id:
        raise ServiceError("wrong_source", "The source configuration needs review.", status=503)
    try:
        with LiveSource(config) as source:
            return HttpResponseRedirect(source.media(row.external_id, component_id, asset_id)["url"])
    except SourceError:
        raise ServiceError(
            "media_unavailable", "This picture is temporarily unavailable.", status=503
        ) from None


@router.patch("/lms-sources/{source_id}", response=ConsoleLmsRowOut)
@transaction.atomic
def lms_patch(request, source_id: UUID, data: ConsoleLmsPatchIn):
    staff(request)
    row = get_object_or_404(LmsCourse.objects.select_for_update(), pk=source_id)
    old_programme_id, old_course_id = row.programme_id, row.course_id
    changes = data.model_dump(exclude_unset=True)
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
    audit_request(request, "lms_source.updated", "lms_course", row.pk, {"fields": sorted(changes)})
    return _row(row)


@router.post("/lms-sources/{source_id}/publication", response=ConsoleLmsRowOut)
@transaction.atomic
def lms_publication(request, source_id: UUID, data: ConsoleLmsPublishIn):
    staff(request)
    row = get_object_or_404(LmsCourse.objects.select_for_update(), pk=source_id)
    if data.visible:
        revision = get_object_or_404(
            LmsContentRevision, pk=data.revision_id or row.latest_revision_id, source_course=row
        )
        from apps.catalog.lms_readiness import review

        errors, delivery_scope = review(row, revision, refresh=True)
        if (
            not row.source_present
            or row.archived_at
            or not revision.supported
            or errors
            or row.delivery_kind == "review"
            or (not is_live(revision) and row.delivery_kind != "recorded")
        ):
            raise ServiceError(
                "not_ready", "Resolve the source content and delivery review before publication.", status=409
            )
        row.published_revision = revision
        if delivery_scope:
            row.mapping_info = {**row.mapping_info, "delivery_scope": delivery_scope}
        if is_live(revision):
            from apps.catalog.lms_publishing import publish_listing

            publish_listing(row, actor=request.user)
    row.is_public = data.visible
    row.save(update_fields=["published_revision", "is_public", "mapping_info", "updated_at"])
    if not data.visible:
        from apps.catalog.lms_publishing import hide_listing

        hide_listing(row)
    audit_request(
        request,
        "lms_source.publication",
        "lms_course",
        row.pk,
        {"visible": row.is_public, "revision_id": str(row.published_revision_id)},
    )
    return _row(row)


@router.post("/lms-sources/{source_id}/archive", response=ConsoleLmsRowOut)
@transaction.atomic
def lms_archive(request, source_id: UUID, data: ConsoleLmsArchiveIn):
    staff(request)
    row = get_object_or_404(LmsCourse.objects.select_for_update(), pk=source_id)
    row.archived_at = timezone.now() if data.archived else None
    row.is_public = False
    row.save(update_fields=["archived_at", "is_public", "updated_at"])
    from apps.catalog.lms_publishing import hide_listing

    hide_listing(row)
    audit_request(request, "lms_source.archive", "lms_course", row.pk, {"archived": data.archived})
    return _row(row)


@router.post("/lms-sources/{source_id}/grants", response=ConsoleLmsGrantOut)
def lms_grant(request, source_id: UUID, data: ConsoleLmsGrantIn):
    staff(request)
    if not 8 <= len(data.grant_key) <= 160:
        raise ServiceError("invalid_grant_key", "Enter a valid unique grant reference.")
    course = get_object_or_404(LmsCourse, pk=source_id)
    user = get_object_or_404(User, pk=data.user_id, is_active=True)
    access = lms_services.grant(user=user, source_course=course, grant_key=data.grant_key)
    audit_request(
        request, "lms_access.granted", "lms_access", access.pk, {"source_course_id": str(course.pk)}
    )
    return access


@router.get("/lms-sources/{source_id}/grants", response=ConsoleLmsAccessPageOut)
def lms_grants(request, source_id: UUID, cursor: UUID | None = None):
    staff(request)
    course = get_object_or_404(LmsCourse, pk=source_id)
    rows = LmsAccess.objects.filter(source_course=course).select_related("user").order_by("-id")
    if cursor:
        rows = rows.filter(id__lt=cursor)
    page = list(rows[:51])
    return {
        "items": [
            {
                "id": row.pk,
                "user_id": row.user_id,
                "source_course_id": row.source_course_id,
                "revision_id": row.revision_id,
                "status": row.status,
                "granted_at": row.granted_at,
                "learner_name": row.user.full_name,
                "learner_email": row.user.email,
                "delivery_start_date": row.entitlement_scope.get("start_date"),
                "delivery_end_date": row.entitlement_scope.get("end_date"),
                "access_expires_at": row.access_expires_at,
            }
            for row in page[:50]
        ],
        "next_cursor": str(page[49].pk) if len(page) > 50 else None,
    }


@router.post("/lms-sources/{source_id}/grants/{access_id}/revoke", response=ConsoleLmsGrantOut)
def lms_revoke(request, source_id: UUID, access_id: UUID):
    staff(request)
    access = get_object_or_404(LmsAccess, pk=access_id, source_course_id=source_id)
    lms_services.revoke(access)
    access.refresh_from_db()
    audit_request(
        request, "lms_access.revoked", "lms_access", access.pk, {"source_course_id": str(source_id)}
    )
    return access


@router.post("/lms-sources/{source_id}/grants/{access_id}/delivery", response=ConsoleLmsGrantOut)
def lms_refresh_delivery(request, source_id: UUID, access_id: UUID, data: ConsoleLmsDeliveryRefreshIn):
    staff(request)
    from apps.learning.lms_delivery import refresh_scope

    access = get_object_or_404(LmsAccess, pk=access_id, source_course_id=source_id)
    reason = html.plain(data.reason, limit=500)
    result = refresh_scope(
        access, by=request.user, reason=reason, expected_fingerprint=data.expected_fingerprint
    )
    audit_request(
        request,
        "lms_access.delivery_updated",
        "lms_access",
        result.pk,
        {
            "source_course_id": str(source_id),
            "reason": reason,
            "start_date": result.entitlement_scope.get("start_date"),
            "end_date": result.entitlement_scope.get("end_date"),
        },
    )
    return result


@router.get(
    "/lms-sources/{source_id}/grants/{access_id}/delivery-preview", response=ConsoleLmsDeliveryPreviewOut
)
def lms_delivery_preview(request, source_id: UUID, access_id: UUID):
    staff(request)
    from apps.learning.lms_delivery import scope_proposal

    access = get_object_or_404(
        LmsAccess.objects.select_related("source_course__connection", "revision"),
        pk=access_id,
        source_course_id=source_id,
    )
    proposal, fingerprint = scope_proposal(access)
    return {
        "current_start": access.entitlement_scope.get("start_date"),
        "current_end": access.entitlement_scope.get("end_date"),
        "proposed_start": proposal.get("start_date"),
        "proposed_end": proposal.get("end_date"),
        "access_expires_at": access.access_expires_at,
        "fingerprint": fingerprint,
    }
