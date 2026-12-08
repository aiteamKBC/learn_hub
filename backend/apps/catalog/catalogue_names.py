"""Canonical catalogue names and a shared transaction lock for concurrent creates."""

import hashlib
import unicodedata

from django.db import connection

from core.errors import ServiceError


def key(value):
    return " ".join(unicodedata.normalize("NFKC", value).split()).casefold()


def require_unique(rows, field, name, *, namespace, exclude=None):
    canonical = key(name)
    lock = int.from_bytes(
        hashlib.blake2b(f"{namespace}:{canonical}".encode(), digest_size=8).digest(), "big", signed=True
    )
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [lock])
    for identity, existing in rows.values_list("pk", field):
        if identity != exclude and key(existing) == canonical:
            raise ServiceError(
                "duplicate_name",
                f"A {namespace} with this name already exists. Choose the existing one.",
                status=409,
            )
