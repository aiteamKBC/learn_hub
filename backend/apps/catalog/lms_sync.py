"""Atomic one-way mirror. All writes below target Evidrise's own database."""

from datetime import timedelta
from uuid import uuid4

from django.db import transaction
from django.utils import timezone

from core.errors import ServiceError
from core.lms_content import media_supported, playback_policy, quiz_images_supported

from .lms_models import LmsConnection, LmsContentRevision, LmsCourse, LmsSyncRun
from .lms_source import ApprenticeSource, SourceConfig, SourceError

KNOWN_TYPES = {
    "video",
    "reading",
    "podcast",
    "powerpoint",
    "quiz",
    "assignment",
    "reflection",
    "checkpoint",
    "live_session",
    "recording_placeholder",
}
QUIZ_TYPES = {
    "single_choice",
    "multiple_choice",
    "true_false",
    "fill_gap",
    "matching",
    "image_matching",
    "ordering",
    "keywords",
}


def inspect_content(bundle):
    """Validate identity/parents before saving. Missing content remains hidden."""
    payload = bundle["payload"]
    module_id = payload["module"]["id"]
    errors = []
    week_ids = [row.get("id") for row in payload["weeks"]]
    components = payload["components"]
    component_ids = [row.get("id") for row in components]
    if (
        any(not isinstance(x, str) or not 1 <= len(x) <= 128 for x in week_ids + component_ids)
        or len(set(week_ids)) != len(week_ids)
        or len(set(component_ids)) != len(component_ids)
    ):
        raise SourceError("invalid_entity_identity")
    if any(w.get("module_catalogue_id") != module_id for w in payload["weeks"]):
        raise SourceError("wrong_module_parent")
    quizzes = {str(q["id"]): q for q in payload["quizzes"]}
    from apps.learning.lms_grading import NATIVE_ENGINE, _scrub_answer_key

    if len(quizzes) != len(payload["quizzes"]):
        raise SourceError("duplicate_quiz")
    for component in components:
        key = component["id"]
        kind = component.get("type")
        values = component.get("settings")
        if component.get("module_catalogue_id") != module_id or component.get("week_id") not in week_ids:
            raise SourceError("orphan_component")
        if not isinstance(values, dict):
            raise SourceError("invalid_component_settings")
        if kind not in KNOWN_TYPES:
            errors.append(f"unsupported_type:{key}")
        if component.get("engine") != "native":
            errors.append(f"unsupported_legacy:{key}")
        if kind in {"video", "podcast", "powerpoint"} and not component.get("assets"):
            errors.append(f"missing_media:{key}")
        if any(not media_supported(asset.get("uri")) for asset in component.get("assets", [])):
            errors.append(f"unsupported_media:{key}")
        if kind in {"video", "podcast"}:
            if playback_policy(values) is None:
                errors.append(f"playback_policy_review:{key}")
        if kind == "reading" and not (
            values.get("readingContent") or component.get("description") or component.get("assets")
        ):
            errors.append(f"empty_reading:{key}")
        if kind in {"live_session", "recording_placeholder"}:
            errors.append(f"recording_or_schedule_review:{key}")
        if (
            kind == "assignment"
            or component.get("workplace_evidence_required")
            or component.get("tutor_validation_required")
        ):
            errors.append(f"evidence_workflow_required:{key}")
        if kind == "quiz":
            quiz = quizzes.get(str(values.get("linkedQuizId")))
            if not quiz or not quiz.get("questions"):
                errors.append(f"missing_quiz:{key}")
            elif quiz.get("engine") != NATIVE_ENGINE or any(
                q.get("type") not in QUIZ_TYPES or not q.get("answers") for q in quiz["questions"]
            ):
                errors.append(f"unsupported_quiz:{key}")
            elif quiz.get("limit_attempts") and not (
                isinstance(values.get("attemptsAllowed"), int) and values["attemptsAllowed"] > 0
            ):
                errors.append(f"attempt_policy_review:{key}")
            else:
                # Private question/pair images need their own scoped asset grants.
                # Do not approve a quiz that would render broken or unscoped images.
                safe = _scrub_answer_key(quiz)
                if not quiz_images_supported(safe["questions"]):
                    errors.append(f"quiz_image_grant_required:{key}")
    if not components:
        errors.append("empty_curriculum")
    return errors


@transaction.atomic
def _start(source_id, *, enable_new=False):
    connection, _ = LmsConnection.objects.get_or_create(source_id=source_id, defaults={"enabled": enable_new})
    connection = LmsConnection.objects.select_for_update().get(pk=connection.pk)
    now = timezone.now()
    if connection.sync_lease and connection.lease_expires_at and connection.lease_expires_at > now:
        raise ServiceError("sync_in_progress", "A source synchronisation is already running.", status=409)
    if connection.sync_lease:
        LmsSyncRun.objects.filter(connection=connection, status="running").update(
            status="failed", error_code="lease_expired", finished_at=now
        )
    lease = uuid4()
    connection.sync_lease = lease
    connection.lease_expires_at = now + timedelta(minutes=15)
    connection.save(update_fields=["sync_lease", "lease_expires_at", "updated_at"])
    run = LmsSyncRun.objects.create(connection=connection, lease=lease)
    return connection, run, lease


