"""Staff review of imported recording editions. Publication uses the existing builder."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from django.db.models import IntegerField, Q, Value
from django.db.models.functions import Coalesce, Lower
from django.shortcuts import get_object_or_404
from ninja import Field, Schema

from apps.catalog import recordings
from apps.catalog.models import RecordingSource
from core import cursor, html

from ..services import audit_request
from .common import ConsoleOkOut, clamp, router, staff


class ConsoleRecordingReferenceOut(Schema):
    name: str
    library_id: str
    collection_id: str
    kind: str


class ConsoleRecordingSourceOut(Schema):
    id: UUID
    course_id: UUID
    title: str
    course_status: str
    presenter_name: str
    recording_year: int | None
    suggested_year: int | None
    year_evidence: str
    files: int
    ready: int
    notes: list[str]
    references: list[ConsoleRecordingReferenceOut]
    cover_url: str
    presenter_image_url: str
    reviewed_at: datetime | None


class ConsoleRecordingSourcePageOut(Schema):
    items: list[ConsoleRecordingSourceOut]
    next_cursor: str | None


class ConsoleRecordingReviewIn(Schema):
    presenter_name: str = Field(..., max_length=160)
    recording_year: int | None = Field(None, ge=1900, le=2099)
    confirm: bool = False


def source_out(source):
    return {
        "id": source.id,
        "course_id": source.course_id,
        "title": source.course.title,
        "course_status": source.course.status,
        "presenter_name": source.presenter_name,
        "recording_year": source.recording_year,
        "suggested_year": source.suggested_year,
        "year_evidence": source.year_evidence,
        "files": source.file_count,
        "ready": source.ready_count,
        "notes": [recordings.FLAG_LABELS[flag] for flag in source.flags if flag in recordings.FLAG_LABELS],
        "references": source.references,
        "cover_url": source.course.thumbnail_url or recordings.image_url(source, "cover", console=True),
        "presenter_image_url": recordings.image_url(source, "presenter", console=True),
        "reviewed_at": source.reviewed_at,
    }


def _sources():
    return RecordingSource.objects.select_related("course").defer(*recordings.DEFERRED)


@router.get("/recording-sources", response=ConsoleRecordingSourcePageOut)
def recording_sources(
    request,
    q: str = "",
    review: Literal["all", "pending", "reviewed"] = "all",
    after: str | None = None,
    limit: int = 24,
):
    staff(request)
    qs = _sources().filter(course__deleted_at__isnull=True)
    needle = html.plain(q, 160).strip()
    if needle:
        match = Q(course__title__icontains=needle) | Q(presenter_name__icontains=needle)
        if needle.isdigit() and len(needle) == 4:
            match |= Q(recording_year=int(needle))
        qs = qs.filter(match)
    if review != "all":
        qs = qs.filter(reviewed_at__isnull=review == "pending")
    qs = qs.annotate(
        title_sort=Lower("course__title"),
        name_sort=Lower("presenter_name"),
        year_sort=Coalesce("recording_year", Value(0), output_field=IntegerField()),
    )
    position = cursor.decode(after, 4)
    if position:
        title, name, year, source_id = position
        qs = qs.filter(
            Q(title_sort__gt=title)
            | Q(title_sort=title, name_sort__gt=name)
            | Q(title_sort=title, name_sort=name, year_sort__gt=year)
            | Q(title_sort=title, name_sort=name, year_sort=year, id__gt=source_id)
        )
    size = clamp(limit, 100)
    page = list(qs.order_by("title_sort", "name_sort", "year_sort", "id")[: size + 1])
    return {
        "items": [source_out(source) for source in page[:size]],
        "next_cursor": cursor.encode(
            page[size - 1].title_sort, page[size - 1].name_sort, page[size - 1].year_sort, page[size - 1].id
        )
        if len(page) > size
        else None,
    }


@router.get("/recording-sources/{source_id}", response=ConsoleRecordingSourceOut)
def recording_source(request, source_id: UUID):
    staff(request)
    return source_out(get_object_or_404(_sources(), pk=source_id, course__deleted_at__isnull=True))


@router.patch("/recording-sources/{source_id}", response=ConsoleOkOut)
def review_recording_source(request, source_id: UUID, body: ConsoleRecordingReviewIn):
    staff(request)
    source = recordings.review_source(source_id=source_id, by=request.user, **body.model_dump())
    audit_request(
        request,
        "course.recording_source.review",
        "course",
        source.course_id,
        {"source_id": str(source.id), "reviewed": body.confirm, "year": body.recording_year},
    )
    return {"ok": True}


@router.get("/recording-sources/{source_id}/images/{kind}", response=bytes)
def recording_source_image(request, source_id: UUID, kind: Literal["cover", "presenter"]):
    staff(request)
    fields = ("cover_image", "cover_mime") if kind == "cover" else ("presenter_image", "presenter_mime")
    source = get_object_or_404(
        RecordingSource.objects.only(*fields), pk=source_id, course__deleted_at__isnull=True
    )
    return recordings.image_response(source, kind, private=True)
