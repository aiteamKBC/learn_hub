"""Typed programme presentation and editable catalogue metadata."""

from uuid import UUID

from ninja import Schema


class CataloguePathwayOut(Schema):
    name: str
    description: str = ""


class CatalogueOutlineOut(Schema):
    title: str
    description: str = ""


class CatalogueProgrammeCard(Schema):
    id: UUID
    slug: str
    title: str
    caption: str
    image_url: str
    category_id: UUID
    category: str
    category_slug: str
    provider: str
    academic_level: str
    qualification: str
    study_duration: str
    study_format: str
    course_count: int
    featured: bool
    sort_order: int


class CatalogueProgrammeModule(Schema):
    id: UUID
    course_id: UUID
    slug: str
    title: str
    display_title: str
    caption: str
    image_url: str
    pathways: list[str]
    required: bool
    position: int
    listed: bool
    learning_available: bool
    study_duration: str


class CatalogueProgrammeDetail(CatalogueProgrammeCard):
    description: str
    curriculum_note: str
    pathways: list[CataloguePathwayOut]
    modules: list[CatalogueProgrammeModule]


class CatalogueProgrammePage(Schema):
    items: list[CatalogueProgrammeCard]
    next_cursor: str | None


class CatalogueCourseProgramme(Schema):
    slug: str
    title: str


class CatalogueCategoryDetail(Schema):
    id: UUID
    slug: str
    name: str
    icon: str
    description: str | None
    overview: str
    image_url: str
    programmes: list[CatalogueProgrammeCard]


class CatalogueImageOut(Schema):
    url: str
