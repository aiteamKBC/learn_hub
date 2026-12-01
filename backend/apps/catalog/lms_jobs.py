"""Bounded catalogue refresh requests; curriculum bodies are never queued/copied."""

import hashlib
from uuid import uuid4

from django.core.cache import cache
from redis.exceptions import RedisError

from core.errors import ServiceError

from .lms_source import SourceConfig


def request_key(source_id):
    return "lms-sync-request:" + hashlib.sha256(source_id.encode()).hexdigest()


def request_catalogue_sync(actor):
    config = SourceConfig.from_env()
    config.validate()
    key = request_key(config.source_id)
    lease = uuid4().hex
    try:
        acquired = cache.add(key, lease, timeout=600)
    except (RedisError, OSError):
        raise ServiceError(
            "sync_queue_unavailable", "The catalogue refresh is temporarily unavailable.", status=503
        ) from None
    if acquired:
        from .tasks import sync_lms_catalogue_requested_task

        try:
            sync_lms_catalogue_requested_task.apply_async(
                kwargs={"source_id": config.source_id, "actor_id": str(actor.pk), "lease": lease}, retry=False
            )
        except Exception:  # noqa: BLE001 — broker transports expose different connection exceptions.
            if cache.get(key) == lease:
                cache.delete(key)
            raise ServiceError(
                "sync_queue_unavailable",
                "The catalogue refresh could not be queued. Please try again.",
                status=503,
            ) from None
    return {
        name: 0
        for name in (
            "new_courses",
            "new_revisions",
            "inventory_items",
            "content_modules",
            "requests",
            "response_bytes",
            "retries",
        )
    } | {"queued": True}
