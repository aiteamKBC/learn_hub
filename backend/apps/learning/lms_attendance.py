"""Explicit destination staff verification of owned live attendance.

Opening a lobby, replaying a recording and learner-entered time never write
attendance. Exact scoped Source occurrence identities are required throughout.
"""

import hashlib
import json
from copy import deepcopy

from django.db import transaction
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404
from django.utils import timezone

from core import html
from core.errors import ServiceError

from .lms_attendance_models import LmsAttendance, LmsAttendanceRevision
from .lms_delivery import complete_watched_components, instant, rows_for
from .lms_models import LmsAccess, LmsProgress
from .lms_services import access_for, component_for, content_outline, refresh_enrollment_progress


def context(access, scope, row):
    return {
        "source_course_id": str(access.source_course_id),
        **{key: scope.get(key) for key in ("module_id", "group_id", "cohort_id", "schedule_module_id")},
        "occurrence_id": row["id"],
        "series_id": row.get("series_id"),
        "start_at": row["start_at"],
        "end_at": row["end_at"],
        "timezone": row["timezone"],
        "session_number": row.get("session_number"),
        "component_ids": sorted(row.get("component_ids", [])),
    }


def fingerprint(access, scope, row):
    return hashlib.sha256(
        json.dumps(context(access, scope, row), sort_keys=True, default=str).encode()
    ).hexdigest()


def live_links(access, row, kinds=None):
    if kinds is None:
        outline = content_outline(access.source_course, access.revision)
        kinds = {component["id"]: component["type"] for component in outline["components"]}
    return [identity for identity in row.get("component_ids", []) if kinds.get(identity) == "live_session"]


def eligible(access, scope, row, kinds=None):
    now = timezone.now()
    return (
        access.status == "active"
        and (access.access_expires_at is None or access.access_expires_at > now)
        and scope.get("delivery_kind") in {"live", "mix"}
        and instant(row["start_at"]) < instant(row["end_at"]) <= now
        and len(live_links(access, row, kinds)) == 1
    )


def snapshot(row):
    return {
        "status": row.status,
        "attended_seconds": row.attended_seconds,
        "completion_override": row.completion_override,
        "reason": row.reason,
        "evidence_reference": row.evidence_reference,
        "source_context": deepcopy(row.source_context),
        "occurrence_fingerprint": row.occurrence_fingerprint,
        "component_id": row.component_id,
        "verified_by": str(row.verified_by_id),
        "verified_at": row.verified_at.isoformat(),
    }


def page(*, user, access_id, staff=False):
    if staff:
        if not user.is_active or not user.is_staff:
            raise ServiceError("forbidden", "Only course administrators can manage attendance.", status=403)
        access = get_object_or_404(
            LmsAccess.objects.select_related("source_course", "revision", "user"), pk=access_id
        )
    else:
        access = access_for(user, access_id)
    scope, _, sessions = rows_for(access)
    records_query = LmsAttendance.objects.filter(access=access)
    if staff:
        records_query = records_query.prefetch_related(
            Prefetch(
                "revisions",
                queryset=LmsAttendanceRevision.objects.order_by("-version"),
                to_attr="history_rows",
            )
        )
    records = {row.occurrence_id: row for row in records_query}
    kinds = (
        {
            component["id"]: component["type"]
            for component in content_outline(access.source_course, access.revision)["components"]
        }
        if staff
        else None
    )
    items = []
    for session in sessions:
        row = records.get(session["id"])
        current = fingerprint(access, scope, session)
        stale = bool(row and row.occurrence_fingerprint != current)
        items.append(
            {
                "occurrence_id": session["id"],
                "session_number": session["session_number"],
                "start_at": session["start_at"],
                "end_at": session["end_at"],
                "timezone": session["timezone"],
                "status": row.status if row and not stale else "unconfirmed",
                "previous_status": row.status if row and stale else None,
                "attended_seconds": row.attended_seconds if row and not stale else None,
                "verification_method": "staff_verified" if row and not stale else None,
                "verified_at": row.verified_at if row else None,
                "stale": stale,
                "completion_override": row.completion_override if row and not stale else False,
                "version": row.version if row else 0,
                "can_record": staff and user.pk != access.user_id and eligible(access, scope, session, kinds),
                "fingerprint": current if staff else "",
                "reason": row.reason if staff and row else "",
                "evidence_reference": row.evidence_reference if staff and row else "",
                "history": [
                    {"version": old.version, "changed_at": old.created_at, "snapshot": old.snapshot}
                    for old in row.history_rows[:50]
                ]
                if staff and row
                else [],
            }
        )
    return {
        "access_id": access.pk,
        "learner_name": access.user.full_name,
        "delivery_kind": scope.get("delivery_kind") or "",
        "items": items,
    }


