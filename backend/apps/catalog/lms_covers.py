"""Stable cover routes; expiring Source storage grants are never persisted."""

import hashlib
import json
from datetime import datetime
from functools import cache as memoize
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from django.core.cache import cache
from django.http import HttpResponseRedirect
from django.utils import timezone
from redis.exceptions import RedisError

from core.errors import ServiceError

from .lms_live import LiveSource, is_live
from .lms_source import SourceConfig, SourceError


@memoize
def recovered_covers():
    """Exact originals recovered from the Source's checked cover manifest."""
    return json.loads(Path(__file__).with_name("lms_cover_assets.json").read_text(encoding="utf-8"))


def canonical_image(uri):
    parts = urlsplit(str(uri or ""))
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))


def image_url(row, *, console=False):
    source = (
        row.__dict__.get("source_cover_url")
        if "source_cover_url" in row.__dict__
        else (row.source_metadata or {}).get("cover_image_url")
    )
    chosen = row.image_url or source or ""
    original = bool(source and canonical_image(chosen) == canonical_image(source))
    recovered = recovered_covers().get(row.external_id)
    if original and recovered and canonical_image(source) == recovered["source_uri"]:
        return recovered["image_url"]
    if original and is_live(row.latest_revision):
        return (
            f"/api/v1/console/lms-sources/{row.pk}/cover"
            if console
            else f"/api/v1/catalog/lms-covers/{row.pk}"
        )
    return chosen


def redirect(row):
    config = SourceConfig.from_env()
    if config.source_id != row.connection.source_id or not row.source_present:
        raise ServiceError("cover_unavailable", "The course image is unavailable.", status=404)
    source = (row.source_metadata or {}).get("cover_image_url")
    key = (
        "lms-cover-grant:v2:"
        + hashlib.sha256(
            f"{config.source_id}:{canonical_image(source) if source else row.external_id}".encode()
        ).hexdigest()
    )
    try:
        result = cache.get(key)
        if result is None:
            if cache.get(key + ":unavailable"):
                raise SourceError("cover_unavailable")
            # Cover fallbacks must not occupy application workers for three long retries.
            with LiveSource(config, timeout=5, max_attempts=1) as reader:
                result = reader.cover(row.external_id)
            ttl = (
                int(
                    (
                        datetime.fromisoformat(result["expires_at"].replace("Z", "+00:00")) - timezone.now()
                    ).total_seconds()
                )
                - 30
            )
            if ttl <= 0:
                raise SourceError("cover_expired")
            cache.set(key, result, timeout=min(180, ttl))
    except (SourceError, RedisError, OSError):
        try:
            cache.set(key + ":unavailable", True, timeout=10)
        except (RedisError, OSError):
            pass
        raise ServiceError(
            "cover_unavailable", "The course image is temporarily unavailable.", status=503
        ) from None
    response = HttpResponseRedirect(result["url"])
    remaining = (
        int(
            (
                datetime.fromisoformat(result["expires_at"].replace("Z", "+00:00")) - timezone.now()
            ).total_seconds()
        )
        - 30
    )
    response["Cache-Control"] = f"private, max-age={max(0, min(90, remaining))}"
    return response
