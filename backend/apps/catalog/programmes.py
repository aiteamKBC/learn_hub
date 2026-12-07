"""Programme presentation and information-only courses, over the existing learning paths."""

import hashlib
import io
import secrets

from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.utils import timezone
from django.utils.text import slugify
from PIL import Image, UnidentifiedImageError

from core import html
from core.errors import ServiceError

from . import services
from .models import (
    CatalogueEntry,
    CatalogueImage,
    Category,
    Course,
    CourseInstructor,
    LearningPath,
    LearningPathItem,
    Programme,
)

PROVIDER = "Kent Business College"
IMAGE_LIMIT = 2 * 1024 * 1024


def kbc_only():
    from apps.platform.services import get_setting

    return get_setting("catalogue.source") == "kbc"


def visible_categories():
    rows = Category.objects.filter(is_active=True, archived_at__isnull=True, deleted_at__isnull=True)
    return rows.filter(in_catalogue=True) if kbc_only() else rows


def information_courses():
    return Q(
        catalogue_entry__is_public=True,
        owner_org_id__isnull=True,
        category__archived_at__isnull=True,
        category__deleted_at__isnull=True,
    ) & ~Q(status__in=(Course.Status.ARCHIVED, Course.Status.UNLISTED))


def lms_listing():
    """Which courses the public catalogue may list.

    A course linked to an LMS course from the console is listed only once that LMS
    course is published there (visible, present at the source, not archived, Bunny
    verified). A course with no LMS course behind it is listed only when it is a real
    published marketplace course, so information-only entries are no longer listed."""
    from django.db.models import Exists, OuterRef

    from .lms_models import LmsCourse

    bound = LmsCourse.objects.filter(course_id=OuterRef("pk"))
    published = bound.filter(
        is_public=True,
        source_present=True,
        archived_at__isnull=True,
        mapping_info__bunny_verification__eligible=True,
    )
    return (
        Q(Exists(published))
        | Q(Exists(lms_previews()))
        | (~Q(Exists(bound)) & Q(status=Course.Status.PUBLISHED, live_version__isnull=False))
    )


def lms_previews(course_ids=None):
    """LMS courses an admin chose to show as information only before publication."""
    from django.db.models import OuterRef

    from .lms_models import LmsCourse

    rows = LmsCourse.objects.filter(
        source_present=True,
        archived_at__isnull=True,
        is_public=False,
        mapping_info__catalogue_preview=True,
    )
    return (
        rows.filter(course_id__in=course_ids)
        if course_ids is not None
        else rows.filter(course_id=OuterRef("pk"))
    )


def listable():
    """Courses with a public page: published, a public information entry, or an LMS preview."""
    from django.db.models import Exists

    return (
        Q(status=Course.Status.PUBLISHED, live_version__isnull=False)
        | information_courses()
        | Q(Exists(lms_previews()))
    )


def entries_for(courses):
    relation = Course._meta.get_field("catalogue_entry")
    entries, missing = {}, []
    for course in courses:
        if relation.is_cached(course):
            entry = relation.get_cached_value(course)
            if entry is not None:
                entries[course.id] = entry
        else:
            missing.append(course.id)
    if missing:
        entries.update(
            {entry.course_id: entry for entry in CatalogueEntry.objects.filter(course_id__in=missing)}
        )
    return entries


def entry_info(entry, course):
    return {
        "catalogue_only": not (
            course.status == Course.Status.PUBLISHED and course.live_version_id is not None
        ),
        "provider": entry.provider,
        "academic_level": entry.academic_level,
        "study_duration": entry.study_duration,
        "study_format": entry.study_format,
    }


def programme_rows(*, public=False):
    rows = Programme.objects.select_related("path", "category").filter(path__owner_org_id__isnull=True)
    if public:
        rows = rows.filter(
            path__status=LearningPath.Status.PUBLISHED,
            category__is_active=True,
            category__archived_at__isnull=True,
            category__deleted_at__isnull=True,
        )
    return rows.annotate(
        course_count=Count(
            "path__items", filter=Q(path__items__course__deleted_at__isnull=True), distinct=True
        )
    ).order_by("sort_order", "id")


def programme_card(programme):
    return {
        "id": programme.id,
        "slug": programme.path.slug,
        "title": programme.path.title,
        "caption": programme.caption,
        "image_url": programme.image_url,
        "category_id": programme.category_id,
        "category": programme.category.name,
        "category_slug": programme.category.slug,
        "provider": programme.provider,
        "academic_level": programme.academic_level,
        "qualification": programme.qualification,
        "study_duration": programme.study_duration,
        "study_format": programme.study_format,
        "course_count": programme.course_count,
        "featured": programme.featured,
        "sort_order": programme.sort_order,
    }