def reconcile(access, component, *, scope=None, sessions=None, touch_access=False):
    """Recompute a live component; an absence correction preserves its history."""
    if component["type"] != "live_session":
        return False
    if scope is None or sessions is None:
        scope, _, sessions = rows_for(access)
    linked = [row for row in sessions if component["id"] in row.get("component_ids", [])]
    valid = False
    override = False
    if (
        scope.get("delivery_kind") in {"live", "mix"}
        and len(linked) == 1
        and len(live_links(access, linked[0])) == 1
        and instant(linked[0]["end_at"]) <= timezone.now()
    ):
        row = LmsAttendance.objects.filter(
            access=access, occurrence_id=linked[0]["id"], component_id=component["id"]
        ).first()
        valid = bool(
            row
            and row.status == "present"
            and row.occurrence_fingerprint == fingerprint(access, scope, linked[0])
        )
        override = bool(valid and row.completion_override)
    from .lms_completion import reviewed
    from .lms_reflection import required

    completed = valid and (override or not required(component, access) or reviewed(access, component["id"]))
    progress = LmsProgress.objects.filter(
        access=access, revision=access.revision, component_id=component["id"]
    ).first()
    if completed:
        if progress is None:
            progress = LmsProgress(
                access=access,
                revision=access.revision,
                component_id=component["id"],
                user_id=access.user_id,
                org_id=access.org_id,
            )
        if progress.completed_at is None:
            progress.completed_at = timezone.now()
            progress.save()
    elif progress and progress.completed_at:
        progress.completed_at = None
        progress.save(update_fields=["completed_at", "updated_at"])
    # Existing eligible pre-grant Mix replays remain valid if attendance is absent.
    complete_watched_components(
        user=access.user,
        access=access,
        scope=scope,
        rows=sessions,
        touch_access=touch_access,
        refresh_projection=False,
    )
    refresh_enrollment_progress(access, touch_access=touch_access)
    return LmsProgress.objects.filter(
        access=access, revision=access.revision, component_id=component["id"], completed_at__isnull=False
    ).exists()


def record(
    *,
    by,
    access_id,
    occurrence_id,
    expected_version,
    expected_fingerprint,
    status,
    attended_seconds,
    completion_override,
    reason,
    evidence_reference,
):
    if not by.is_active or not by.is_staff:
        raise ServiceError("forbidden", "Only course administrators can verify attendance.", status=403)
    access = get_object_or_404(
        LmsAccess.objects.select_related("source_course", "revision", "user"), pk=access_id
    )
    if access.user_id == by.pk:
        raise ServiceError(
            "self_verification", "Ask another administrator to verify your attendance.", status=403
        )
    reason = html.plain(reason, 2000).strip()
    evidence_reference = html.plain(evidence_reference, 1000).strip()
    if len(reason) < 12:
        raise ServiceError("reason_required", "Explain which actual attendance evidence you checked.")
    if status not in {"present", "absent"}:
        raise ServiceError("invalid_attendance", "Choose present or absent.")
    scope, _, sessions = rows_for(access, refresh=True)
    session = next((row for row in sessions if row["id"] == occurrence_id), None)
    if session is None:
        raise ServiceError(
            "session_unavailable", "This session is outside the purchased delivery.", status=404
        )
    if not eligible(access, scope, session):
        raise ServiceError(
            "attendance_unavailable",
            "Verify a completed, uniquely linked live session within active learner access.",
            status=409,
        )
    current = fingerprint(access, scope, session)
    if expected_fingerprint != current:
        raise ServiceError(
            "schedule_changed",
            "The source schedule changed. Reload attendance before verifying it.",
            status=409,
        )
    duration = int((instant(session["end_at"]) - instant(session["start_at"])).total_seconds())
    if attended_seconds is not None and (
        isinstance(attended_seconds, bool)
        or not isinstance(attended_seconds, int)
        or not 0 <= attended_seconds <= duration
    ):
        raise ServiceError("attendance_time", "Recorded presence cannot exceed the actual session duration.")
    if status == "absent" and (completion_override or attended_seconds not in (None, 0)):
        raise ServiceError(
            "attendance_time", "An absence cannot have attended time or a completion override."
        )
    component_id = live_links(access, session)[0]
    component = component_for(access, component_id)
    with transaction.atomic():
        access = LmsAccess.objects.select_for_update().get(pk=access.pk)
        if not eligible(access, scope, session):
            raise ServiceError(
                "attendance_unavailable",
                "The learner access changed. Reload before verifying attendance.",
                status=409,
            )
        row = (
            LmsAttendance.objects.select_for_update()
            .filter(access=access, occurrence_id=occurrence_id)
            .first()
        )
        if (row.version if row else 0) != expected_version:
            raise ServiceError(
                "attendance_changed", "Another administrator updated this record. Reload it.", status=409
            )
        if row is None:
            row = LmsAttendance(
                access=access,
                user_id=access.user_id,
                org_id=access.org_id,
                occurrence_id=occurrence_id,
                version=0,
            )
        row.component_id = component_id
        row.status, row.attended_seconds, row.completion_override = (
            status,
            attended_seconds,
            completion_override,
        )
        row.occurrence_fingerprint = current
        row.source_context = context(access, scope, session) | {
            "expected_hours": component.get("expected_otjh") or 0
        }
        row.reason, row.evidence_reference, row.verified_by, row.verified_at = (
            reason,
            evidence_reference,
            by,
            timezone.now(),
        )
        row.version += 1
        row.save()
        LmsAttendanceRevision.objects.create(
            attendance=row,
            user_id=row.user_id,
            org_id=row.org_id,
            version=row.version,
            snapshot=snapshot(row),
            changed_by=by,
        )
        reconcile(access, component, scope=scope, sessions=sessions)
        return row
