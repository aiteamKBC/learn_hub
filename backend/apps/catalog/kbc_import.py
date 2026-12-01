"""One-way public KBC metadata import. Never fetches media, sets prices or grants access."""

import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from core.errors import ServiceError

from . import programmes, services
from .models import CatalogueEntry, Category, Course, Programme

DEFAULT_MANIFEST = Path(__file__).with_name("data") / "kbc_catalogue.json"


def read_manifest(path=DEFAULT_MANIFEST, *, require_images=True):
    path = Path(path).resolve()
    if path.stat().st_size > 3_000_000:
        raise ServiceError("bad_catalogue", "The catalogue manifest is too large.")
    bundle = json.loads(path.read_text(encoding="utf-8"))
    if bundle.get("version") != 1 or bundle.get("source") != "https://kentbusinesscollege.com":
        raise ServiceError("bad_catalogue", "Use the reviewed public Kent Business College catalogue.")
    groups = {key: bundle[key] for key in ("categories", "courses", "programmes")}
    for rows in groups.values():
        if not isinstance(rows, list) or not 1 <= len(rows) <= 200:
            raise ServiceError(
                "bad_catalogue", "The catalogue groups must contain between 1 and 200 entries."
            )
        keys = [row["key"] for row in rows]
        if len(keys) != len(set(keys)):
            raise ServiceError("bad_catalogue", "Each source entry must have a unique key.")
        for row in rows:
            source_url = row.get("source_url") or row.get("url")
            parsed = urlsplit(source_url or "")
            if parsed.scheme != "https" or parsed.netloc != "kentbusinesscollege.com":
                raise ServiceError("bad_catalogue", "Every source URL must be on the public KBC site.")
            if not re.fullmatch(r"[a-z0-9-]{1,150}", row.get("image_key", "")):
                raise ServiceError("bad_catalogue", "Invalid catalogue cover reference.")
            image = path.parent / "images" / (row["image_key"] + ".webp")
            if require_images and (not image.is_file() or image.stat().st_size > programmes.IMAGE_LIMIT):
                raise ServiceError(
                    "missing_image", f"A generated cover is missing or too large: {row['image_key']}"
                )
    category_keys = {row["key"] for row in bundle["categories"]}
    course_keys = {row["key"] for row in bundle["courses"]}
    for row in bundle["courses"] + bundle["programmes"]:
        if row["category_key"] not in category_keys:
            raise ServiceError("bad_catalogue", "An entry refers to an unknown category.")
    for row in bundle["programmes"]:
        module_keys = [module["course_key"] for module in row["modules"]]
        if not set(module_keys) <= course_keys or len(module_keys) != len(set(module_keys)):
            raise ServiceError("bad_catalogue", "Programme modules must reference distinct known courses.")
    bundle["image_root"] = path.parent / "images"
    return bundle


def _cover(bundle, row):
    image = bundle["image_root"] / (row["image_key"] + ".webp")
    return programmes.store_image(image.read_bytes(), alt=row.get("title", row.get("name", "")))


def _category_slug(wanted, category):
    if not Category.objects.filter(slug=wanted).exclude(pk=category.pk).exists():
        return wanted
    return "kbc-" + wanted


@services.authored
def import_catalogue(*, bundle, by, publish=False, activate=False):
    """Known source rows are skipped completely, including staff edits and images."""
    category_map, course_map = {}, {}
    result = {
        "categories_created": 0,
        "courses_created": 0,
        "programmes_created": 0,
        "existing_entries_preserved": 0,
        "learning_versions_published": 0,
        "prices_created": 0,
        "enrolments_created": 0,
    }
    for row in bundle["categories"]:
        source_url = row.get("source_url") or row["url"]
        category = Category.objects.filter(source_url=source_url).first()
        if category is None:
            category = services.create_category(
                name=row["name"],
                description=row["caption"],
                overview=row["overview"],
                image_url=_cover(bundle, row),
                icon={"project": "briefcase", "marketing": "megaphone", "leadership": "sparkles"}.get(
                    row["key"], ""
                ),
            )
            category.slug = _category_slug(row["slug"], category)
            category.source_url = source_url
            category.in_catalogue = True
            category.save(update_fields=["slug", "source_url", "in_catalogue", "updated_at"])
            result["categories_created"] += 1
        else:
            result["existing_entries_preserved"] += 1
        category_map[row["key"]] = category
    for row in bundle["courses"]:
        entry = CatalogueEntry.objects.select_related("course").filter(source_key=row["key"]).first()
        if entry is None:
            entry = programmes.save_entry(
                by=by,
                values={
                    "title": row["title"],
                    "subtitle": row["caption"],
                    "description": row["description"],
                    "thumbnail_url": _cover(bundle, row),
                    "category_id": category_map[row["category_key"]].id,
                    "outcomes": row.get("outcomes", []),
                    "target_audience": row.get("target_audience", []),
                    **{
                        key: row.get(key, "")
                        for key in ("provider", "academic_level", "study_duration", "study_format")
                    },
                    "outline": row.get("outline", []),
                    "is_public": publish,
                    "source_key": row["key"],
                    "source_url": row["source_url"],
                    "source_snapshot": row,
                },
            )
            result["courses_created"] += 1
        else:
            result["existing_entries_preserved"] += 1
        course_map[row["key"]] = entry.course
    for row in bundle["programmes"]:
        programme = Programme.objects.filter(source_url=row["source_url"]).first()
        if programme is not None:
            result["existing_entries_preserved"] += 1
            continue
        modules = [
            {
                "course_id": course_map[module["course_key"]].id,
                **{key: module[key] for key in ("display_title", "caption", "pathways", "required")},
            }
            for module in row["modules"]
        ]
        programmes.save_programme(
            by=by,
            values={
                "title": row["title"],
                "category_id": category_map[row["category_key"]].id,
                "overview": row["description"],
                "image_url": _cover(bundle, row),
                **{
                    key: row.get(key, "")
                    for key in (
                        "caption",
                        "provider",
                        "academic_level",
                        "qualification",
                        "study_duration",
                        "study_format",
                        "curriculum_note",
                    )
                },
                "pathways": row.get("pathways", []),
                "modules": modules,
                "featured": row.get("featured", False),
                "sort_order": row.get("sort_order", 0),
                "status": "published" if publish else "draft",
                "source_url": row["source_url"],
                "source_snapshot": row,
            },
        )
        result["programmes_created"] += 1
    if activate:
        from apps.platform.models import Setting
        from apps.platform.services import set_setting

        # Activation is insert-only: a later operator choice is never overwritten.
        if not Setting.objects.filter(key="catalogue.source").exists():
            set_setting(key="catalogue.source", value="kbc", by=by, is_public=True)
        from .cache import bump

        bump()
    from apps.platform.services import audit

    audit("catalogue.import", "catalogue", "kbc", actor_id=by.id, data=result)
    return result


def import_preview(bundle):
    return {
        "categories": len(bundle["categories"]),
        "courses": len(bundle["courses"]),
        "programmes": len(bundle["programmes"]),
        "already_imported_courses": CatalogueEntry.objects.filter(
            source_key__in=[row["key"] for row in bundle["courses"]]
        ).count(),
        "old_courses_modified": 0,
        "old_categories_modified": 0,
        "total_existing_courses": Course.objects.count(),
    }
