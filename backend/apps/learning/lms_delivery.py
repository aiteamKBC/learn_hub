"""Local delivery rights and replay progress; source meetings remain read-only."""

import hashlib
import json
import time
from copy import deepcopy
from datetime import UTC, date, datetime
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.db import transaction
from django.utils import timezone

from apps.catalog.lms_live import LiveSource, cache_call, is_live, read_delivery
from apps.catalog.lms_source import SourceConfig, SourceError
from core import html
from core.errors import ServiceError

from .lms_models import LmsProgress

UNAVAILABLE = {"cancelled", "canceled", "deleted", "superseded", "failed"}
# The same explicit Windows aliases as LMS session_component_identity.py.
# Return IANA names so Python and the browser apply the same daylight savings.
TIMEZONE_ALIASES = {
    "GMT Standard Time": "Europe/London",
    "UTC": "UTC",
    "W. Europe Standard Time": "Europe/Berlin",
    "Romance Standard Time": "Europe/Paris",
    "Egypt Standard Time": "Africa/Cairo",
    "Arabian Standard Time": "Asia/Dubai",
}


def scope_for(course, *, delivery=None):
    source = course.source_metadata or {}
    saved = deepcopy(course.mapping_info.get("delivery_scope") or {})
    if delivery is not None:
        saved = {**delivery["module"], "schedule_module_id": delivery["schedule_module_id"]}
    owner = (
        saved.get("schedule_module_id")
        if delivery is not None
        else (source.get("teams_shared_source_module_id") or course.external_id)
        if "teams_shared_source_module_id" in source
        else saved.get("schedule_module_id")
    )
    return {
        "module_id": course.external_id,
        "group_id": source.get("group_id", saved.get("group_id"))
        if delivery is None
        else saved.get("group_id"),
        "cohort_id": source.get("cohort_id", saved.get("cohort_id"))
        if delivery is None
        else saved.get("cohort_id"),
        "start_date": source.get("start_date", saved.get("start_date"))
        if delivery is None
        else saved.get("start_date"),
        "end_date": source.get("end_date", saved.get("end_date"))
        if delivery is None
        else saved.get("end_date"),
        "schedule_module_id": owner or course.external_id,
        "delivery_kind": course.delivery_kind,
        "group_label": course.group_label or source.get("group_name") or source.get("cohort_name") or "",
    }


def source_delivery(course, *, refresh=False):
    try:
        return read_delivery(course, refresh=refresh)["payload"]
    except SourceError as exc:
        raise ServiceError(
            exc.code, "The session schedule is temporarily unavailable from the LMS.", status=503
        ) from None


def instant(value):
    try:
        result = (
            value
            if isinstance(value, datetime)
            else datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        )
        return result.replace(tzinfo=UTC) if result.tzinfo is None else result
    except (ValueError, TypeError):
        return None


def scoped_occurrences(scope, payload):
    module = payload["module"]
    comparisons = (
        ("module_id", module["id"]),
        ("group_id", module.get("group_id")),
        ("cohort_id", module.get("cohort_id")),
        ("schedule_module_id", payload.get("schedule_module_id")),
    )
    if any(key in scope and str(scope[key] or "") != str(value or "") for key, value in comparisons):
        raise ServiceError(
            "delivery_changed",
            "This delivery group has changed. Ask the course administrator to review your access.",
            status=409,
        )
    start, end = scope.get("start_date"), scope.get("end_date")
    try:
        first = date.fromisoformat(str(start)[:10]) if start else None
        last = date.fromisoformat(str(end)[:10]) if end else None
    except ValueError:
        raise ServiceError(
            "delivery_scope_invalid", "The delivery dates need an administrator's review.", status=409
        ) from None
    if first and last and first > last:
        raise ServiceError(
            "delivery_scope_invalid", "The delivery end date is before its start date.", status=409
        )
    rows = []
    for row in payload["occurrences"]:
        if str(row.get("status") or "").lower() in UNAVAILABLE:
            continue
        at = instant(row.get("start_at"))
        until = instant(row.get("end_at"))
        if not at or not until or until <= at:
            continue
        zone = row.get("timezone") or "Europe/London"
        zone = TIMEZONE_ALIASES.get(zone, zone)
        try:
            day = at.astimezone(ZoneInfo(zone)).date()
        except (ZoneInfoNotFoundError, ValueError, TypeError):
            raise ServiceError(
                "delivery_timezone_invalid", "The source session timezone needs review.", status=409
            ) from None
        if (first and day < first) or (last and day > last):
            continue
        rows.append({**row, "timezone": zone})
    return rows


