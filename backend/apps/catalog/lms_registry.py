"""Discover every source module, saving metadata and editable initial mappings only."""

import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path

from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from core import html
from core.errors import ServiceError

from .lms_live import LIVE_MARKER, LiveSource
from .lms_models import LmsConnection, LmsContentRevision, LmsCourse, LmsSyncRun
from .lms_source import SourceConfig, SourceError
from .models import CatalogueEntry, Category, Course, LearningPath, LearningPathItem, Programme


def normalise(value):
    return " ".join(re.findall(r"[^\W_]+", str(value or "").casefold(), flags=re.UNICODE))


def source_identity(item):
    origin, identity = item.get("source_type"), item.get("source_id")
    # The LMS records group offerings separately; reuse a product only when its
    # source identity explicitly says it is the same curriculum origin.
    return f"{origin}:{identity}" if origin and identity else "module:" + item["id"]


@lru_cache(maxsize=1)
def references():
    path = Path(__file__).parent / "data" / "evidrise_course_references.json"
    return json.loads(path.read_text(encoding="utf-8"))


def reference_match(title):
    refs = references()
    needle = normalise(title)
    if not needle:
        return None
    exact = [r for r in refs if normalise(r["title"]) == needle or normalise(r["id"]) == needle]
    if len(exact) == 1:
        return exact[0]
    # Match an explicit Evidrise course code in an LMS title, never a guessed
    # learner, price, qualification or occupational competence.
    codes = [r for r in refs if re.search(r"\b" + re.escape(r["id"]) + r"\b", title, re.I)]
    return codes[0] if len(codes) == 1 else None


def suggested_category(data, categories):
    """An editable display suggestion, never a claim of qualification equivalence."""
    words = normalise(
        str(data.get("title") or data.get("name") or "") + " " + str(data.get("programme_name") or "")
    )
    rules = (
        (r"\bmba\b", "executive-leadership"),
        (r"\b(marketing|sales|customer|brand|cim)\b", "marketing"),
        (
            r"\b(project|construction|pmo|pmp|scheduling|procurement|contracts|pcp)\b",
            "project-controls-management",
        ),
        (
            r"\b(leadership|business|strategy|enterprise|coaching|management|finance|hr)\b",
            "executive-leadership",
        ),
    )
    for pattern, slug in rules:
        if re.search(pattern, words):
            match = next((category for category in categories if category.slug == slug), None)
            if match:
                return match
    return None


def initial_mapping(row, *, actor, products, programmes, categories, origins):
    data = row.source_metadata
    manual = set(row.manual_fields)
    info = dict(row.mapping_info)
    if info.get("initialised"):
        for field, value in {
            "title": html.plain(row.source_title, limit=160),
            "overview": html.clean(data.get("module_overview") or data.get("description") or ""),
            "image_url": data.get("cover_image_url") or "",
            "lecturer_name": data.get("tutor_name") or "",
            "group_label": data.get("group_name") or data.get("cohort_name") or "",
            "delivery_kind": delivery_kind(data),
        }.items():
            if field not in manual:
                setattr(row, field, value)
        return
    if not row.source_present:
        return
    title = html.plain(row.source_title, limit=160)
    reference = reference_match(title)
    key = source_identity({**data, "id": row.external_id})
    exact = [c for c in products if not c.live_version_id and normalise(c.title) == normalise(title)]
    exact = [c for c in exact if not c.versions.filter(sections__isnull=False).exists()]
    programme_name = normalise(data.get("programme_name")).replace(
        "associate project manager level 4", "associate project management level 4"
    )
    programme_matches = [p for p in programmes if normalise(p.path.title) == programme_name]
    programme = programme_matches[0] if len(programme_matches) == 1 else None
    category_name = reference["category"] if reference else ""
    category = next((c for c in categories if normalise(c.name) == normalise(category_name)), None)
    category = category or (programme.category if programme else None)
    category = category or (
        row.course.category if row.course_id else exact[0].category if len(exact) == 1 else None
    )
    category_method = "source_programme_or_reference"
    if not category and not category_name:
        category = suggested_category({**data, "title": title}, categories)
        if category:
            category_method = "suggested_topic"
    if not category and category_name:
        category, _ = Category.objects.get_or_create(
            slug=slugify(category_name)[:80],
            defaults={
                "name": category_name,
                "in_catalogue": False,
            },
        )
        categories.append(category)
    if not category:
        category, _ = Category.objects.get_or_create(
            slug="other-learning",
            defaults={
                "name": "Other learning",
                "in_catalogue": False,
            },
        )
        if category not in categories:
            categories.append(category)
    if not programme and programme_name and actor:
        suffix = hashlib.sha256(str(data.get("programme_id") or programme_name).encode()).hexdigest()[:10]
        path, _ = LearningPath.objects.get_or_create(
            slug=(slugify(data["programme_name"])[:95] or "programme") + "-" + suffix,
            defaults={
                "title": html.plain(data["programme_name"], limit=160),
                "created_by": actor,
                "status": "draft",
            },
        )
        programme, _ = Programme.objects.get_or_create(
            path=path,
            defaults={
                "category": category,
                "source_snapshot": {"lms_programme_id": data.get("programme_id")},
                "provider": "Kent Business College",
            },
        )
        programmes.append(programme)
    product = row.course or origins.get(key)
    method = "existing_mapping" if row.course_id else "source_identity" if product else ""
    if not product and len(exact) == 1:
        product, method = exact[0], "exact_catalogue_title"
    if not product and actor and "course_id" not in manual:
        suffix = hashlib.sha256((row.connection.source_id + ":" + key).encode()).hexdigest()[:12]
        product = Course.objects.create(
            title=title or "Untitled source module",
            slug=(slugify(title)[:100] or "source") + "-" + suffix,
            description=html.clean(data.get("module_overview") or data.get("description") or ""),
            category=category,
            created_by=actor,
            ownership="platform",
            in_subscription=False,
            in_business=False,
            thumbnail_url=data.get("cover_image_url") or "",
        )
        CatalogueEntry.objects.create(
            course=product,
            source_key="lms:" + row.connection.source_id + ":" + key,
            provider="Kent Business College",
            source_snapshot={"source_identity": key},
            is_public=False,
        )
        products.append(product)
        method = "source_product"
    if product and "course_id" not in manual:
        row.course = product
        origins[key] = product
    if programme and "programme_id" not in manual:
        row.programme = programme
    if category and "category_id" not in manual:
        row.category = category
    for field, value in {
        "title": title,
        "overview": html.clean(data.get("module_overview") or data.get("description") or ""),
        "image_url": data.get("cover_image_url") or "",
        "lecturer_name": data.get("tutor_name") or "",
        "group_label": data.get("group_name") or data.get("cohort_name") or "",
        "delivery_kind": delivery_kind(data),
    }.items():
        if field not in manual and not getattr(row, field):
            setattr(row, field, value)
        elif field == "delivery_kind" and field not in manual and row.delivery_kind == "review":
            row.delivery_kind = value
    row.mapping_info = {
        **info,
        "initialised": True,
        "method": method or "manual_required",
        "source_identity": key,
        "source_programme": data.get("programme_name") or "",
        "reference_id": reference["id"] if reference else "",
        "category_method": category_method,
        "created_product": method == "source_product",
    }
    apply_placement(row)