def programme_detail(programme, *, console=False):
    modules = list(
        programme.path.items.select_related("course", "course__category", "course__catalogue_entry").order_by(
            "position", "id"
        )
    )
    if not console:
        modules = [m for m in modules if m.course.deleted_at is None]
    entries = entries_for([m.course for m in modules])
    listable = set(
        Course.objects.filter(id__in=[m.course_id for m in modules])
        .filter(lms_listing())
        .values_list("id", flat=True)
    )
    rows = []
    for module in modules:
        course = module.course
        entry = entries.get(course.id)
        available = course.status == "published" and course.live_version_id is not None
        listed = course.id in listable and (
            available or bool(entry and entry.is_public and course.status not in ("archived", "unlisted"))
        )
        rows.append({
            "id": module.id, "course_id": course.id, "slug": course.slug,
            "title": course.title, "display_title": module.display_title or course.title,
            "caption": module.caption or course.subtitle, "image_url": course.thumbnail_url,
            "pathways": module.pathways, "required": module.is_required,
            "position": module.position, "listed": listed, "learning_available": available,
            "study_duration": entry.study_duration if entry else "",
        })  # fmt: skip
    return {
        **programme_card(programme),
        "description": programme.overview or programme.path.description,
        "curriculum_note": programme.curriculum_note,
        "pathways": programme.pathways,
        "modules": rows,
        **({"status": programme.path.status, "source_url": programme.source_url} if console else {}),
    }


def _slug(model, title):
    candidate = slugify(title)[:100] or "learning"
    return (
        candidate
        if not model.objects.filter(slug=candidate).exists()
        else f"{candidate}-{secrets.token_hex(3)}"
    )


def image_url(value):
    value = value.strip()
    if value and not (value.startswith("https://") or value.startswith("/api/v1/catalog/images/")):
        raise ServiceError("bad_image", "Choose an uploaded public cover or an HTTPS image URL.")
    return value[:500]


@services.authored
def save_programme(*, by, values, programme=None):
    values = dict(values)
    modules = values.pop("modules", None)
    status = values.pop("status", None)
    title = values.pop("title", None)
    if title is not None:
        from .catalogue_names import require_unique

        title = " ".join(html.plain(title, 160).split())
        if len(title) < 3:
            raise ServiceError("title_short", "Give the programme a title of at least three characters.")
        require_unique(
            programme_rows(),
            "path__title",
            title,
            namespace="programme",
            exclude=programme.pk if programme else None,
        )
    if programme is None:
        if not title or not values.get("category_id"):
            raise ServiceError("missing_fields", "Give the programme a title and category.")
        path = LearningPath.objects.create(
            title=html.plain(title, 160), slug=_slug(LearningPath, title), created_by=by
        )
        programme = Programme(path=path, category_id=values["category_id"])
    else:
        programme = Programme.objects.select_for_update().select_related("path").get(pk=programme.pk)
        path = programme.path
        if path.owner_org_id:
            raise ServiceError("private_path", "Company-private paths cannot be public programmes.")
        if title is not None:
            path.title = html.plain(title, 160)
    if "category_id" in values:
        services._category_for_use(values["category_id"])
    if "image_url" in values:
        values["image_url"] = image_url(values["image_url"])
    for key, limit in {
        "caption": 240,
        "provider": 160,
        "academic_level": 80,
        "qualification": 240,
        "study_duration": 160,
        "study_format": 160,
    }.items():
        if key in values:
            values[key] = html.plain(values[key], limit).strip()
    for key, limit in {"overview": 20000, "curriculum_note": 5000}.items():
        if key in values:
            values[key] = html.clean(values[key], limit)
    if "pathways" in values:
        values["pathways"] = [
            {
                "name": html.plain(row["name"], 120),
                "description": html.plain(row.get("description", ""), 1500),
            }
            for row in values["pathways"]
        ]
    for key, value in values.items():
        setattr(programme, key, value)
    programme.save()
    if modules is not None:
        _save_modules(programme, modules)
    if status is not None:
        if status == "published":
            services._category_for_use(programme.category_id)
        if status == "published" and not programme.path.items.exists():
            raise ServiceError("empty_programme", "Add the programme's courses before publishing.")
        path.status = status
    path.save()
    return programme


