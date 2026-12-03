"""Stable cover routes; expiring Source storage grants are never persisted."""

import hashlib
from urllib.parse import urlsplit

from django.core.cache import cache
from django.http import HttpResponseRedirect
from redis.exceptions import RedisError

from core.errors import ServiceError

from .lms_live import LiveSource, is_live
from .lms_source import SourceConfig, SourceError


def image_url(row, *, console=False):
    source = (
        row.__dict__.get("source_cover_url")
        if "source_cover_url" in row.__dict__
        else (row.source_metadata or {}).get("cover_image_url")
    )
    parsed = urlsplit(str(source or ""))
    private = (parsed.hostname or "").endswith(".blob.core.windows.net") or parsed.path.startswith(
        "/curriculum_api/curriculum/uploads/"
    )
    if private and row.image_url == source and is_live(row.latest_revision):
        return (
            f"/api/v1/console/lms-sources/{row.pk}/cover"
            if console
            else f"/api/v1/catalog/lms-covers/{row.pk}"
        )
    return row.image_url


def redirect(row):
    config = SourceConfig.from_env()
    if config.source_id != row.connection.source_id or not row.source_present:
        raise ServiceError("cover_unavailable", "The course image is unavailable.", status=404)
    source = (row.source_metadata or {}).get("cover_image_url")
    key = "lms-cover-grant:" + hashlib.sha256(f"{row.pk}:{source}".encode()).hexdigest()
    try:
        result = cache.get(key)
        if result is None:
            with LiveSource(config) as reader:
                result = reader.cover(row.external_id)
            cache.set(key, result, timeout=180)
    except (SourceError, RedisError, OSError):
        raise ServiceError(
            "cover_unavailable", "The course image is temporarily unavailable.", status=503
        ) from None
    response = HttpResponseRedirect(result["url"])
    response["Cache-Control"] = "private, no-store"
    return response
