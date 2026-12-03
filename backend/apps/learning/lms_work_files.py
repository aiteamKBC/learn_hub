"""Private project evidence. Final files have no browser write grant."""

import io
from datetime import timedelta
from pathlib import PurePosixPath
from uuid import uuid4
from zipfile import BadZipFile, ZipFile

import httpx
from django.core.cache import cache
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils.text import slugify
from redis.exceptions import RedisError

from core import html, storage
from core.errors import ServiceError

from .lms_sale_access import assert_component
from .lms_services import access_for
from .lms_work import work_component
from .lms_work_models import LmsWorkFile

MAX_BYTES = 50 * 1024 * 1024
TYPES = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".mp4": "video/mp4",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".ppt": "application/vnd.ms-powerpoint",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".ppsx": "application/vnd.openxmlformats-officedocument.presentationml.slideshow",
}


def start(*, user, access_id, component_id, filename, purpose, size_bytes):
    access = access_for(user, access_id)
    try:
        work_component(access, component_id)
    except ServiceError as error:
        if error.code != "not_assignment":
            raise
        from .lms_reflection import work_component as reflection_component

        reflection_component(access, component_id)
        if purpose != "evidence":
            raise ServiceError("file_type", "Use evidence files for this activity reflection.") from None
    if not storage.configured():
        raise ServiceError("files_unavailable", "Private file uploads are not configured.", status=503)
    ext = PurePosixPath(filename.replace("\\", "/")).suffix.lower()
    allowed = {"answer": {".pdf", ".doc", ".docx"}, "presentation": {".ppt", ".pptx"}, "evidence": set(TYPES)}
    if ext not in allowed.get(purpose, set()):
        raise ServiceError("file_type", "Choose a supported file type for this part of your submission.")
    if isinstance(size_bytes, bool) or not isinstance(size_bytes, int) or not 0 < size_bytes <= MAX_BYTES:
        raise ServiceError("file_size", "Files can be up to 50 MB.")
    key = f"lms-work-upload:{user.pk}"
    try:
        cache.add(key, 0, timeout=60)
        count = cache.incr(key)
    except (RedisError, OSError, ValueError):
        raise ServiceError(
            "files_unavailable", "Upload verification is temporarily unavailable.", status=503
        ) from None
    if count > 10:
        raise ServiceError("upload_rate", "Wait a minute before starting more uploads.", status=429)
    safe_name = (slugify(PurePosixPath(filename.replace("\\", "/")).stem)[:80] or "file") + ext
    path = f"lms-work/{access.pk}/{uuid4().hex}/upload/{safe_name}"
    row = LmsWorkFile.objects.create(
        access=access,
        user=user,
        org_id=access.org_id,
        component_id=component_id,
        purpose=purpose,
        filename=html.plain(filename, 255),
        storage_key=path,
        mime_type=TYPES[ext],
        size_bytes=size_bytes,
    )
    return {"file": row}


def upload_content(*, user, access_id, file_id, file):
    """Use the authenticated same-origin route; no cloud CORS or browser write SAS."""
    access = access_for(user, access_id)
    with transaction.atomic():
        row = get_object_or_404(LmsWorkFile.objects.select_for_update(), pk=file_id, access=access)
        assert_component(access, row.component_id, refresh=True)
        if row.status == "ready":
            return row
        if row.status != "uploading":
            raise ServiceError("file_rejected", "Upload a replacement for this file.")
        if file.size != row.size_bytes or not 0 < file.size <= MAX_BYTES:
            raise ServiceError("file_size", "The file must match the size declared when the upload started.")
        if not row.storage_key.startswith(f"lms-work/{access.pk}/") or "/upload/" not in row.storage_key:
            raise ServiceError("file_unavailable", "This upload cannot be prepared.", status=409)
        try:
            with storage.client() as client:
                file.seek(0)
                response = client.put(
                    storage.upload_url(row.storage_key),
                    headers={
                        "x-ms-blob-type": "BlockBlob",
                        "Content-Type": row.mime_type,
                        "Content-Length": str(file.size),
                    },
                    content=file.file,
                )
                response.raise_for_status()
        except (httpx.HTTPError, storage.StorageNotConfigured):
            raise ServiceError(
                "files_unavailable", "The private upload did not finish. Please try again.", status=503
            ) from None
    return confirm(user=user, access_id=access.pk, file_id=row.pk)