def delivery_kind(data):
    types = set(data.get("component_types", []))
    if data.get("session_count"):
        if not data.get("future_occurrence_count"):
            return "recorded"
        return "mix" if types - {"live_session", "recording_placeholder"} else "live"
    live = "live_session" in types
    recorded = bool(types - {"live_session", "recording_placeholder"})
    return "mix" if live and recorded else "live" if live else "recorded" if recorded else "review"


def apply_placement(row, *, old_programme_id=None, old_course_id=None):
    """Only replace a relationship created by this mapping, preserving other paths."""
    info = dict(row.mapping_info)
    owned = info.get("path_item_id")
    if owned and (old_programme_id != row.programme_id or old_course_id != row.course_id):
        if old_programme_id is not None or old_course_id is not None:
            shared = (
                LmsCourse.objects.filter(
                    course_id=old_course_id, programme_id=old_programme_id, archived_at__isnull=True
                )
                .exclude(pk=row.pk)
                .exists()
            )
            if not shared:
                # Remove exactly our relationship. Do not let Django's cascade
                # collector modify unrelated integrations; database FK protection
                # still applies if another feature references this link.
                links = LearningPathItem.objects.filter(pk=owned, course_id=old_course_id)
                links._raw_delete(links.db)
            info.pop("path_item_id", None)
    if row.course_id and row.programme_id:
        path = row.programme.path
        item, created = LearningPathItem.objects.get_or_create(
            path=path, course=row.course, defaults={"position": row.sort_order}
        )
        if created or LmsCourse.objects.filter(mapping_info__path_item_id=str(item.pk)).exists():
            info["path_item_id"] = str(item.pk)
    if row.course_id and (row.category_id or "category_id" in row.manual_fields):
        Course.objects.filter(pk=row.course_id).update(category_id=row.category_id)
    row.mapping_info = info