def rows_for(access, *, refresh=False):
    if not is_live(access.revision):
        raise ServiceError(
            "delivery_unavailable", "This historical material has no live delivery reference.", status=409
        )
    scope = access.entitlement_scope or scope_for(access.source_course)
    payload = source_delivery(access.source_course, refresh=refresh)
    rows = scoped_occurrences(scope, payload)
    from .lms_sale_access import selection

    selected = selection(access)
    if selected is not None:
        # A shared or unlinked meeting cannot reveal an unpaid activity.
        rows = [row for row in rows if row.get("component_ids") and set(row["component_ids"]) <= selected]
    return scope, payload, rows


def scope_proposal(access):
    if access.status != "active" or not is_live(access.revision):
        raise ServiceError("delivery_unavailable", "This active source right cannot be updated.", status=409)
    payload = source_delivery(access.source_course, refresh=True)
    latest = scope_for(access.source_course, delivery=payload)
    scoped_occurrences(latest, payload)
    previous = access.entitlement_scope
    if not all(key in previous for key in ("module_id", "group_id", "cohort_id", "schedule_module_id")):
        raise ServiceError(
            "delivery_scope_unknown",
            "Review this historical delivery right before changing its dates.",
            status=409,
        )
    for key in ("module_id", "group_id", "cohort_id", "schedule_module_id"):
        if str(previous[key] or "") != str(latest.get(key) or ""):
            raise ServiceError(
                "delivery_changed",
                "A delivery update cannot move the learner to a different group.",
                status=409,
            )
    latest["delivery_kind"] = previous.get("delivery_kind", latest["delivery_kind"])
    fingerprint = hashlib.sha256(json.dumps(latest, sort_keys=True, default=str).encode()).hexdigest()
    return latest, fingerprint


@transaction.atomic
def refresh_scope(access, *, by, reason, expected_fingerprint=None):
    """An explicit, audited extension of delivery dates, never a different group."""
    from .lms_models import LmsAccess

    if not by.is_staff or not by.is_active:
        raise ServiceError("forbidden", "Only an administrator can update delivery access.", status=403)
    reason = html.plain(reason, limit=500)
    if not 8 <= len(reason.strip()) <= 500:
        raise ServiceError("reason_required", "Enter a reason between 8 and 500 characters.")
    current = (
        LmsAccess.objects.select_for_update()
        .select_related("source_course__connection", "revision")
        .get(pk=access.pk)
    )
    if current.status != "active" or not is_live(current.revision):
        raise ServiceError("delivery_unavailable", "This active source right cannot be updated.", status=409)
    latest, fingerprint = scope_proposal(current)
    if expected_fingerprint is not None and expected_fingerprint != fingerprint:
        raise ServiceError(
            "delivery_scope_changed",
            "The source delivery changed. Review the current dates before applying them.",
            status=409,
        )
    before = deepcopy(current.entitlement_scope)
    # Retain the purchased mode and commercial limits. A source edit cannot
    # convert a recording purchase into a live licence.
    history = list(before.pop("amendment_history", []))
    history.append(
        {
            "changed_at": timezone.now().isoformat(),
            "by": str(by.pk),
            "reason": reason.strip(),
            "previous_scope": before,
        }
    )
    current.entitlement_scope = {**before, **latest, "amendment_history": history}
    current.save(update_fields=["entitlement_scope", "updated_at"])
    return current


def progress_key(occurrence_id, artifact_id):
    return "session-recording:" + hashlib.sha256((occurrence_id + ":" + artifact_id).encode()).hexdigest()


def state(rows, now=None):
    now = now or timezone.now()
    if rows and all(instant(row["start_at"]) > now for row in rows):
        return "upcoming"
    future = any(instant(row["end_at"]) > now for row in rows)
    recorded = any(any(r["state"] == "ready" for r in row.get("recordings", [])) for row in rows)
    return "mix" if future and recorded else "live" if future else "recorded"


