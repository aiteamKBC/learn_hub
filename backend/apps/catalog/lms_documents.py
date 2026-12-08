"""Selected, authenticated office-file previews. Source bytes are never a curriculum mirror."""

import base64
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import timedelta
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit
from uuid import uuid4
from zipfile import BadZipFile, ZipFile

import httpx
from django.core.cache import cache
from django.http import HttpResponse
from django.utils import timezone

from core.errors import ServiceError
from core.lms_content import legacy_file_reference

# Real Source presentations reach 103 MiB; keep the selected download bounded.
MAX_INPUT = 128 * 1024 * 1024
MAX_PDF = 50 * 1024 * 1024
TTL = 240


def selected(source_id, component_id, asset_id):
    from apps.learning.lms_services import component_for

    from .lms_review import listing
    from .lms_review_preview import context

    row = listing(source_id)
    item = component_for(context(row), component_id)
    asset = next((a for a in item.get("assets", []) if a["id"] == asset_id), None)
    if not asset or not document_asset(asset):
        raise ServiceError("not_found", "Choose a document linked to this activity.", status=404)
    identity = json.dumps([str(row.pk), component_id, asset_id, asset["uri"], row.inventory_revision])
    return row, asset, "lms-document-pdf:" + hashlib.sha256(identity.encode()).hexdigest()


def document_asset(asset):
    return (
        asset["kind"] in {"document", "powerpoint"}
        or (asset["kind"] == "reading" and urlsplit(asset["uri"]).path.lower().endswith(".pdf"))
        or (asset["kind"] == "external_link" and legacy_file_reference(asset["uri"]))
    )


def safe_storage_url(url):
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
        path = unquote(parts.path)
        if "\\" in path or any(part in {".", ".."} for part in path.split("/")):
            return False
        known = (
            host.endswith(".blob.core.windows.net")
            or bool(re.fullmatch(r"[a-z0-9.-]+\.s3[.-][a-z0-9-]+\.amazonaws\.com", host))
            or (
                host in {"kentbusinesscollege.org", "www.kentbusinesscollege.org"}
                and parts.path.startswith("/wp-content/uploads/")
            )
        )
        return (
            parts.scheme == "https"
            and not parts.username
            and not parts.password
            and parts.port in {None, 443}
            and known
        )
    except (ValueError, TypeError):
        return False


def read_file(url):
    if not safe_storage_url(url):
        raise ServiceError(
            "document_preview_unavailable", "Open this file using its original link.", status=409
        )
    try:
        with httpx.Client(
            timeout=httpx.Timeout(35, connect=5), trust_env=False, follow_redirects=False
        ) as client:
            with client.stream("GET", url) as response:
                if response.status_code != 200:
                    raise ValueError()
                if int(response.headers.get("Content-Length", 0)) > MAX_INPUT:
                    raise ServiceError(
                        "document_too_large",
                        "This file is too large for inline preview. Open the original file.",
                        status=409,
                    )
                data = bytearray()
                for chunk in response.iter_bytes(chunk_size=64 * 1024):
                    if len(data) + len(chunk) > MAX_INPUT:
                        raise ServiceError(
                            "document_too_large",
                            "This file is too large for inline preview. Open the original file.",
                            status=409,
                        )
                    data.extend(chunk)
                return bytes(data), response.headers.get("Content-Type", "").split(";", 1)[0]
    except (httpx.HTTPError, ValueError):
        raise ServiceError(
            "document_unavailable",
            "This file is temporarily unavailable. Refresh its original link.",
            status=503,
        ) from None


def extension(data, mime, kind):
    if data.startswith(b"%PDF-"):
        return ".pdf"
    if data.startswith(bytes.fromhex("d0cf11e0a1b11ae1")):
        return ".ppt" if kind == "powerpoint" or mime == "application/vnd.ms-powerpoint" else ".doc"
    try:
        with ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            if (
                len(entries) > 10000
                or sum(i.file_size for i in entries) > 150 * 1024 * 1024
                or any(i.flag_bits & 1 or i.filename.lower().endswith("vbaproject.bin") for i in entries)
            ):
                raise ValueError()
            for name, suffix in (("ppt/presentation.xml", ".pptx"), ("word/document.xml", ".docx")):
                if name in archive.namelist():
                    return suffix
    except (BadZipFile, ValueError, OSError):
        pass
    raise ServiceError(
        "document_format_unavailable", "This file needs its original application to open.", status=409
    )