def seal(row):
    staging = row.storage_key
    if not staging.startswith(f"lms-work/{row.access_id}/") or "/upload/" not in staging:
        raise ServiceError("file_unavailable", "This upload cannot be prepared.", status=409)
    final = staging.replace("/upload/", "/ready/", 1)
    with storage.client() as client:
        headers = storage.auth_headers(client)
        found = client.head(storage.blob_url(final), headers=headers)
        if found.status_code == 404:
            uploaded = client.head(storage.blob_url(staging), headers=headers)
            if uploaded.status_code == 404:
                raise ServiceError("not_uploaded", "The file has not finished uploading.", status=409)
            uploaded.raise_for_status()
            if (
                int(uploaded.headers.get("Content-Length", 0)) != row.size_bytes
                or uploaded.headers.get("Content-Type", "").split(";")[0] != row.mime_type
                or not uploaded.headers.get("ETag")
            ):
                raise ServiceError(
                    "file_rejected", "The uploaded file does not match its declared type or size."
                )
            source = storage._sas(staging, "r", timedelta(minutes=5))
            copied = client.put(
                storage.blob_url(final),
                headers={
                    **headers,
                    "x-ms-copy-source": source,
                    "x-ms-source-if-match": uploaded.headers["ETag"],
                    "If-None-Match": "*",
                },
            )
            if copied.status_code not in (201, 202, 412):
                copied.raise_for_status()
            found = client.head(storage.blob_url(final), headers=headers)
        found.raise_for_status()
        state = found.headers.get("x-ms-copy-status")
        if state in {"failed", "aborted"}:
            raise ServiceError("file_rejected", "This file could not be prepared. Upload a replacement.")
        if state != "success":
            raise ServiceError(
                "upload_processing",
                "Your private file is still being prepared. Try confirming again.",
                status=409,
            )
        if (
            int(found.headers.get("Content-Length", 0)) != row.size_bytes
            or found.headers.get("Content-Type", "").split(";")[0] != row.mime_type
        ):
            raise ServiceError("file_rejected", "The prepared file does not match its declared type or size.")
    return final


def validate_file(path, ext, size):
    data = storage.read(path, size if ext in {".docx", ".pptx", ".ppsx"} else min(size, 65536))
    signatures = {
        ".pdf": b"%PDF-",
        ".png": b"\x89PNG\r\n\x1a\n",
        ".jpg": b"\xff\xd8\xff",
        ".jpeg": b"\xff\xd8\xff",
        ".doc": bytes.fromhex("d0cf11e0a1b11ae1"),
        ".ppt": bytes.fromhex("d0cf11e0a1b11ae1"),
    }
    if ext in signatures:
        return data.startswith(signatures[ext])
    if ext == ".mp4":
        return b"ftyp" in data[:32]
    try:
        with ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            expected = "word/document.xml" if ext == ".docx" else "ppt/presentation.xml"
            return (
                expected in archive.namelist()
                and len(entries) <= 10000
                and sum(entry.file_size for entry in entries) <= 150 * 1024 * 1024
                and not any(entry.filename.lower().endswith("vbaproject.bin") for entry in entries)
            )
    except (BadZipFile, ValueError):
        return False


def confirm(*, user, access_id, file_id):
    access = access_for(user, access_id)
    rejected = False
    with transaction.atomic():
        row = get_object_or_404(LmsWorkFile.objects.select_for_update(), pk=file_id, access=access)
        assert_component(access, row.component_id, refresh=True)
        if row.status == "ready":
            return row
        if row.status == "rejected":
            raise ServiceError("file_rejected", "Upload a replacement for this file.")
        try:
            final = seal(row)
            valid = validate_file(final, PurePosixPath(final).suffix.lower(), row.size_bytes)
        except (httpx.HTTPError, storage.StorageNotConfigured):
            raise ServiceError(
                "files_unavailable", "Private storage is temporarily unavailable.", status=503
            ) from None
        except ServiceError as error:
            if error.code != "file_rejected":
                raise
            valid = False
            final = row.storage_key
        row.status = "ready" if valid else "rejected"
        row.storage_key = final
        row.save(update_fields=["status", "storage_key", "updated_at"])
        rejected = not valid
    if rejected:
        raise ServiceError("file_rejected", "This file does not match its supported document format.")
    access_for(user, access.pk, light=True)
    return row


def download(*, user, access_id, file_id):
    access = access_for(user, access_id)
    row = get_object_or_404(LmsWorkFile, pk=file_id, access=access, status="ready")
    assert_component(access, row.component_id, refresh=True)
    result = signed_download(row)
    assert_component(access_for(user, access.pk, light=True), row.component_id, refresh=True)
    return result


def signed_download(row):
    if (
        row.status != "ready"
        or not row.storage_key.startswith(f"lms-work/{row.access_id}/")
        or "/ready/" not in row.storage_key
    ):
        raise ServiceError("file_unavailable", "This private file is unavailable.", status=409)
    try:
        url = storage._sas(row.storage_key, "r", timedelta(minutes=5), PurePosixPath(row.storage_key).name)
    except (httpx.HTTPError, storage.StorageNotConfigured):
        raise ServiceError(
            "files_unavailable", "Private storage is temporarily unavailable.", status=503
        ) from None
    return {"url": url, "expires_in": 300}