def _save_modules(programme, modules):
    ids = [str(row["course_id"]) for row in modules]
    if len(ids) != len(set(ids)):
        raise ServiceError("duplicate_course", "Add each course once; use pathways for shared modules.")
    allowed = set(
        str(pk)
        for pk in Course.objects.filter(
            pk__in=ids, owner_org_id__isnull=True, deleted_at__isnull=True
        ).values_list("id", flat=True)
    )
    if allowed != set(ids):
        raise ServiceError(
            "invalid_course", "Choose public platform courses, not private or removed content."
        )
    existing = {str(item.course_id): item for item in programme.path.items.select_for_update()}
    for position, row in enumerate(modules, 1):
        key = str(row["course_id"])
        item = existing.get(key) or LearningPathItem(path=programme.path, course_id=key)
        item.position = position
        item.display_title = html.plain(row.get("display_title", ""), 160)
        item.caption = html.plain(row.get("caption", ""), 600)
        item.pathways = list(dict.fromkeys(html.plain(p, 120) for p in row.get("pathways", [])))
        item.is_required = row.get("required", True)
        item.save()
    # These are only programme-to-course links, not courses or learner records.
    programme.path.items.exclude(course_id__in=ids).delete()


@services.authored
def save_entry(*, by, values, entry=None):
    values = dict(values)
    course_values = {
        key: values.pop(key)
        for key in (
            "title",
            "subtitle",
            "description",
            "thumbnail_url",
            "category_id",
            "outcomes",
            "target_audience",
        )
        if key in values
    }
    if "thumbnail_url" in course_values:
        course_values["thumbnail_url"] = image_url(course_values["thumbnail_url"])
    if entry is None:
        title = course_values.pop("title", "").strip()
        if len(title) < 3:
            raise ServiceError("title_short", "Give the course a title of at least three characters.")
        course = services.create_course(
            title=html.plain(title, 160),
            slug=_slug(Course, title),
            ownership="platform",
            created_by=by,
            in_subscription=False,
            in_business=False,
        )
        services.update_course(course=course, **course_values)
        CourseInstructor.objects.filter(course=course).update(is_visible=False)
        entry = CatalogueEntry(course=course, source_key="manual:" + str(course.id))
    else:
        entry = CatalogueEntry.objects.select_for_update().select_related("course").get(pk=entry.pk)
        course = entry.course
        if course.owner_org_id:
            raise ServiceError("private_course", "Company-private courses cannot be information listings.")
        services.update_course(course=course, **course_values)
    for key in ("provider", "academic_level", "study_duration", "study_format"):
        if key in values:
            values[key] = html.plain(values[key], 160)
    if "outline" in values:
        values["outline"] = [
            {
                "title": html.plain(row["title"], 160),
                "description": html.plain(row.get("description", ""), 2000),
            }
            for row in values["outline"]
        ]
    for key, value in values.items():
        setattr(entry, key, value)
    if entry.is_public:
        if not course.description.strip() or not course.category_id:
            raise ServiceError(
                "listing_incomplete", "Add a category and overview before showing this listing."
            )
        services._category_for_use(course.category_id)
        if course.status in ("archived", "unlisted"):
            raise ServiceError("course_hidden", "Restore the course before showing its information listing.")
        if course.published_at is None:
            course.published_at = timezone.now()
            course.save(update_fields=["published_at", "updated_at"])
    entry.save()
    return entry


@transaction.atomic
def store_image(raw, *, alt=""):
    if not raw or len(raw) > IMAGE_LIMIT:
        raise ServiceError("bad_image", "Choose a JPEG, PNG or WebP cover no larger than 2 MB.")
    try:
        with Image.open(io.BytesIO(raw)) as picture:
            if picture.format not in ("JPEG", "PNG", "WEBP") or picture.width * picture.height > 16_000_000:
                raise ValueError("Unsupported cover")
            picture.load()
            picture = picture.convert("RGB")
            picture.thumbnail((1920, 1080))
            output = io.BytesIO()
            picture.save(output, format="WEBP", quality=88, method=5)
    except (ValueError, OSError, UnidentifiedImageError, Image.DecompressionBombError) as error:
        raise ServiceError("bad_image", "Choose a valid JPEG, PNG or WebP cover.") from error
    content = output.getvalue()
    digest = hashlib.sha256(content).hexdigest()
    row, _ = CatalogueImage.objects.get_or_create(
        digest=digest, defaults={"content": content, "mime": "image/webp", "alt": html.plain(alt, 160)}
    )
    return f"/api/v1/catalog/images/{row.id}"


def image_response(image):
    response = HttpResponse(bytes(image.content), content_type=image.mime)
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "public, max-age=86400, immutable"
    response["ETag"] = '"' + image.digest + '"'
    return response