@transaction.atomic
def _finish(connection_id, run_id, lease, items, contents, cursor, metrics):
    connection = LmsConnection.objects.select_for_update().get(pk=connection_id)
    if connection.sync_lease != lease or connection.lease_expires_at <= timezone.now():
        raise SourceError("sync_lease_lost")
    now = timezone.now()
    created = changed = 0
    for item in items:
        course, is_new = LmsCourse.objects.get_or_create(connection=connection, external_id=item.external_id)
        created += int(is_new)
        course.source_present = item.op != "delete"
        course.inventory_revision = item.revision
        course.synced_at = now
        if item.payload:
            course.source_metadata = item.payload.model_dump()
            course.source_title = item.payload.title
        # Save source fields only: publication and all staff edits are independent.
        course.save(
            update_fields=[
                "source_present",
                "inventory_revision",
                "synced_at",
                "source_metadata",
                "source_title",
                "updated_at",
            ]
        )
    for external_id, bundle in contents.items():
        course = LmsCourse.objects.get(connection=connection, external_id=external_id)
        errors = inspect_content(bundle)
        revision, new = LmsContentRevision.objects.get_or_create(
            source_course=course,
            fingerprint=bundle["fingerprint"],
            defaults={
                "payload": bundle["payload"],
                "source_as_of": bundle["source_as_of"],
                "readiness_errors": errors,
                "component_count": len(bundle["payload"]["components"]),
                "week_count": len(bundle["payload"]["weeks"]),
                "supported": not errors,
            },
        )
        changed += int(new)
        course.latest_revision = revision
        course.content_inventory_revision = course.inventory_revision
        course.save(update_fields=["latest_revision", "content_inventory_revision", "updated_at"])
    connection.changes_cursor = cursor
    connection.last_success_at = now
    connection.last_error_code = ""
    connection.sync_lease = None
    connection.lease_expires_at = None
    connection.save(
        update_fields=[
            "changes_cursor",
            "last_success_at",
            "last_error_code",
            "sync_lease",
            "lease_expires_at",
            "updated_at",
        ]
    )
    result = {
        **metrics,
        "new_courses": created,
        "new_revisions": changed,
        "inventory_items": len(items),
        "content_modules": len(contents),
    }
    LmsSyncRun.objects.filter(pk=run_id, lease=lease).update(
        status="succeeded", metrics=result, finished_at=now
    )
    return result


def sync_source(*, content_module_ids=(), full=False, source_factory=None):
    from .lms_live import live_enabled

    if live_enabled():
        from .lms_registry import sync_registry

        return sync_registry(source_factory=source_factory)
    config = SourceConfig.from_env()
    config.validate()
    connection, run, lease = _start(config.source_id)
    source = None
    try:
        with source_factory() if source_factory else ApprenticeSource(config) as source:
            capabilities = source.capabilities()
            if connection.changes_cursor and not full:
                try:
                    delta = source.changes(connection.changes_cursor)
                    items, cursor = delta.items, delta.changes_cursor
                except SourceError as exc:
                    if exc.code not in {"cursor_expired", "source_http_error"} or exc.status not in (
                        400,
                        410,
                    ):
                        raise
                    items, cursor = source.snapshot()
            else:
                items, cursor = source.snapshot()
            by_id = {item.external_id: item for item in items}
            requested = set(content_module_ids)
            contents = {}
            if requested and not capabilities["capabilities"].get("content"):
                raise SourceError("content_not_supported")
            existing = {
                row.external_id: row
                for row in LmsCourse.objects.filter(connection=connection, external_id__in=requested)
            }
            for module_id in sorted(requested):
                item = by_id.get(module_id)
                old = existing.get(module_id)
                if item and item.op == "delete":
                    continue
                if item is None and (old is None or not old.source_present):
                    raise SourceError("module_not_in_inventory")
                inventory_revision = item.revision if item else old.inventory_revision
                if old and old.latest_revision_id and old.content_inventory_revision == inventory_revision:
                    continue
                contents[module_id] = source.content(module_id)
                if contents[module_id]["payload"]["module"]["id"] != module_id:
                    raise SourceError("wrong_module")
                inspect_content(contents[module_id])
            # Reject a cross-phase race rather than binding new content to old
            # inventory/group metadata. Nothing local has been published yet.
            if contents:
                final = source.changes(cursor)
                if final.items:
                    raise SourceError("source_changed_during_sync")
                cursor = final.changes_cursor
            return _finish(connection.pk, run.pk, lease, items, contents, cursor, vars(source.metrics))
    except (SourceError, ServiceError) as exc:
        code = exc.code
        with transaction.atomic():
            LmsSyncRun.objects.filter(pk=run.pk, lease=lease, status="running").update(
                status="failed", error_code=code, finished_at=timezone.now()
            )
            LmsConnection.objects.filter(pk=connection.pk, sync_lease=lease).update(
                sync_lease=None, lease_expires_at=None, last_error_code=code
            )
        raise
    except Exception:
        # Persist a non-sensitive code, never exception text or source bodies.
        with transaction.atomic():
            LmsSyncRun.objects.filter(pk=run.pk, lease=lease, status="running").update(
                status="failed", error_code="sync_failed", finished_at=timezone.now()
            )
            LmsConnection.objects.filter(pk=connection.pk, sync_lease=lease).update(
                sync_lease=None, lease_expires_at=None, last_error_code="sync_failed"
            )
        raise
