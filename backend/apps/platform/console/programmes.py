"""Staff catalogue editing. Information listings never approve lessons or enable sales."""

from typing import Literal
from uuid import UUID

from django.db.models import Q
from django.shortcuts import get_object_or_404
from ninja import Field, File, Form, Schema
from ninja.files import UploadedFile

from apps.catalog import programmes
from apps.catalog.models import CatalogueEntry
from apps.catalog.programme_schemas import (
    CatalogueImageOut,
    CatalogueOutlineOut,
    CataloguePathwayOut,
    CatalogueProgrammeCard,
    CatalogueProgrammeDetail,
)
from core import cursor as keyset

from ..services import audit_request
from .common import ConsoleIdOut, ConsoleOkOut, clamp, router, staff


class ConsoleProgrammeCard(CatalogueProgrammeCard):
    status: str


class ConsoleProgrammePage(Schema):
    items: list[ConsoleProgrammeCard]
    next_cursor: str | None


class ConsoleProgrammeDetail(CatalogueProgrammeDetail):
    status: str
    source_url: str


class ConsoleProgrammeModuleIn(Schema):
    course_id: UUID
    display_title: str = Field("", max_length=160)
    caption: str = Field("", max_length=600)
    pathways: list[str] = Field(default_factory=list, max_length=12)
    required: bool = True


class ConsoleProgrammeWrite(Schema):
    title: str | None = Field(None, min_length=3, max_length=160)
    category_id: UUID | None = None
    caption: str | None = Field(None, max_length=240)
    overview: str | None = Field(None, max_length=20000)
    image_url: str | None = Field(None, max_length=500)
    provider: str | None = Field(None, max_length=160)
    academic_level: str | None = Field(None, max_length=80)
    qualification: str | None = Field(None, max_length=240)
    study_duration: str | None = Field(None, max_length=160)
    study_format: str | None = Field(None, max_length=160)
    curriculum_note: str | None = Field(None, max_length=5000)
    pathways: list[CataloguePathwayOut] | None = Field(None, max_length=12)
    modules: list[ConsoleProgrammeModuleIn] | None = Field(None, max_length=100)
    featured: bool | None = None
    sort_order: int | None = Field(None, ge=0, le=10000)
    status: Literal["draft", "published", "archived"] | None = None


class ConsoleCatalogueEntryOut(Schema):
    id: UUID
    course_id: UUID
    slug: str
    title: str
    subtitle: str
    description: str
    thumbnail_url: str
    category_id: UUID | None
    category: str
    provider: str
    academic_level: str
    study_duration: str
    study_format: str
    outline: list[CatalogueOutlineOut]
    outcomes: list[str]
    target_audience: list[str]
    is_public: bool
    source_url: str
    learning_available: bool


class ConsoleCatalogueEntryPage(Schema):
    items: list[ConsoleCatalogueEntryOut]
    next_cursor: str | None


class ConsoleCatalogueEntryWrite(Schema):
    title: str | None = Field(None, min_length=3, max_length=160)
    subtitle: str | None = Field(None, max_length=240)
    description: str | None = Field(None, max_length=20000)
    thumbnail_url: str | None = Field(None, max_length=500)
    category_id: UUID | None = None
    provider: str | None = Field(None, max_length=160)
    academic_level: str | None = Field(None, max_length=80)
    study_duration: str | None = Field(None, max_length=160)
    study_format: str | None = Field(None, max_length=160)
    outline: list[CatalogueOutlineOut] | None = Field(None, max_length=40)
    outcomes: list[str] | None = Field(None, max_length=20)
    target_audience: list[str] | None = Field(None, max_length=20)
    is_public: bool | None = None


def _entry(row):
    course = row.course
    return {
        "id": row.id,
        "course_id": course.id,
        "slug": course.slug,
        "title": course.title,
        "subtitle": course.subtitle,
        "description": course.description,
        "thumbnail_url": course.thumbnail_url,
        "category_id": course.category_id,
        "category": course.category.name if course.category_id else "",
        "outcomes": course.outcomes,
        "target_audience": course.target_audience,
        **{
            key: getattr(row, key)
            for key in (
                "provider",
                "academic_level",
                "study_duration",
                "study_format",
                "outline",
                "is_public",
                "source_url",
            )
        },
        "learning_available": course.status == "published" and course.live_version_id is not None,
    }