def sync_registry(*, source_factory=None, actor=None):
    from apps.identity.models import User

    from .lms_sync import _start

    config = SourceConfig.from_env()
    config.validate()
    connection, run, lease = _start(config.source_id, enable_new=True)
    source = None
    try:
        with source_factory() if source_factory else LiveSource(config) as source:
            source.capabilities()
            items, fingerprint = source.catalogue(known_revision=connection.last_snapshot_id or None)
            metrics = vars(source.metrics)
        if not actor:
            actor = User.objects.filter(is_active=True, is_staff=True).order_by("-is_superuser", "id").first()
        if items is None:
            with transaction.atomic():
                current = LmsConnection.objects.select_for_update().get(pk=connection.pk)
                if current.sync_lease != lease or current.lease_expires_at <= timezone.now():
                    raise SourceError("sync_lease_lost")
                current.last_success_at = timezone.now()
                current.last_error_code = ""
                current.sync_lease = current.lease_expires_at = None
                current.save()
                result = {
                    **metrics,
                    "new_courses": 0,
                    "new_revisions": 0,
                    "inventory_items": current.courses.count(),
                    "content_modules": 0,
                }
                LmsSyncRun.objects.filter(pk=run.pk, lease=lease).update(
                    status="succeeded", metrics=result, finished_at=timezone.now()
                )
                return result
        with transaction.atomic():
            connection = LmsConnection.objects.select_for_update().get(pk=connection.pk)
            if connection.sync_lease != lease or connection.lease_expires_at <= timezone.now():
                raise SourceError("sync_lease_lost")
            products = list(Course.objects.filter(owner_org__isnull=True, deleted_at__isnull=True))
            programmes = list(
                Programme.objects.select_related("path", "category").exclude(path__status="archived")
            )
            categories = list(Category.objects.filter(deleted_at__isnull=True, archived_at__isnull=True))
            existing = {
                r.external_id: r
                for r in LmsCourse.objects.filter(connection=connection).select_related("course")
            }
            origins = {
                r.mapping_info.get("source_identity"): r.course for r in existing.values() if r.course_id
            }
            new = descriptors = 0
            for item in items:
                row = existing.get(item["id"])
                if (
                    row
                    and row.source_metadata == item
                    and row.mapping_info.get("initialised")
                    and row.latest_revision_id
                ):
                    continue
                if row is None:
                    row = LmsCourse(connection=connection, external_id=item["id"])
                    new += 1
                row.source_title = item["title"] or ""
                identity_changed = any(
                    str(row.source_metadata.get(key) or "") != str(item.get(key) or "")
                    for key in ("group_id", "cohort_id", "teams_shared_source_module_id")
                )
                if row.is_public and identity_changed:
                    from .lms_publishing import hide_listing

                    row.is_public = False
                    hide_listing(row)
                row.source_metadata = item
                row.source_present = bool(item["source_present"])
                row.synced_at = timezone.now()
                row.inventory_revision = fingerprint
                row.save()
                initial_mapping(
                    row,
                    actor=actor,
                    products=products,
                    programmes=programmes,
                    categories=categories,
                    origins=origins,
                )
                # A single stable reference per source module. No weeks, bodies,
                # questions, answer keys or signed media are stored in this column.
                descriptor, created = LmsContentRevision.objects.get_or_create(
                    source_course=row,
                    fingerprint=LIVE_MARKER,
                    defaults={
                        "payload": {"storage": LIVE_MARKER, "module_id": row.external_id},
                        "source_as_of": timezone.now(),
                    },
                )
                descriptors += int(created)
                descriptor.week_count = int(item["week_count"])
                descriptor.component_count = int(item["component_count"])
                descriptor.readiness_errors = [] if descriptor.component_count else ["empty_curriculum"]
                descriptor.supported = bool(descriptor.component_count)
                descriptor.source_as_of = timezone.now()
                descriptor.save(
                    update_fields=[
                        "week_count",
                        "component_count",
                        "readiness_errors",
                        "supported",
                        "source_as_of",
                        "updated_at",
                    ]
                )
                row.latest_revision = descriptor
                row.content_inventory_revision = fingerprint
                if row.is_public and (not row.source_present or not descriptor.supported):
                    from .lms_publishing import hide_listing

                    row.is_public = False
                    hide_listing(row)
                row.save()
            # Full authoritative inventory explicitly resolves removed modules.
            missing = LmsCourse.objects.filter(connection=connection).exclude(
                external_id__in=[r["id"] for r in items]
            )
            for row in missing.filter(is_public=True):
                from .lms_publishing import hide_listing

                row.is_public = False
                hide_listing(row)
            missing.update(source_present=False, is_public=False)
            connection.last_snapshot_id = fingerprint
            connection.last_success_at = timezone.now()
            connection.last_error_code = ""
            connection.sync_lease = connection.lease_expires_at = None
            connection.save()
            result = {
                **metrics,
                "new_courses": new,
                "new_revisions": descriptors,
                "inventory_items": len(items),
                "content_modules": 0,
            }
            LmsSyncRun.objects.filter(pk=run.pk, lease=lease).update(
                status="succeeded", metrics=result, finished_at=timezone.now()
            )
            return result
    except Exception as exc:
        code = exc.code if isinstance(exc, (SourceError, ServiceError)) else "registry_sync_failed"
        LmsSyncRun.objects.filter(pk=run.pk, lease=lease).update(
            status="failed", error_code=code, finished_at=timezone.now()
        )
        LmsConnection.objects.filter(pk=connection.pk, sync_lease=lease).update(
            sync_lease=None, lease_expires_at=None, last_error_code=code
        )
        raise
