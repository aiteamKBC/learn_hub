"""Required-activity progress, transparent learning time and local completion awards.

Source certificate_progress counts activities with finite positive allocated
expected_otjh, independently of hours earned. A standalone commercial course
does not confer official apprenticeship OTJ credit. Awards here use the existing
destination certificate design and require every Required activity.
"""

import hashlib
import json
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone

from apps.catalog.lms_live import is_live
from core.errors import ServiceError
from core.lms_content import playback_policy

from .lms_achievement_models import LmsAchievement
from .lms_models import LmsProgress
from .lms_work_models import LmsSubmission


def hours(value):
    # The read-only Source JSON transport serialises database Decimal values as
    # strings. Convert that wire representation before applying its numeric rule.
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal, str)):
        return Decimal(0)
    try:
        result = Decimal(str(value))
    except InvalidOperation:
        return Decimal(0)
    return result if result.is_finite() and result > 0 else Decimal(0)


def required_ids(payload):
    return {
        row["id"]
        for row in payload["components"]
        if hours(row.get("expected_otjh")) and not row.get("local_hidden") and not row.get("local_removed")
    }


def percentage(required, completed):
    return (
        (Decimal(len(required & completed)) * 100 / len(required)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if required
        else Decimal(0)
    )


def declared(row):
    if row.source_context.get("workflow") == "reflection":
        return hours((row.payload.get("reflection") or {}).get("actualTimeHours"))
    from .lms_work_rules.assignment_hours import daily_totals

    return sum(
        daily_totals((row.payload.get("monthlyAssignment") or {}).get("timeEntries")).values(), Decimal(0)
    )


def evidence_done(access, components, progress, submissions, scope, sessions, present):
    from .lms_delivery import instant, progress_key
    from .lms_models import LmsAttempt
    from .lms_reflection import required as reflection_required

    accepted = {row.component_id for row in submissions if row.status == "accepted" and row.topic_id == ""}
    marked = {
        row.component_id
        for row in submissions
        if row.status in {"accepted", "partial"} and row.source_context.get("workflow") != "reflection"
    }
    passed = set(
        LmsAttempt.objects.filter(access=access, status="graded", result__passed=True).values_list(
            "component_id", flat=True
        )
    )
    done = set()

    def replayed(identity):
        related = [row for row in sessions if identity in row.get("component_ids", [])]
        if scope.get("delivery_kind") not in {"recorded", "mix"} or not related:
            return False
        if scope.get("delivery_kind") == "mix" and any(
            instant(row["end_at"]) > access.granted_at for row in related
        ):
            return False
        for row in related:
            groups = {}
            for artifact in row.get("recordings", []):
                groups.setdefault(artifact.get("media_identity") or artifact["id"], []).append(artifact)
            if not groups or not all(
                any(
                    artifact["state"] == "ready"
                    and (p := progress.get(progress_key(row["id"], artifact["id"])))
                    and p.completed_at
                    for artifact in aliases
                )
                for aliases in groups.values()
            ):
                return False
        return True

    for key, component in components.items():
        row = progress.get(key)
        if not row or not row.completed_at:
            continue
        kind = component["type"]
        if kind not in {
            "reading",
            "reflection",
            "powerpoint",
            "quiz",
            "video",
            "podcast",
            "live_session",
            "recording_placeholder",
            "assignment",
        }:
            continue
        if kind == "live_session" and key in present:
            # The explicit audited manual completion override is a Source rule.
            if present[key] or not reflection_required(component, access) or key in accepted:
                done.add(key)
            continue
        if reflection_required(component, access) and kind != "assignment" and key not in accepted:
            continue
        if kind == "assignment" and key not in marked or kind == "quiz" and key not in passed:
            continue
        if kind in {"live_session", "recording_placeholder"} and not replayed(key):
            continue
        if kind in {"video", "podcast"}:
            policy = playback_policy(component.get("settings") or {})
            if (
                policy is None
                or sum(max(0, end - start) for start, end in row.watched_intervals)
                < policy[0] * policy[1] / 100
            ):
                continue
        done.add(key)
    return done


def report(access, *, payload=None, progress=None):
    from .lms_services import content_outline

    payload = payload if payload is not None else content_outline(access.source_course, access.revision)
    components = {row["id"]: row for row in payload["components"]}
    progress = (
        progress
        if progress is not None
        else {
            row.component_id: row
            for row in LmsProgress.objects.filter(access=access, revision=access.revision)
        }
    )
    required = required_ids(payload)
    submissions = list(LmsSubmission.objects.filter(access=access, component_id__in=components))
    claimed = sum((declared(row) for row in submissions), Decimal(0))
    reviewed = sum(
        (
            declared(row)
            for row in submissions
            if row.reviewed_at
            and (
                row.status == "accepted"
                or row.status == "partial"
                and row.source_context.get("workflow") != "reflection"
            )
        ),
        Decimal(0),
    )
    # Unique bounded intervals are playback evidence, never inferred attendance.
    watched = sum(
        (
            sum(max(0, end - start) for start, end in row.watched_intervals)
            for key, row in progress.items()
            if key in components and components[key]["type"] in {"video", "podcast"}
        ),
        0,
    )
    attendance_seconds = 0
    attendance_count = 0
    scope, sessions, present = {}, [], {}
    if access.source_course.source_metadata.get("session_count") or any(
        c["type"] in {"live_session", "recording_placeholder"} for c in components.values()
    ):
        from .lms_attendance import eligible, fingerprint
        from .lms_attendance_models import LmsAttendance
        from .lms_delivery import rows_for

        scope, _, sessions = rows_for(access)
        from .lms_delivery import progress_key

        for session in sessions:
            groups = {}
            for artifact in session.get("recordings", []):
                if artifact["state"] == "ready":
                    groups.setdefault(artifact.get("media_identity") or artifact["id"], []).append(artifact)
            for aliases in groups.values():
                intervals = []
                for artifact in aliases:
                    saved = progress.get(progress_key(session["id"], artifact["id"]))
                    if saved:
                        intervals.extend(saved.watched_intervals)
                merged = []
                for start, end in sorted(intervals):
                    if end <= start:
                        continue
                    if merged and start <= merged[-1][1]:
                        merged[-1][1] = max(end, merged[-1][1])
                    else:
                        merged.append([start, end])
                watched += sum(end - start for start, end in merged)
        current = {row["id"]: row for row in sessions}
        for row in LmsAttendance.objects.filter(access=access, status="present"):
            session = current.get(row.occurrence_id)
            if (
                session
                and row.occurrence_fingerprint == fingerprint(access, scope, session)
                and eligible(access, scope, session, {key: c["type"] for key, c in components.items()})
            ):
                attendance_count += 1
                attendance_seconds += row.attended_seconds or 0
                present[row.component_id] = row.completion_override
    done = evidence_done(access, components, progress, submissions, scope, sessions, present)
    from .lms_sale_access import selection

    selected = selection(access)
    if selected is not None:
        done &= selected
    award = LmsAchievement.objects.filter(access=access).select_related("certificate").first()
    reasons = []
    if award and award.certificate.revoked_at:
        reasons.append("Your certificate has been withdrawn. Contact the course administrator.")
    if not is_live(access.revision):
        reasons.append("This historical content version needs an administrator's award review.")
    if not access.enrollment_id:
        reasons.append("A full course enrolment is required for a completion certificate.")
    if access.entitlement_scope.get("component_ids") is not None:
        reasons.append("Complete the full course to receive its certificate.")
    elif selected is not None:
        reasons.append("Full course access is required for its completion certificate.")
    if not required:
        reasons.append("The LMS has not allocated any Required activities to this course.")
    elif required - done:
        reasons.append(f"Complete the remaining {len(required - done)} Required activities.")
    return {
        "required_count": len(required),
        "required_completed_count": len(required & done),
        "progress_pct": percentage(required, done),
        "allocated_hours": sum((hours(c.get("expected_otjh")) for c in components.values()), Decimal(0)),
        "completed_allocated_hours": sum(
            (hours(components[key].get("expected_otjh")) for key in done), Decimal(0)
        ),
        "watched_hours": Decimal(str(watched)) / 3600,
        "verified_attendance_hours": Decimal(attendance_seconds) / 3600,
        "verified_attendance_count": attendance_count,
        "declared_hours": claimed,
        "reviewed_declared_hours": reviewed,
        "official_otjh": None,
        "certificate_eligible": not reasons and not award,
        "certificate_id": award.certificate_id if award and not award.certificate.revoked_at else None,
        "certificate_reasons": reasons,
    }


@transaction.atomic
def claim(*, user, access_id):
    from .lms_services import access_for, content_outline
    from .models import Certificate, Enrollment
    from .services import _check_access, complete_course

    access = access_for(user, access_id, lock=True)
    previous = LmsAchievement.objects.filter(access=access).select_related("certificate").first()
    if previous:
        if previous.certificate.revoked_at:
            raise ServiceError(
                "certificate_revoked",
                "This certificate has been withdrawn. Contact the administrator.",
                status=409,
            )
        return previous.certificate
    payload = content_outline(access.source_course, access.revision, refresh=True)
    result = report(access, payload=payload)
    if not result["certificate_eligible"]:
        raise ServiceError("certificate_not_ready", " ".join(result["certificate_reasons"]), status=409)
    # Lock only the owned learner row. Joining authored course rows into FOR
    # UPDATE would invoke their staff-only write policy; schema-qualified model
    # names also cannot be used by PostgreSQL's FOR UPDATE OF clause.
    Enrollment.objects.select_for_update().get(pk=access.enrollment_id)
    enrollment = Enrollment.objects.select_related("course", "user").get(pk=access.enrollment_id)
    from .lms_sale_access import dynamic

    if not dynamic(access):
        _check_access(enrollment)
    else:
        access_for(user, access.pk, lock=True)
    if enrollment.status not in (
        {"active", "completed", "expired"} if dynamic(access) else {"active", "completed"}
    ):
        raise ServiceError("no_access", "This course enrolment is no longer active.", status=403)
    if Certificate.objects.filter(enrollment=enrollment).exists():
        raise ServiceError(
            "certificate_review", "An existing course award needs administrator review.", status=409
        )
    certificate = complete_course(enrollment)
    # IDs, achievement counts and time provenance are sufficient permanent proof;
    # neither the curriculum nor learner responses are duplicated in this record.
    snapshot = {key: str(value) if isinstance(value, Decimal) else value for key, value in result.items()}
    snapshot.update(
        policy="source-required-activities-v1:all-required",
        source_course_id=str(access.source_course_id),
        revision_id=str(access.revision_id),
        source_revision=payload.get("source_revision"),
        required_component_ids=sorted(required_ids(payload)),
        requirements_fingerprint=hashlib.sha256(
            json.dumps(
                sorted(
                    (row["id"], row.get("source_revision"), str(hours(row.get("expected_otjh"))))
                    for row in payload["components"]
                )
            ).encode()
        ).hexdigest(),
        issued_at=timezone.now().isoformat(),
    )
    LmsAchievement.objects.create(
        access=access,
        certificate=certificate,
        user_id=access.user_id,
        org_id=access.org_id,
        snapshot=snapshot,
    )
    return certificate
