"""One-way import of the reviewed LMS inventory; never connects to the source LMS."""

import json
import re
from pathlib import Path

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from django.utils.text import slugify

from core import html
from core.errors import ServiceError

from . import services
from .cache import bump
from .models import Course, CourseInstructor, RecordingSource

IMAGE_LIMIT = 2 * 1024 * 1024
DEFERRED = ("cover_image", "presenter_image")
FLAG_LABELS = {
    "unlinked_module": "No confirmed LMS module link.",
    "missing_presenter": "Confirm who teaches these recordings.",
    "year_unconfirmed": "The module start year is not a confirmed recording year.",
    "archived_module": "The LMS module is archived; check this edition.",
    "unready_files": "Some video files are not ready.",
    "duplicate_recordings": "Several files refer to the same session; check for duplicates.",
    "test_data": "The source contains a test or placeholder name.",
    "missing_photo": "No matching lecturer portrait was available.",
    "copied_edition": "This is a copied listing; review its recording edition before publishing.",
    "overview_missing": "The source did not include a course overview.",
    "cover_review": "Choose a public course cover; recording frames can include attendee details.",
}


def sources_for(courses: list[Course]) -> dict:
    by_id = {course.id: course for course in courses}
    found = {}
    for source in RecordingSource.objects.filter(course_id__in=by_id).defer(*DEFERRED, "references"):
        source.course = by_id[source.course_id]
        found[source.course_id] = source
    return found


def image_response(source: RecordingSource, kind: str, *, private=False) -> HttpResponse:
    raw = source.cover_image if kind == "cover" else source.presenter_image
    mime = source.cover_mime if kind == "cover" else source.presenter_mime
    if not raw or not mime:
        raise ServiceError("not_found", "Image not found.", status=404)
    response = HttpResponse(bytes(raw), content_type=mime)
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store" if private else "public, max-age=300"
    return response


def placeholder_name(value: str) -> bool:
    return bool(re.search(r"\b(?:test|demo)\b|^\s*tutor\s*\d*\s*$", value, re.I))


def name_key(value: str) -> str:
    value = re.sub(r"\b(?:professor|prof|dr|mrs|mr|ms)\b\.?\s*", "", value, flags=re.I)
    return re.sub(r"[^\w]+", " ", value.casefold()).strip()


def image_url(source: RecordingSource, kind: str, *, console=False) -> str:
    if not getattr(source, "cover_mime" if kind == "cover" else "presenter_mime"):
        return ""
    if console:
        return f"/api/v1/console/recording-sources/{source.id}/images/{kind}"
    return f"/api/v1/catalog/courses/{source.course.slug}/source-images/{kind}"


def source_flags(row: dict) -> list[str]:
    flags = ["cover_review"]
    if not html.plain(row.get("description") or "").strip():
        flags.append("overview_missing")
    if not row.get("module_id"):
        flags.append("unlinked_module")
    if not row.get("instructor") or placeholder_name(row.get("instructor") or ""):
        flags.append("missing_presenter")
    if row.get("year_confidence") != "collection_label":
        flags.append("year_unconfirmed")
    if row.get("archived_source"):
        flags.append("archived_module")
    if row["ready"] < row["files"]:
        flags.append("unready_files")
    if row.get("overlapping_recording_occurrences"):
        flags.append("duplicate_recordings")
    if row.get("test_label") or placeholder_name(row.get("instructor") or ""):
        flags.append("test_data")
    if not row.get("instructor_photo"):
        flags.append("missing_photo")
    return flags


def _read_image(root: Path, entry: dict | None) -> tuple[bytes, str]:
    if not entry or not entry.get("ok"):
        return b"", ""
    path = (root / entry["file"]).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ServiceError("bad_bundle", "An image points outside the review folder.")
    if path.stat().st_size > IMAGE_LIMIT:
        raise ServiceError("bad_bundle", "A review image exceeds 2 MB.")
    raw = path.read_bytes()
    mime = entry.get("mime")
    signatures = {
        "image/jpeg": raw.startswith(b"\xff\xd8\xff"),
        "image/png": raw.startswith(b"\x89PNG\r\n\x1a\n"),
        "image/webp": raw.startswith(b"RIFF") and raw[8:12] == b"WEBP",
    }
    if not signatures.get(mime) or not raw:
        raise ServiceError("bad_bundle", "Only JPEG, PNG and WebP review images are accepted.")
    return raw, mime


