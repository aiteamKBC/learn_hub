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
        return sync_source(content_module_ids=modules)
    except (SourceError, ServiceError) as exc:
        return {"status": "deferred", "code": exc.code}
