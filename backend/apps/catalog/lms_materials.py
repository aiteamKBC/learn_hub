"""Immutable, private LearnHub uploads. Source files are never copied or overwritten."""

import hashlib
import io
from datetime import timedelta
from pathlib import PurePosixPath
from uuid import uuid4
from zipfile import BadZipFile, ZipFile

import httpx
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from core import storage
from core.errors import ServiceError

MAX_BYTES = 50 * 1024 * 1024
TYPES = {
    ".pdf": ("document", "application/pdf"),
    ".docx": ("document", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    ".pptx": ("powerpoint", "application/vnd.openxmlformats-officedocument.presentationml.presentation"),
    ".png": ("image", "image/png"),
    ".jpg": ("image", "image/jpeg"),
    ".jpeg": ("image", "image/jpeg"),
    ".mp4": ("video", "video/mp4"),
    ".mp3": ("podcast", "audio/mpeg"),
    ".wav": ("podcast", "audio/wav"),
}


def valid(data, extension):
    signatures = {
        ".pdf": b"%PDF-",
        ".png": b"\x89PNG\r\n\x1a\n",
        ".jpg": b"\xff\xd8\xff",
        ".jpeg": b"\xff\xd8\xff",
    }
    if extension in signatures:
        return data.startswith(signatures[extension])
    if extension == ".mp4":
        return data[4:8] == b"ftyp"
    if extension == ".mp3":
        return data.startswith(b"ID3") or len(data) > 2 and data[0] == 255 and data[1] & 224 == 224
    if extension == ".wav":
        return data.startswith(b"RIFF") and data[8:12] == b"WAVE"
    try:
        with ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            names = {entry.filename for entry in entries}
            return (
                len(entries) <= 10000
                and sum(entry.file_size for entry in entries) <= 150 * 1024 * 1024
                and not any("vbaproject" in name.lower() for name in names)
                and "[Content_Types].xml" in names
                and (
                    "word/document.xml" in names if extension == ".docx" else "ppt/presentation.xml" in names
                )
            )
    except (BadZipFile, ValueError):
        return False


def assert_unused_image(item, identities):
    from apps.learning.lms_grading import _parse_image_matching_answer

    uris = {a["uri"] for a in item.get("assets", []) if a["id"] in identities and a["kind"] == "image"}
    for question in (item.get("quiz") or {}).get("questions", []):
        references = {question.get("imageUrl")}
        if question["type"] == "image_matching":
            references.update(
                _parse_image_matching_answer(a["text"]).get("imageUrl") for a in question.get("answers", [])
            )
        if references & uris:
            raise ServiceError(
                "file_in_use",
                "Upload the new image as another resource, select it in the quiz, then remove the old image.",
                status=409,
            )


@transaction.atomic
def upload(*, source_id, component_id, expected_version, file, replace_asset=""):
    from apps.learning.lms_services import component_for

    from . import lms_overrides, lms_review
    from .lms_review_preview import context

    row = lms_review.listing(source_id, lock=True)
    previous = lms_review.check_version(row, expected_version)
    raw = lms_overrides.raw_outline(row, refresh=True)
    item = component_for(context(row), component_id, refresh=True)
    if replace_asset and replace_asset not in {a["id"] for a in item.get("assets", [])}:
        raise ServiceError("asset_changed", "Choose a current resource to replace.", status=409)
    if replace_asset:
        assert_unused_image(item, {replace_asset})
    extension = PurePosixPath(file.name.replace("\\", "/")).suffix.lower()
    if extension not in TYPES or not 0 < file.size <= MAX_BYTES:
        raise ServiceError("file_type", "Choose PDF, DOCX, PPTX, PNG, JPG, MP4, MP3 or WAV up to 50 MB.")
    data = file.read(MAX_BYTES + 1)
    if len(data) != file.size or not valid(data, extension):
        raise ServiceError("file_rejected", "This file does not match its document or media format.")
    if not storage.configured():
        raise ServiceError(
            "files_unavailable",
            "Private LearnHub storage needs to be configured before uploading.",
            status=503,
        )
    filename = (slugify(PurePosixPath(file.name.replace("\\", "/")).stem)[:80] or "material") + extension
    key = f"lms-materials/{row.pk}/{uuid4().hex}/{filename}"
    uri = "/learnhub-materials/" + str(row.pk) + "/" + key.split("/")[-2] + "/" + filename
    identity = hashlib.sha256(("quiz-image\0" + uri).encode()).hexdigest()[:24]
    kind, mime = TYPES[extension]
    try:
        with storage.client() as client:
            response = client.put(
                storage.upload_url(key),
                headers={
                    "x-ms-blob-type": "BlockBlob",
                    "Content-Type": mime,
                    "Content-Length": str(len(data)),
                },
                content=data,
            )
            response.raise_for_status()
    except (httpx.HTTPError, storage.StorageNotConfigured):
        raise ServiceError(
            "files_unavailable", "The upload did not finish. Please try again.", status=503
        ) from None
    asset = {"id": identity, "kind": kind, "uri": uri, "filename": filename, "origin": "local"}
    row.mapping_info = {
        **row.mapping_info,
        "material_files": {
            **row.mapping_info.get("material_files", {}),
            identity: {
                **asset,
                "storage_key": key,
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "component_id": component_id,
            },
        },
    }
    policy = lms_overrides.rules(row, draft=True)
    entry = policy.setdefault("component:" + component_id, {"mode": "protect"})
    files = entry.setdefault("assets", {"added": {}, "removed": []})
    files["added"][identity] = asset
    if replace_asset:
        files["added"].pop(replace_asset, None)
        files["removed"] = list(dict.fromkeys([*files["removed"], replace_asset]))
    return lms_overrides.persist(row, previous, expected_version, raw, policy)


@transaction.atomic
def change(*, source_id, component_id, expected_version, asset_id, operation):
    from apps.learning.lms_services import component_for

    from . import lms_overrides, lms_review
    from .lms_review_preview import context

    row = lms_review.listing(source_id, lock=True)
    previous = lms_review.check_version(row, expected_version)
    raw = lms_overrides.raw_outline(row, refresh=True)
    item = component_for(context(row), component_id, refresh=True)
    policy = lms_overrides.rules(row, draft=True)
    entry = policy.setdefault("component:" + component_id, {"mode": "protect"})
    if operation == "restore_source":
        assert_unused_image(item, {a["id"] for a in item.get("assets", []) if a.get("origin") == "local"})
        entry.pop("assets", None)
    else:
        if asset_id not in {a["id"] for a in item.get("assets", [])}:
            raise ServiceError("asset_changed", "Choose a current resource.", status=409)
        assert_unused_image(item, {asset_id})
        files = entry.setdefault("assets", {"added": {}, "removed": []})
        files["added"].pop(asset_id, None)
        files["removed"] = list(dict.fromkeys([*files["removed"], asset_id]))
    return lms_overrides.persist(row, previous, expected_version, raw, policy)


def grant(row, component_id, asset):
    record = row.mapping_info.get("material_files", {}).get(asset["id"])
    if (
        not record
        or record.get("component_id") != component_id
        or record["uri"] != asset["uri"]
        or not record["storage_key"].startswith(f"lms-materials/{row.pk}/")
    ):
        raise ServiceError("not_found", "This local file does not belong to this activity.", status=404)
    try:
        return {
            "url": storage._sas(record["storage_key"], "r", timedelta(minutes=5)),
            "kind": record["kind"],
            "expires_at": (timezone.now() + timedelta(minutes=5)).isoformat(),
        }
    except (httpx.HTTPError, storage.StorageNotConfigured):
        raise ServiceError(
            "files_unavailable", "Private LearnHub storage is temporarily unavailable.", status=503
        ) from None