def read_bundle(root: Path) -> list[dict]:
    """Whitelist metadata; ignore video lists, URLs, tokens and unrelated source data."""
    for name, limit in [("recorded-review.json", 5_000_000), ("image-manifest.json", 500_000)]:
        path = root / name
        if not path.is_file() or path.stat().st_size > limit:
            raise ServiceError("bad_bundle", "Choose a complete, bounded recording review folder.")
    review = json.loads((root / "recorded-review.json").read_text(encoding="utf-8"))
    manifest = json.loads((root / "image-manifest.json").read_text(encoding="utf-8"))
    rows = review.get("versions", [])
    if not rows or len(rows) > 1000:
        raise ServiceError("bad_bundle", "The review must contain between 1 and 1,000 editions.")
    keys, prepared = set(), []
    for row in rows:
        key = row.get("id", "")
        if not isinstance(key, str) or not re.fullmatch(r"[a-f0-9]{12}", key) or key in keys:
            raise ServiceError("bad_bundle", "Review edition identifiers must be unique.")
        keys.add(key)
        title = html.plain(row.get("title", ""), 160).strip()
        files, ready = row.get("files"), row.get("ready")
        if (
            len(title) < 3
            or type(files) is not int
            or type(ready) is not int
            or not 0 <= ready <= files <= 100_000
        ):
            raise ServiceError("bad_bundle", "An edition has an invalid title or file count.")
        presenter = html.plain(row.get("instructor") or "", 160).strip()
        if placeholder_name(presenter):
            presenter = ""
        year = row.get("year")
        if year is not None and not re.fullmatch(r"(?:19|20)\d{2}", str(year)):
            raise ServiceError("bad_bundle", "An edition has an invalid suggested year.")
        if row.get("year_confidence", "missing") not in {
            "collection_label",
            "module_start",
            "missing",
            "conflict",
        }:
            raise ServiceError("bad_bundle", "An edition has an invalid year source.")
        cover, cover_mime = _read_image(root, manifest.get("covers", {}).get(key, {}).get("selected"))
        portrait = row.get("instructor_photo") or {}
        group = "experts" if portrait.get("kind") == "public_expert" else "coaches"
        photo, photo_mime = (
            _read_image(root, manifest.get(group, {}).get(portrait.get("name")))
            if presenter and name_key(presenter) == name_key(portrait.get("name", ""))
            else (b"", "")
        )
        refs = [
            {
                "library_id": str(c.get("library_id", ""))[:16],
                "collection_id": str(c.get("collection_id", ""))[:40],
                "name": html.plain(c.get("name", ""), 300),
                "kind": "materials" if c.get("kind") == "materials" else "live_recordings",
            }
            for c in row.get("collections", [])[:100]
        ]
        prepared.append(
            {
                "source_key": "lms-recording:" + key,
                "title": title,
                "description": html.clean(row.get("description") or "", 20000),
                "module_id": str(row.get("module_id") or "")[:240],
                "presenter_name": presenter,
                "suggested_year": int(year) if year else None,
                "year_evidence": row.get("year_confidence", "missing")[:24],
                "file_count": files,
                "ready_count": ready,
                "flags": source_flags(row),
                "references": refs,
                "cover_image": cover,
                "cover_mime": cover_mime,
                "presenter_image": photo,
                "presenter_mime": photo_mime,
            }
        )
    return prepared


@transaction.atomic
def import_editions(*, entries: list[dict], by) -> dict:
    if not (by.is_active and by.is_staff):
        raise PermissionDenied("Staff only.")
    created, skipped = 0, 0
    for entry in entries:
        if RecordingSource.objects.filter(source_key=entry["source_key"]).exists():
            skipped += 1
            continue
        values = dict(entry)
        title = values.pop("title")
        description = values.pop("description", "")
        suffix = values["source_key"].split(":")[-1]
        slug = f"{slugify(title)[:100] or 'recorded-course'}-{suffix}"
        if Course.objects.filter(slug=slug).exists():
            raise ServiceError(
                "source_conflict", "A review slug is already in use. No editions were imported."
            )
        course = services.create_course(
            title=title,
            slug=slug,
            ownership=Course.Ownership.PLATFORM,
            created_by=by,
            description=description,
            in_subscription=False,
            in_business=False,
        )
        # The importing staff member edits the draft but is not presented as its lecturer.
        CourseInstructor.objects.filter(course=course).update(is_visible=False)
        RecordingSource.objects.create(course=course, **values)
        created += 1
    bump()
    return {"created": created, "skipped": skipped}


@transaction.atomic
def review_source(*, source_id, by, presenter_name: str, recording_year: int | None, confirm: bool):
    if not (by.is_active and by.is_staff):
        raise PermissionDenied("Staff only.")
    source = RecordingSource.objects.select_for_update().get(pk=source_id)
    name = html.plain(presenter_name, 160).strip()
    if recording_year is not None and (type(recording_year) is not int or not 1900 <= recording_year <= 2099):
        raise ServiceError("bad_recording_year", "Choose a recording year between 1900 and 2099.")
    if confirm and (not name or placeholder_name(name)):
        raise ServiceError(
            "presenter_required", "Confirm the real lecturer's name before approving this edition."
        )
    if source.course.status == Course.Status.PUBLISHED and (
        not confirm or name != source.presenter_name or recording_year != source.recording_year
    ):
        raise ServiceError("unpublish_first", "Unpublish the course before changing its recording details.")
    if name_key(source.presenter_name) != name_key(name):
        source.presenter_image, source.presenter_mime = b"", ""
    source.presenter_name = name
    source.recording_year = recording_year
    source.reviewed_at = timezone.now() if confirm else None
    source.save()
    bump()
    return source


def publication_problems(course: Course, *, has_recording=None, use_cached_source=False) -> list[str]:
    source = (
        getattr(course, "recording_source", None)
        if use_cached_source
        else RecordingSource.objects.select_for_update().filter(course=course).only("reviewed_at").first()
    )
    problems = []
    if source:
        if not source.reviewed_at:
            problems.append("Review the recording edition's lecturer, year and image before publishing.")
        if not html.plain(course.description).strip():
            problems.append("Add the course overview before publishing.")
        if has_recording is False:
            problems.append("Add the reviewed recording lessons before publishing.")
    return problems


def copy_source(*, original: Course, copied: Course) -> None:
    source = RecordingSource.objects.filter(course=original).first()
    if source is None:
        return
    values = {
        field: getattr(source, field)
        for field in (
            "module_id",
            "presenter_name",
            "recording_year",
            "suggested_year",
            "year_evidence",
            "file_count",
            "ready_count",
            "references",
            "cover_image",
            "cover_mime",
            "presenter_image",
            "presenter_mime",
        )
    }
    RecordingSource.objects.create(
        course=copied, source_key=f"copy:{copied.id}", flags=[*source.flags, "copied_edition"], **values
    )