def convert(data, suffix, *, presentation=False):
    if presentation and suffix != ".ppt":
        raise ValueError("Presentation conversion requires an original PPT file.")
    if suffix == ".pdf":
        return data
    binary = (
        os.getenv("LEARNHUB_OFFICE_BINARY", "").strip()
        or shutil.which("soffice")
        or shutil.which("libreoffice")
    )
    if binary and not Path(binary).is_file():
        binary = None
    if not binary and sys.platform != "win32":
        raise ServiceError(
            "document_renderer_unavailable",
            "Inline preview is temporarily unavailable. Open the original file.",
            status=503,
        )
    root = Path(tempfile.gettempdir()) / "learnhub-office-preview"
    root.mkdir(mode=0o700, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="selected-", dir=root) as temporary:
        directory = Path(temporary).resolve()
        if not directory.is_relative_to(root.resolve()) or directory == root.resolve():
            raise ServiceError(
                "document_conversion_failed", "The document preview could not be prepared.", status=503
            )
        output_format = "pptx" if presentation else "pdf"
        source, target = directory / ("material" + suffix), directory / ("material." + output_format)
        source.write_bytes(data)
        try:
            if binary:
                profile = directory / "profile"
                (profile / "user").mkdir(parents=True)
                (profile / "user/registrymodifications.xcu").write_text(
                    '<oor:items xmlns:oor="http://openoffice.org/2001/registry"><item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop></item></oor:items>',
                    encoding="utf-8",
                )
                subprocess.run(  # noqa: S603 - configured binary; generated private paths, no shell.
                    [
                        binary,
                        f"-env:UserInstallation={profile.as_uri()}",
                        "--headless",
                        "--norestore",
                        "--nodefault",
                        "--convert-to",
                        output_format,
                        "--outdir",
                        str(directory),
                        str(source),
                    ],
                    check=True,
                    capture_output=True,
                    timeout=75,
                )
            else:
                # Match the existing Source converter on Windows development machines.
                # Files are read-only, no window opens, and existing presentations stay open.
                def literal(value):
                    return "'" + str(value).replace("'", "''") + "'"

                app = "PowerPoint.Application" if suffix in {".ppt", ".pptx"} else "Word.Application"
                save_format = 24 if presentation else 32  # PowerPoint Open XML presentation or PDF
                opening = (
                    f"$deck=$app.Presentations.Open({literal(source)},$true,$false,$false);$deck.SaveAs({literal(target)},{save_format})"
                    if app.startswith("PowerPoint")
                    else f"$deck=$app.Documents.Open({literal(source)},$false,$true,$false);$deck.ExportAsFixedFormat({literal(target)},17)"
                )
                collection = "Presentations" if app.startswith("PowerPoint") else "Documents"
                script = f"$ErrorActionPreference='Stop';$app=New-Object -ComObject {app};$before=$app.{collection}.Count;$security=$app.AutomationSecurity;$app.AutomationSecurity=3;try {{{opening}}} finally {{if($deck){{$deck.Close()}};$app.AutomationSecurity=$security;if($before -eq 0 -and $app.{collection}.Count -eq 0){{$app.Quit()}}}}"
                encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
                powershell = shutil.which("powershell.exe")
                if not powershell:
                    raise OSError("The document converter is unavailable")
                subprocess.run(  # noqa: S603 - fixed script and escaped, generated local paths only.
                    [powershell, "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
                    check=True,
                    capture_output=True,
                    timeout=75,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
            if not target.is_file() or not 0 < target.stat().st_size <= MAX_PDF:
                raise ValueError()
            result = target.read_bytes()
            if presentation:
                if extension(result, "", "powerpoint") != ".pptx":
                    raise ValueError()
            elif not result.startswith(b"%PDF-"):
                raise ValueError()
            return result
        except (OSError, subprocess.SubprocessError, ValueError):
            raise ServiceError(
                "document_conversion_failed",
                "This file could not be previewed. Open the original file.",
                status=503,
            ) from None


def ensure_pdf(asset, key, grant):
    if cache.get(key) is None:
        lock, lease = "lms-document-converter:lock", uuid4().hex
        if not cache.add(lock, lease, timeout=120):
            raise ServiceError(
                "document_preparing", "Another document is being prepared. Try again shortly.", status=409
            )
        try:
            resource = grant()
            data, mime = read_file(resource["url"])
            result = convert(data, extension(data, mime, resource.get("kind", asset["kind"])))
            cache.set(key, result, timeout=TTL)
        finally:
            if cache.get(lock) == lease:
                cache.delete(lock)


def prepare(source_id, component_id, asset_id):
    from .lms_review_preview import media

    row, asset, key = selected(source_id, component_id, asset_id)
    ensure_pdf(asset, key, lambda: media(row.pk, component_id, asset_id))
    return {
        "url": f"/api/v1/console/lms-sources/{row.pk}/review/activities/{quote(component_id, safe='')}/assets/{quote(asset_id, safe='')}/preview.pdf",
        "expires_at": (timezone.now() + timedelta(seconds=TTL)).isoformat(),
    }


def pdf(source_id, component_id, asset_id):
    from .lms_review_preview import media

    row, asset, key = selected(source_id, component_id, asset_id)
    return pdf_bytes(asset, key, lambda: media(row.pk, component_id, asset_id))


def pdf_bytes(asset, key, grant):
    ensure_pdf(asset, key, grant)
    data = cache.get(key)
    if not isinstance(data, bytes):
        raise ServiceError("document_preview_expired", "Refresh the document preview.", status=409)
    return data


def learner_document(user, access_id, component_id, asset_id, *, content=False):
    from apps.learning import lms_services

    # Check current rights and the selected Source association even on cache hits.
    access = lms_services.access_for(user, access_id)
    component = lms_services.component_for(access, component_id, refresh=True)
    asset = next((a for a in component.get("assets", []) if a["id"] == asset_id), None)
    if not asset or not document_asset(asset):
        raise ServiceError("not_found", "Choose a document linked to this activity.", status=404)
    identity = json.dumps([str(access.pk), str(access.revision_id), component_id, asset_id, asset["uri"]])
    key = "lms-learner-document-pdf:" + hashlib.sha256(identity.encode()).hexdigest()

    def grant():
        from redis.exceptions import RedisError

        from .lms_source import SourceError

        try:
            return lms_services.authorised_media(user, access, component_id, asset)
        except (SourceError, RedisError, OSError):
            raise ServiceError(
                "media_unavailable", "This file is temporarily unavailable. Refresh to try again.", status=503
            ) from None

    if content:
        return pdf_bytes(asset, key, grant)
    ensure_pdf(asset, key, grant)
    return {
        "url": f"/api/v1/learning/lms/{access.pk}/components/{quote(component_id, safe='')}/assets/{quote(asset_id, safe='')}/preview.pdf",
        "expires_at": (timezone.now() + timedelta(seconds=TTL)).isoformat(),
    }


def pdf_response(request, data):
    headers = {
        "Cache-Control": "private, no-store",
        "Content-Disposition": 'inline; filename="learning-material.pdf"',
        "X-Content-Type-Options": "nosniff",
        "Accept-Ranges": "bytes",
        "X-Frame-Options": "SAMEORIGIN",
    }
    requested = request.headers.get("Range")
    if requested:
        match = re.fullmatch(r"bytes=(\d{0,20})-(\d{0,20})", requested)
        if not match or not any(match.groups()):
            return HttpResponse(status=416, headers={**headers, "Content-Range": f"bytes */{len(data)}"})
        first, last = match.groups()
        start = int(first) if first else max(0, len(data) - int(last))
        end = min(int(last), len(data) - 1) if first and last else len(data) - 1
        if not start <= end or start >= len(data):
            return HttpResponse(status=416, headers={**headers, "Content-Range": f"bytes */{len(data)}"})
        return HttpResponse(
            data[start : end + 1],
            status=206,
            content_type="application/pdf",
            headers={**headers, "Content-Range": f"bytes {start}-{end}/{len(data)}"},
        )
    return HttpResponse(data, content_type="application/pdf", headers=headers)