def player(access):
    from .lms_attendance import fingerprint
    from .lms_attendance_models import LmsAttendance

    scope, _, rows = rows_for(access)
    now = timezone.now()
    progress = {
        p.component_id: p for p in LmsProgress.objects.filter(access=access, revision=access.revision)
    }
    result = []
    attendance = {row.occurrence_id: row for row in LmsAttendance.objects.filter(access=access)}
    for row in rows:
        verified = attendance.get(row["id"])
        current = bool(verified and verified.occurrence_fingerprint == fingerprint(access, scope, row))
        recordings = []
        groups = {}
        for recording in row.get("recordings", []):
            groups.setdefault(recording.get("media_identity") or recording["id"], []).append(recording)
        for aliases in groups.values():
            recording = next((a for a in aliases if a["state"] == "ready"), aliases[0])
            saved = [
                progress[progress_key(row["id"], a["id"])]
                for a in aliases
                if progress_key(row["id"], a["id"]) in progress
            ]
            p = max(saved, key=lambda p: (bool(p.completed_at), p.updated_at), default=None)
            recordings.append(
                {
                    "id": recording["id"],
                    "state": recording["state"],
                    "position_sec": p.position_sec if p else 0,
                    "duration_seconds": p.duration_seconds if p else recording.get("duration_seconds") or 0,
                    "completed": bool(p and p.completed_at),
                }
            )
        result.append(
            {
                "id": row["id"],
                "session_number": row["session_number"],
                "start_at": row["start_at"],
                "end_at": row["end_at"],
                "timezone": row["timezone"],
                "status": row["status"],
                "can_join": scope.get("delivery_kind") in {"live", "mix"}
                and instant(row["end_at"]) > now
                and bool(row.get("join_url")),
                "recordings": recordings,
                "component_ids": row.get("component_ids", []),
                "attendance_status": verified.status if current else "unconfirmed",
                "attendance_verified_at": verified.verified_at if current else None,
                "attendance_method": "staff_verified" if current else None,
            }
        )
    return {
        "delivery_kind": scope.get("delivery_kind", "recorded"),
        "state": state(rows),
        "sessions": result,
        "start_date": scope.get("start_date"),
        "end_date": scope.get("end_date"),
    }


def recording_for(access, occurrence_id, artifact_id, *, refresh=False):
    scope, payload, rows = rows_for(access, refresh=refresh)
    row = next((row for row in rows if row["id"] == occurrence_id), None)
    asset = next((r for r in (row or {}).get("recordings", []) if r["id"] == artifact_id), None)
    if not row or not asset:
        raise ServiceError("not_found", "This recording is not part of your delivery.", status=404)
    if asset["state"] != "ready":
        raise ServiceError("recording_processing", "The LMS recording is still being prepared.", status=409)
    return scope, payload, rows, row, asset


def join(*, user, access_id, occurrence_id):
    from .lms_services import access_for

    access = access_for(user, access_id)
    scope, _, rows = rows_for(access, refresh=True)
    row = next((r for r in rows if r["id"] == occurrence_id), None)
    if scope.get("delivery_kind") not in {"live", "mix"}:
        raise ServiceError(
            "no_live_access", "Your purchase includes recordings, without live sessions.", status=403
        )
    if not row or instant(row["end_at"]) <= timezone.now() or not row.get("join_url"):
        raise ServiceError(
            "session_unavailable", "This live session is unavailable or has ended.", status=409
        )
    from urllib.parse import urlsplit

    url = urlsplit(row["join_url"])
    if (
        url.scheme != "https"
        or url.hostname not in {"teams.microsoft.com", "teams.live.com", "teams.cloud.microsoft"}
        or url.username
        or url.password
    ):
        raise ServiceError("session_unavailable", "The source meeting link is unavailable.", status=503)
    _, _, current_rows = rows_for(access_for(user, access.pk, light=True))
    if not any(current["id"] == occurrence_id for current in current_rows):
        raise ServiceError(
            "session_unavailable", "This session is no longer included in your access.", status=404
        )
    return {"url": row["join_url"]}


def recording_media(*, user, access_id, occurrence_id, artifact_id):
    from .lms_services import access_for

    access = access_for(user, access_id)
    recording_for(access, occurrence_id, artifact_id)
    try:
        identity = f"{access.source_course_id}:{occurrence_id}:{artifact_id}"
        key = "lms-recording-grant:" + hashlib.sha256(identity.encode()).hexdigest()
        value = cache_call("get", key)
        if value is None:
            lock, lease = key + ":lock", uuid4().hex
            if not cache_call("add", lock, lease, timeout=90):
                for _ in range(50):
                    time.sleep(0.1)
                    value = cache_call("get", key)
                    if value is not None:
                        break
                if value is None:
                    raise SourceError("media_grant_in_progress")
            else:
                try:
                    with LiveSource(SourceConfig.from_env()) as source:
                        value = source.recording(access.source_course.external_id, occurrence_id, artifact_id)
                    ttl = min(240, int((instant(value["expires_at"]) - timezone.now()).total_seconds()) - 30)
                    if ttl <= 0:
                        raise SourceError("expired_media_grant")
                    cache_call("set", key, value, timeout=ttl)
                finally:
                    try:
                        if cache_call("get", lock) == lease:
                            cache_call("delete", lock)
                    except SourceError:
                        pass  # Bounded leases expire without masking the provider result.
    except SourceError as exc:
        raise ServiceError(exc.code, "The LMS recording is temporarily unavailable.", status=503) from None
    recording_for(access_for(user, access.pk, light=True), occurrence_id, artifact_id)
    return {key: value[key] for key in ("url", "kind", "expires_at")}