def _write_values(body):
    # Omitted values are untouched; null is not a replacement for a required text field.
    return {key: value for key, value in body.dict(exclude_unset=True).items() if value is not None}


@router.get("/programmes", response=ConsoleProgrammePage)
def programme_list(request, q: str = "", status: str = "", cursor: str | None = None, limit: int = 50):
    staff(request)
    rows = programmes.programme_rows()
    if q.strip():
        rows = rows.filter(path__title__icontains=q.strip()[:100])
    if status:
        rows = rows.filter(path__status=status)
    # Console editing uses stable UUID order, while public cards use the chosen order.
    after = keyset.decode(cursor, 1)
    if after:
        rows = rows.filter(id__gt=after[0])
    limit = clamp(limit, 100)
    page = list(rows.order_by("id")[: limit + 1])
    return {
        "items": [{**programmes.programme_card(p), "status": p.path.status} for p in page[:limit]],
        "next_cursor": keyset.encode(page[limit - 1].id) if len(page) > limit else None,
    }


@router.get("/programmes/{uuid:programme_id}", response=ConsoleProgrammeDetail)
def programme_get(request, programme_id: UUID):
    staff(request)
    return programmes.programme_detail(
        get_object_or_404(programmes.programme_rows(), pk=programme_id), console=True
    )


@router.post("/programmes", response=ConsoleIdOut)
def programme_create(request, body: ConsoleProgrammeWrite):
    staff(request)
    row = programmes.save_programme(by=request.user, values=_write_values(body))
    audit_request(request, "programme.create", "programme", row.id, {"title": row.path.title})
    return {"id": row.id}


@router.patch("/programmes/{uuid:programme_id}", response=ConsoleOkOut)
def programme_update(request, programme_id: UUID, body: ConsoleProgrammeWrite):
    staff(request)
    row = programmes.save_programme(
        by=request.user,
        values=_write_values(body),
        programme=get_object_or_404(programmes.programme_rows(), pk=programme_id),
    )
    audit_request(
        request, "programme.update", "programme", row.id, {"fields": list(body.dict(exclude_unset=True))}
    )
    return {"ok": True}


@router.get("/catalogue-entries", response=ConsoleCatalogueEntryPage)
def entry_list(request, q: str = "", cursor: str | None = None, limit: int = 50):
    staff(request)
    rows = CatalogueEntry.objects.select_related("course", "course__category").filter(
        course__owner_org_id__isnull=True, course__deleted_at__isnull=True
    )
    if q.strip():
        rows = rows.filter(
            Q(course__title__icontains=q.strip()[:100]) | Q(course__subtitle__icontains=q.strip()[:100])
        )
    after = keyset.decode(cursor, 1)
    if after:
        rows = rows.filter(id__gt=after[0])
    limit = clamp(limit, 100)
    page = list(rows.order_by("id")[: limit + 1])
    return {
        "items": [_entry(row) for row in page[:limit]],
        "next_cursor": keyset.encode(page[limit - 1].id) if len(page) > limit else None,
    }


@router.post("/catalogue-entries", response=ConsoleIdOut)
def entry_create(request, body: ConsoleCatalogueEntryWrite):
    staff(request)
    row = programmes.save_entry(by=request.user, values=_write_values(body))
    audit_request(request, "catalogue.create", "course", row.course_id, {"title": row.course.title})
    return {"id": row.id}


@router.patch("/catalogue-entries/{uuid:entry_id}", response=ConsoleOkOut)
def entry_update(request, entry_id: UUID, body: ConsoleCatalogueEntryWrite):
    staff(request)
    row = programmes.save_entry(
        by=request.user, values=_write_values(body), entry=get_object_or_404(CatalogueEntry, pk=entry_id)
    )
    audit_request(
        request, "catalogue.update", "course", row.course_id, {"fields": list(body.dict(exclude_unset=True))}
    )
    return {"ok": True}


@router.post("/catalogue-images", response=CatalogueImageOut)
def upload_catalogue_image(request, file: File[UploadedFile], alt: Form[str] = ""):
    staff(request)
    if file.size > programmes.IMAGE_LIMIT:
        from core.errors import ServiceError

        raise ServiceError("bad_image", "Choose a cover no larger than 2 MB.")
    url = programmes.store_image(file.read(), alt=alt)
    audit_request(request, "catalogue.image", "catalogue_image", url.rsplit("/", 1)[-1], {})
    return {"url": url}
