"""Catalogue filters use Source placement IDs; commercial placement stays local."""

import os
from datetime import datetime
from zoneinfo import ZoneInfo

from django.core.cache import cache
from django.db.models import Count, F, Q
from django.db.models.functions import JSONObject
from django.utils import timezone
from ninja import Schema

from apps.catalog.lms_catalogue_rules import is_test_reference, verified_video_count
from apps.catalog.lms_metadata import overview
from apps.catalog.lms_models import LmsConnection, LmsCourse
from apps.catalog.lms_timing import teaching_status
from apps.learning.lms_models import LmsAccess
from core import html

from .common import router, staff
from .lms_sources import ConsoleLmsRowOut, _row


class ConsoleLmsCatalogueRow(ConsoleLmsRowOut):
    image_url: str
    description: str
    source_programme_id: str
    source_cohort_id: str
    source_cohort: str
    source_group_id: str
    source_group: str
    source_course_key: str
    tutor: str
    start_date: str
    end_date: str
    last_live_date: str
    teaching_active: bool
    activity_status: str
    source_learners: int | None
    platform_learners: int
    assigned_tutor_name: str = ""
    bunny_video_count: int
    bunny_collection_count: int
    # Listed on the catalogue as information only, before full publication.
    catalogue_preview: bool = False


class ConsoleLmsDeliveryCounts(Schema):
    all: int
    future: int
    mix: int
    recorded: int


class ConsoleLmsCatalogueOut(Schema):
    items: list[ConsoleLmsCatalogueRow]
    next_cursor: str | None
    total: int
    counts: ConsoleLmsDeliveryCounts
    time_zone: str
    as_of: str
    last_success_at: str | None
    synchronising: bool
    refresh_failed: bool
    qualification_error: str = ""


class ConsoleLmsFacet(Schema):
    id: str
    label: str
    programme_id: str = ""
    cohort_id: str = ""
    group_id: str = ""


class ConsoleLmsFacetsOut(Schema):
    programmes: list[ConsoleLmsFacet]
    cohorts: list[ConsoleLmsFacet]
    groups: list[ConsoleLmsFacet]
    courses: list[ConsoleLmsFacet]
    tutors: list[str]


def valid_facet(value):
    return value.strip().casefold() not in {
        "",
        "-",
        "?",
        "none",
        "null",
        "n/a",
        "undefined",
        "unassigned",
        "unassigned programme",
        "unassigned program",
        "text",
        "placeholder",
    }


def catalogue_candidates():
    today = datetime.now(ZoneInfo("Europe/London")).date().isoformat()
    return LmsCourse.objects.filter(
        Q(mapping_info__bunny_verification__eligible=True)
        | Q(source_metadata__teaching_start_date__gt=today)
        | Q(source_metadata__start_date__gt=today)
    )


def included(row):
    if is_test_reference(row):
        return False
    return verified_video_count(row) > 0 or (
        row.source_present
        and teaching_status(row.source_metadata or {}, has_videos=False)["activity_status"] == "future"
    )


@router.get("/lms-catalogue/facets", response=ConsoleLmsFacetsOut)
def lms_catalogue_facets(request):
    staff(request)
    options = {key: {} for key in ("programmes", "cohorts", "groups", "courses")}
    tutors = set()
    for row in (
        catalogue_candidates()
        .annotate(bunny_proof=F("mapping_info__bunny_verification"))
        .only("source_metadata", "source_present", "course_id", "source_title", "lecturer_name")[:10000]
    ):
        row.mapping_info = {"bunny_verification": row.bunny_proof or {}}
        if not included(row):
            continue
        data = row.source_metadata or {}
        parents = {key: str(data.get(key) or "") for key in ("programme_id", "cohort_id", "group_id")}
        for plural, field in (("programmes", "programme"), ("cohorts", "cohort"), ("groups", "group")):
            identity = parents[field + "_id"]
            label = html.plain(data.get(field + "_name") or "", 160).strip()
            if identity and valid_facet(identity) and valid_facet(label):
                options[plural][identity] = {
                    "id": identity,
                    "label": label,
                    **parents,
                }
        key = html.plain(row.source_title).strip().casefold()
        options["courses"][key] = {"id": key, "label": html.plain(row.source_title, 160)}
        if data.get("tutor_name") or row.lecturer_name:
            tutors.add(data.get("tutor_name") or row.lecturer_name)
    return {
        **{
            key: sorted(value.values(), key=lambda item: item["label"].casefold())
            for key, value in options.items()
        },
        "tutors": sorted(tutors),
    }