@transaction.atomic
def save_watch(*, user, access_id, occurrence_id, artifact_id, position_sec, duration_seconds):
    from .lms_services import access_for

    access = access_for(user, access_id, lock=True)
    scope, payload, rows, _, asset = recording_for(access, occurrence_id, artifact_id)
    if (
        any(
            isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 86400
            for value in (position_sec, duration_seconds)
        )
        or duration_seconds <= 0
        or position_sec > duration_seconds + 2
    ):
        raise ServiceError("invalid_position", "Send a valid recording duration and playback position.")
    trusted_duration = asset.get("duration_seconds") or 0
    if trusted_duration and abs(duration_seconds - trusted_duration) > max(30, trusted_duration * 0.05):
        raise ServiceError(
            "recording_duration_changed",
            "The source recording duration differs from this player. Refresh the recording.",
            status=409,
        )
    p, _ = LmsProgress.objects.get_or_create(
        access=access,
        revision=access.revision,
        component_id=progress_key(occurrence_id, artifact_id),
        defaults={"user": user, "org_id": access.org_id},
    )
    now = timezone.now()
    elapsed = max(0, min(30, (now - p.last_heartbeat_at).total_seconds())) if p.last_heartbeat_at else 0
    advance = position_sec - p.position_sec
    if elapsed and 0 < advance <= elapsed + 2:
        intervals = [
            *p.watched_intervals,
            [max(0, position_sec - min(advance, elapsed)), min(position_sec, duration_seconds)],
        ]
        merged = []
        for start, end in sorted(intervals):
            if merged and start <= merged[-1][1]:
                merged[-1][1] = max(end, merged[-1][1])
            else:
                merged.append([start, end])
        p.watched_intervals = merged
    p.position_sec = min(position_sec, duration_seconds)
    p.duration_seconds = trusted_duration or max(p.duration_seconds, duration_seconds)
    p.last_heartbeat_at = now
    if (
        trusted_duration
        and p.watched_intervals
        and sum(end - start for start, end in p.watched_intervals) + max(10, p.duration_seconds * 0.02)
        >= p.duration_seconds
    ):
        p.completed_at = p.completed_at or now
    p.save()
    # Replaying never fabricates live attendance. Recorded delivery completes
    # only explicitly linked activities after all their recordings were watched.
    if p.completed_at:
        complete_watched_components(user=user, access=access, scope=scope, rows=rows, now=now)
    return {
        "position_sec": p.position_sec,
        "duration_seconds": p.duration_seconds,
        "completed": bool(p.completed_at),
    }


def complete_watched_components(
    *, user, access, scope, rows, now=None, touch_access=True, refresh_projection=True
):
    """Only actual completed recordings plus required tutor decisions count."""
    from .lms_services import component_for, refresh_enrollment_progress

    if scope.get("delivery_kind") not in {"recorded", "mix"}:
        return
    now = now or timezone.now()
    done = set(
        LmsProgress.objects.filter(access=access, completed_at__isnull=False).values_list(
            "component_id", flat=True
        )
    )
    for component_id in {c for row in rows for c in row.get("component_ids", [])}:
        related = [r for r in rows if component_id in r.get("component_ids", [])]
        if scope.get("delivery_kind") == "mix" and any(
            instant(r["end_at"]) > access.granted_at for r in related
        ):
            continue

        def watched(row):
            groups = {}
            for recording in row.get("recordings", []):
                groups.setdefault(recording.get("media_identity") or recording["id"], []).append(recording)
            return bool(groups) and all(
                any(a["state"] == "ready" and progress_key(row["id"], a["id"]) in done for a in aliases)
                for aliases in groups.values()
            )

        if not related or not all(watched(r) for r in related):
            continue
        component = component_for(access, component_id)
        from .lms_completion import reviewed
        from .lms_reflection import required

        if (
            component["type"] in {"quiz", "assignment"}
            or required(component, access)
            and not reviewed(access, component_id)
        ):
            continue
        LmsProgress.objects.get_or_create(
            access=access,
            revision=access.revision,
            component_id=component_id,
            defaults={"user": user, "org_id": access.org_id, "completed_at": now},
        )
        LmsProgress.objects.filter(
            access=access, revision=access.revision, component_id=component_id, completed_at__isnull=True
        ).update(completed_at=now, updated_at=now)
    if refresh_projection:
        refresh_enrollment_progress(access, touch_access=touch_access)
