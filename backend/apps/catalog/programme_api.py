"""Public programme pages; no purchase or learning access is created here."""

from uuid import UUID

from django.db.models import Q
from ninja import Router

from core import cursor as keyset
from core.errors import ServiceError

from . import programmes
from .cache import cached
from .models import CatalogueImage
from .programme_schemas import (
    CatalogueCategoryDetail,
    CatalogueProgrammeDetail,
    CatalogueProgrammePage,
)

router = Router(tags=["programmes"])


def _required(rows, **lookup):
    row = rows.filter(**lookup).first()
    if row is None:
        raise ServiceError("not_found", "Catalogue item not found.", status=404)
    return row


@router.get("/programmes", response=CatalogueProgrammePage, auth=None)
@cached("programmes")
def list_programmes(request, category: str = "", q: str = "", featured: bool = False,
                    cursor: str | None = None, limit: int = 24):  # fmt: skip
    rows = programmes.programme_rows(public=True)
    if category:
        rows = rows.filter(category__slug=category)
    if q.strip():
        rows = rows.filter(Q(path__title__icontains=q.strip()[:100]) | Q(caption__icontains=q.strip()[:100]))
    if featured:
        rows = rows.filter(featured=True)
    after = keyset.decode(cursor, 2)
    if after:
        try:
            position, last_id = int(after[0]), UUID(after[1])
        except (ValueError, TypeError) as error:
            raise ServiceError("bad_cursor", "Invalid page cursor.") from error
        rows = rows.filter(Q(sort_order__gt=position) | Q(sort_order=position, id__gt=last_id))
    limit = max(1, min(limit, 60))
    page = list(rows[: limit + 1])
    return {
        "items": [programmes.programme_card(row) for row in page[:limit]],
        "next_cursor": keyset.encode(page[limit - 1].sort_order, page[limit - 1].id)
        if len(page) > limit
        else None,
    }


@router.get("/programmes/{slug}", response=CatalogueProgrammeDetail, auth=None)
@cached("programme")
def programme_detail(request, slug: str):
    programme = _required(programmes.programme_rows(public=True), path__slug=slug)
    return programmes.programme_detail(programme)


@router.get("/categories/{slug}", response=CatalogueCategoryDetail, auth=None)
@cached("category")
def category_detail(request, slug: str):
    category = _required(programmes.visible_categories(), slug=slug)
    return {
        "id": category.id,
        "slug": category.slug,
        "name": category.name,
        "icon": category.icon,
        "description": category.description,
        "overview": category.overview,
        "image_url": category.image_url,
        "programmes": [
            programmes.programme_card(p)
            for p in programmes.programme_rows(public=True).filter(category=category)
        ],
    }


@router.get("/images/{uuid:image_id}", response=bytes, auth=None)
def catalogue_image(request, image_id: UUID):
    return programmes.image_response(_required(CatalogueImage.objects.all(), pk=image_id))