def catalogue_row(row, count=0, tutors=None):
    from apps.catalog.lms_covers import image_url

    tutor_id = row.mapping_info.get("tutor_id")
    if tutor_id and tutors is None:
        from apps.identity.models import User

        tutors = {str(u.pk): u.full_name for u in User.objects.filter(pk=tutor_id, is_active=True)}
    data = row.source_metadata or {}
    proof = row.mapping_info.get("bunny_verification") or {}
    videos = verified_video_count(row)
    timing = teaching_status(data, has_videos=videos > 0)
    return {
        **_row(row),
        "image_url": image_url(row, console=True),
        "description": row.caption or html.plain(overview(data), 500),
        "source_programme": str(data.get("programme_name") or ""),
        "source_programme_id": str(data.get("programme_id") or ""),
        "source_cohort_id": str(data.get("cohort_id") or ""),
        "source_cohort": str(data.get("cohort_name") or ""),
        "source_group_id": str(data.get("group_id") or ""),
        "source_group": str(data.get("group_name") or ""),
        "source_course_key": html.plain(row.source_title).strip().casefold(),
        "tutor": str(data.get("tutor_name") or row.lecturer_name or ""),
        **timing,
        "source_learners": data.get("learner_count"),
        "platform_learners": count,
        "assigned_tutor_name": (tutors or {}).get(str(tutor_id), ""),
        "bunny_video_count": videos,
        "bunny_collection_count": len(proof.get("collections", [])) if videos else 0,
        "catalogue_preview": bool(row.mapping_info.get("catalogue_preview")) and not row.is_public,
    }


@router.get("/lms-catalogue", response=ConsoleLmsCatalogueOut)
def lms_catalogue(
    request,
    cursor: str = "",
    q: str = "",
    programme: str = "",
    cohort: str = "",
    group: str = "",
    course: str = "",
    tutor: str = "",
    activity: str = "",
    visibility: str = "",
):
    staff(request)
    # Metadata only, bounded by the Source contract's 10,000 module limit. Read
    # facets before paging in the UI; no lesson, quiz, asset or learner rows.
    query = (
        catalogue_candidates()
        .select_related("latest_revision")
        .annotate(
            display_mapping=JSONObject(
                method=F("mapping_info__method"),
                source_programme=F("mapping_info__source_programme"),
                bunny_verification=F("mapping_info__bunny_verification"),
                tutor_id=F("mapping_info__tutor_id"),
                catalogue_preview=F("mapping_info__catalogue_preview"),
            )
        )
        .defer("latest_revision__payload", "mapping_info")
        .order_by("id")
    )
    if visibility == "archived":
        query = query.filter(Q(archived_at__isnull=False) | Q(source_present=False))
    else:
        query = query.filter(source_present=True, archived_at__isnull=True)
    if visibility in {"shown", "hidden"}:
        query = query.filter(is_public=visibility == "shown")
    counts = dict(
        LmsAccess.objects.filter(status="active")
        .values("source_course_id")
        .annotate(n=Count("user_id", distinct=True))
        .values_list("source_course_id", "n")
    )
    selected = list(query[:10001])
    from apps.identity.models import User

    tutor_ids = {r.display_mapping.get("tutor_id") for r in selected if r.display_mapping.get("tutor_id")}
    tutors = {str(u.pk): u.full_name for u in User.objects.filter(pk__in=tutor_ids, is_active=True)}
    rows = []
    for row in selected:
        row.mapping_info = {
            "method": row.display_mapping.get("method") or "manual",
            "source_programme": row.display_mapping.get("source_programme") or "",
            "bunny_verification": row.display_mapping.get("bunny_verification") or {},
            "tutor_id": row.display_mapping.get("tutor_id"),
            "catalogue_preview": row.display_mapping.get("catalogue_preview") is True,
        }
        if included(row):
            rows.append(catalogue_row(row, counts.get(row.pk, 0), tutors))
    for field, value in (
        ("source_programme_id", programme),
        ("source_cohort_id", cohort),
        ("source_group_id", group),
        ("source_course_key", course),
        ("tutor", tutor),
    ):
        if value:
            rows = [row for row in rows if row[field] == value]
    if q:
        needle = q[:160].casefold()
        rows = [
            row
            for row in rows
            if needle
            in " ".join(
                str(row[key])
                for key in (
                    "title",
                    "source_title",
                    "tutor",
                    "source_programme",
                    "source_cohort",
                    "source_group",
                )
            ).casefold()
        ]
    # Counts share this exact metadata/filter snapshot, before delivery selection
    # or pagination. They do not require a separate request or lesson reads.
    delivery_counts = {
        "all": len(rows),
        **{key: sum(row["activity_status"] == key for row in rows) for key in ("future", "mix", "recorded")},
    }
    if activity == "active":
        rows = [row for row in rows if row["teaching_active"]]
    elif activity:
        rows = [row for row in rows if row["activity_status"] == activity]
    total = len(rows)
    if cursor:
        rows = [row for row in rows if str(row["id"]) > cursor]
    from apps.catalog.lms_jobs import request_key

    connection = LmsConnection.objects.filter(source_id=os.getenv("LMS_SOURCE_ID", "")).first()
    syncing = bool(
        cache.get(request_key(os.getenv("LMS_SOURCE_ID", "")))
        or (
            connection
            and connection.sync_lease
            and connection.lease_expires_at
            and connection.lease_expires_at > timezone.now()
        )
    )
    return {
        "items": rows[:100],
        "next_cursor": str(rows[99]["id"]) if len(rows) > 100 else None,
        "total": total,
        "counts": delivery_counts,
        "time_zone": "Europe/London",
        "as_of": datetime.now(ZoneInfo("Europe/London")).isoformat(),
        "last_success_at": connection.last_success_at.isoformat()
        if connection and connection.last_success_at
        else None,
        "synchronising": syncing,
        "refresh_failed": bool(connection and connection.last_error_code),
        "qualification_error": cache.get("lms-bunny-error:" + os.getenv("LMS_SOURCE_ID", "")) or "",
    }
