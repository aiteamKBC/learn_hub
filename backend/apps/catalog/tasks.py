"""Catalog background jobs (Celery)."""

from celery import shared_task

from core.tenancy import tenant_context

from . import resources


@shared_task(name="catalog.purge_unused_files")
def purge_unused_files_task() -> int:
    with tenant_context(staff=True):
        return resources.purge_unused()


@shared_task(name="catalog.sync_lms_content")
def sync_lms_content_task():
    from core.errors import ServiceError

    from .lms_models import LmsConnection, LmsCourse
    from .lms_source import SourceConfig, SourceError
    from .lms_sync import sync_source

    config = SourceConfig.from_env()
    if not config.enabled:
        return {"status": "disabled"}
    connection = LmsConnection.objects.filter(source_id=config.source_id, enabled=True).first()
    if not connection:
        return {"status": "disabled"}
    modules = list(
        LmsCourse.objects.filter(
            connection=connection, latest_revision__isnull=False, source_present=True
        ).values_list("external_id", flat=True)[:10]
    )
    try:
        with tenant_context(staff=True):
            result = sync_source(content_module_ids=modules)
            from .lms_live import live_enabled

            if live_enabled():
                from .lms_bunny import refresh

                try:
                    result.update(refresh(source_id=config.source_id))
                except ServiceError as error:
                    result["bunny_error"] = error.code
            return result
    except (SourceError, ServiceError) as exc:
        return {"status": "deferred", "code": exc.code}


@shared_task(name="catalog.sync_lms_catalogue_requested")
def sync_lms_catalogue_requested_task(*, source_id, actor_id, lease):
    from django.core.cache import cache

    from apps.identity.models import User
    from core.errors import ServiceError

    from .lms_jobs import request_key
    from .lms_registry import sync_registry
    from .lms_source import SourceConfig, SourceError

    key = request_key(source_id)
    try:
        config = SourceConfig.from_env()
        if config.source_id != source_id or cache.get(key) != lease:
            return {"status": "cancelled"}
        actor = User.objects.filter(pk=actor_id, is_active=True, is_staff=True).first()
        if actor is None:
            return {"status": "forbidden"}
        with tenant_context(staff=True):
            result = sync_registry(actor=actor)
            from .lms_bunny import refresh

            try:
                result.update(refresh(source_id=source_id))
                cache.delete("lms-bunny-error:" + source_id)
            except ServiceError as error:
                cache.set("lms-bunny-error:" + source_id, error.code, timeout=600)
                result["bunny_error"] = error.code
            return result
    except (SourceError, ServiceError) as error:
        return {"status": "deferred", "code": error.code}
    finally:
        if cache.get(key) == lease:
            cache.delete(key)
