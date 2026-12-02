"""Owned local monthly work and marking. The LMS supplies definitions only."""

import hashlib
import json
import re
from copy import deepcopy
from datetime import date
from uuid import UUID
from zoneinfo import ZoneInfo

from django.core import signing
from django.db import connection, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from apps.catalog.lms_live import is_live
from core import html
from core.errors import ServiceError

from .lms_markup import source_html
from .lms_models import LmsProgress
from .lms_services import access_for, component_for, refresh_enrollment_progress
from .lms_work_models import LmsCoachingBooking, LmsSubmission, LmsWorkFile, LmsWorkRevision
from .lms_work_rules import engine, evaluate
from .lms_work_rules.assignment_hours import daily_limit_error, daily_totals
from .lms_work_rules.monthly_assignment import coaching_booking_windows, presentation_fingerprint
from .lms_work_schemas import LmsWorkAnswers

TERMINAL = {"submitted", "accepted", "partial"}


def work_component(access, component_id, *, refresh=False):
    if not is_live(access.revision):
        raise ServiceError(
            "work_unavailable", "This historical material has no current assignment reference.", status=409
        )
    component = component_for(access, component_id, refresh=refresh)
    if component["type"] != "assignment":
        raise ServiceError("not_assignment", "This activity is not a monthly assignment.", status=404)
    policy = component.get("work_requirements") or {}
    if policy.get("engine") != engine():
        raise ServiceError(
            "work_policy_changed",
            "The LMS assignment rules need a compatibility review. Your saved work is safe.",
            status=409,
        )
    return component


def lock_learner(user_id):
    # Like the source, all dated assignment writers lock the learner first.
    number = int.from_bytes(
        hashlib.sha256(("lms-work:" + str(user_id)).encode()).digest()[:8], "big", signed=True
    )
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [number])


def plain_payload(value):
    if isinstance(value, str):
        value = re.sub(
            r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", value.encode("utf-8", errors="replace").decode("utf-8")
        )
        return html.plain(value, len(value))
    if isinstance(value, list):
        return [plain_payload(item) for item in value]
    if isinstance(value, dict):
        return {key: plain_payload(item) for key, item in value.items()}
    return value


def owned_payload(answers, access, component_id, topic_id):
    # Incoming identity, quality/completion flags and source prompts are forbidden
    # by the typed schema. Insert this project's verified identity afterwards.
    data = plain_payload(LmsWorkAnswers.model_validate(answers).model_dump())
    if len(json.dumps(data).encode()) > 3 * 1024 * 1024:
        raise ServiceError("work_too_large", "Split this submission into smaller slides and evidence items.")
    data.update(
        learnerKind="commercial",
        learnerId=str(access.user_id.int),
        activityId=component_id,
        activityType="assignment",
        assignmentTopicId=topic_id,
    )
    return data


def source_context(component, topic):
    return {
        "source_revision": component["source_revision"],
        "engine": engine(),
        "title": html.plain(component.get("title") or ""),
        "topic_id": topic["id"],
        "topic_name": html.plain(topic.get("name") or ""),
        "question": html.plain(topic.get("question") or "", 100000),
        "instructions": html.plain(topic.get("instructions") or "", 100000),
        "expected_hours": (component.get("work_requirements") or {}).get("expected_otjh") or 0,
    }


def files_for(access, component_id):
    return LmsWorkFile.objects.filter(access=access, component_id=component_id).order_by("id")


def claimed_hours(user_id, *, exclude=None):
    totals = {}
    rows = LmsSubmission.objects.filter(user_id=user_id)
    if exclude:
        rows = rows.exclude(pk=exclude)
    for payload in rows.values_list("payload", flat=True).iterator(chunk_size=100):
        for day, hours in daily_totals((payload.get("monthlyAssignment") or {}).get("timeEntries")).items():
            totals[day] = totals.get(day, 0) + hours
    return totals


def quality(access, component, payload, *, exclude=None):
    files = {
        str(row.pk): {"filename": row.filename, "purpose": row.purpose, "size_bytes": row.size_bytes}
        for row in files_for(access, component["id"]).filter(status="ready")
    }
    monthly = payload.get("monthlyAssignment") or {}
    booked = False
    try:
        key = UUID(monthly.get("meetingKey") or "")
    except (ValueError, TypeError, AttributeError):
        key = None
    if key:
        booking = (
            LmsCoachingBooking.objects.filter(
                pk=key, access=access, status__in=["confirmed", "completed"], slot__cancelled_at__isnull=True
            )
            .select_related("slot")
            .first()
        )
        if booking:
            day = booking.slot.starts_at.astimezone(ZoneInfo("Europe/London")).date()
            booked = any(
                first <= day <= last for first, last in coaching_booking_windows(monthly.get("month"))
            )
    today = date.fromisoformat(component["work_requirements"]["calendar"]["today"])
    return evaluate(
        payload,
        files=files,
        meeting_booked=booked,
        allowed_ksbs={item["code"] for item in component["work_requirements"]["ksbs"]},
        claimed_hours=claimed_hours(access.user_id, exclude=exclude),
        today=today,
    )


def document_out(row, *, topic_id, component=None):
    answers = {key: row.payload[key] for key in LmsWorkAnswers.model_fields if row and key in row.payload}
    return {
        "id": row.pk if row else None,
        "topic_id": topic_id,
        "version": row.version if row else 0,
        "status": row.status if row else "draft",
        "answers": LmsWorkAnswers.model_validate(answers).model_dump(),
        "checks": row.checks if row else [],
        "feedback": row.feedback if row else "",
        "submitted_at": row.submitted_at if row else None,
        "reviewed_at": row.reviewed_at if row else None,
        "source_changed": bool(
            row and component and row.source_context.get("source_revision") != component["source_revision"]
        ),
        "history": [
            {
                "version": item.version,
                "status": item.status,
                "feedback": item.feedback,
                "changed_at": item.created_at,
            }
            for item in row.revisions.order_by("-version")[:50]
        ]
        if row
        else [],
    }


def page(*, user, access_id, component_id):
    access = access_for(user, access_id)
    component = work_component(access, component_id)
    policy = component["work_requirements"]
    documents = list(
        LmsSubmission.objects.filter(access=access, component_id=component_id).prefetch_related("revisions")
    )
    by_topic = {row.topic_id: row for row in documents}
    topic_ids = list(dict.fromkeys([topic["id"] for topic in policy["topics"]] + list(by_topic)))
    assets = component.get("assets", [])
    from urllib.parse import quote

    def safe(value):
        return source_html(
            value,
            assets,
            lambda identity: (
                f"/api/v1/learning/lms/{access.pk}/components/{quote(component_id, safe='')}/images/{identity}"
            ),
        )

    return {
        "source_revision": component["source_revision"],
        "engine": engine(),
        "title": html.plain(component["title"]),
        "expected_hours": float(policy.get("expected_otjh") or 0),
        "topics": [
            {
                **topic,
                "name": html.plain(topic["name"]),
                "question": safe(topic["question"]),
                "instructions": safe(topic["instructions"]),
            }
            for topic in policy["topics"]
        ],
        "ksbs": [
            {key: html.plain(item.get(key) or "") for key in ("code", "title", "description")}
            for item in policy["ksbs"]
        ],
        "calendar": policy["calendar"],
        "files": list(files_for(access, component_id)),
        "documents": [
            document_out(by_topic.get(topic), topic_id=topic, component=component) for topic in topic_ids
        ],
    }


def record_revision(row, by):
    LmsWorkRevision.objects.create(
        submission=row,
        user_id=row.user_id,
        org_id=row.org_id,
        version=row.version,
        status=row.status,
        payload=deepcopy(row.payload),
        checks=deepcopy(row.checks),
        source_context=deepcopy(row.source_context),
        feedback=row.feedback,
        changed_by=by,
    )


def save(*, user, access_id, component_id, topic_id, expected_version, source_revision, answers):
    access = access_for(user, access_id)
    component = work_component(access, component_id)
    if component["source_revision"] != source_revision:
        raise ServiceError(
            "assignment_changed",
            "The source instructions changed. Review them before saving this draft.",
            status=409,
        )
    with transaction.atomic():
        lock_learner(user.pk)
        access = access_for(user, access_id, lock=True)
        rows = LmsSubmission.objects.select_for_update().filter(access=access, component_id=component_id)
        row = rows.filter(topic_id=topic_id).first()
        topic = next(
            (item for item in component["work_requirements"]["topics"] if item["id"] == topic_id), None
        )
        if not topic and not row:
            raise ServiceError("topic_unavailable", "This assignment topic is unavailable.", status=404)
        if (row.version if row else 0) != expected_version:
            raise ServiceError(
                "work_changed", "This draft changed in another window. Reload your saved work.", status=409
            )
        if row and row.status in TERMINAL:
            raise ServiceError(
                "work_submitted",
                "Submitted work cannot be overwritten. Open the saved submission.",
                status=409,
            )
        if rows.exclude(topic_id=topic_id).filter(status__in=["draft", "returned"]).exists():
            raise ServiceError(
                "unfinished_topic",
                "Resume and submit your current topic before starting another.",
                status=409,
            )
        payload = owned_payload(answers, access, component_id, topic_id)
        error = daily_limit_error(
            payload["monthlyAssignment"]["timeEntries"],
            claimed_hours(user.pk, exclude=row.pk if row else None),
        )
        if error:
            raise ServiceError("daily_hours_limit", error, status=409)
        if row is None:
            row = LmsSubmission(
                access=access,
                user=user,
                org_id=access.org_id,
                component_id=component_id,
                topic_id=topic_id,
                version=0,
            )
        row.payload = payload
        if topic:
            row.source_context = source_context(component, topic)
        row.checks = quality(access, component, payload, exclude=None if row._state.adding else row.pk)
        row.status = "draft"
        row.version += 1
        row.save()
        record_revision(row, user)
        return document_out(row, topic_id=topic_id, component=component)


def submit(*, user, access_id, component_id, topic_id, expected_version):
    access = access_for(user, access_id)
    component = work_component(access, component_id, refresh=True)
    with transaction.atomic():
        lock_learner(user.pk)
        access = access_for(user, access_id, lock=True)
        row = get_object_or_404(
            LmsSubmission.objects.select_for_update(),
            access=access,
            component_id=component_id,
            topic_id=topic_id,
        )
        if row.version != expected_version or row.status in TERMINAL:
            raise ServiceError("work_changed", "This submission changed. Reload the saved work.", status=409)
        if row.source_context.get("source_revision") != component["source_revision"]:
            raise ServiceError(
                "assignment_changed",
                "Review the current source instructions and save your draft before submitting.",
                status=409,
            )
        checks = quality(access, component, row.payload, exclude=row.pk)
        if not all(check["passed"] for check in checks):
            raise ServiceError(
                "work_incomplete",
                "Complete the remaining monthly assignment requirements. Your draft is saved.",
                status=409,
                details={"checks": checks},
            )
        row.checks = checks
        row.status = "submitted"
        row.version += 1
        row.submitted_at = timezone.now()
        row.reviewed_at = row.reviewed_by = None
        row.feedback = ""
        row.save()
        record_revision(row, user)
        return document_out(row, topic_id=topic_id, component=component)


def presentation(*, user, access_id, component_id, topic_id, expected_version):
    from .lms_work_deck import build_deck

    access = access_for(user, access_id)
    row = get_object_or_404(LmsSubmission, access=access, component_id=component_id, topic_id=topic_id)
    if row.version != expected_version:
        raise ServiceError(
            "work_changed", "Save your current answers before exporting the presentation.", status=409
        )
    try:
        content = build_deck(row.payload["monthlyAssignment"]["slides"])
    except ValueError as exc:
        raise ServiceError("invalid_presentation", str(exc)) from None
    token = signing.dumps(presentation_fingerprint(row.payload), salt="monthly-assignment-pptx")
    return content, token


@transaction.atomic
def review(*, by, submission_id, expected_version, decision, feedback):
    if not by.is_active or not by.is_staff:
        raise ServiceError(
            "forbidden", "Only a platform tutor or administrator can review this work.", status=403
        )
    row = get_object_or_404(
        LmsSubmission.objects.select_for_update().select_related("access__revision", "access__source_course"),
        pk=submission_id,
    )
    if row.user_id == by.pk:
        raise ServiceError("self_review", "Ask another reviewer to assess your own work.", status=403)
    if decision not in {"accepted", "returned", "partial"}:
        raise ServiceError("invalid_decision", "Choose a valid review decision.")
    feedback = html.plain(feedback, 20000).strip()
    if len(feedback) < 8:
        raise ServiceError("feedback_required", "Add feedback before recording the review.")
    if row.status != "submitted" or row.version != expected_version:
        raise ServiceError(
            "work_changed", "This work has already changed or been reviewed. Reload it.", status=409
        )
    if decision in {"accepted", "partial"} and (
        not row.checks or not all(check.get("passed") is True for check in row.checks)
    ):
        raise ServiceError(
            "work_incomplete", "This submission has not passed its required checks.", status=409
        )
    row.status = decision
    row.feedback = feedback
    row.reviewed_by = by
    row.reviewed_at = timezone.now()
    row.version += 1
    row.save()
    record_revision(row, by)
    # The source current_learning/home_progress count accepted and partial
    # decisions as reviewed work. This awards no official KSB/OTJ credit.
    if row.source_context.get("workflow") == "reflection":
        if decision == "accepted":
            from .lms_completion import complete_reviewed

            try:
                complete_reviewed(row.access, component_for(row.access, row.component_id))
            except ServiceError:
                # A source outage cannot undo an already saved tutor decision.
                pass
    elif decision in {"accepted", "partial"}:
        progress, _ = LmsProgress.objects.get_or_create(
            access=row.access,
            revision=row.access.revision,
            component_id=row.component_id,
            defaults={"user_id": row.user_id, "org_id": row.org_id},
        )
        progress.completed_at = progress.completed_at or timezone.now()
        progress.save(update_fields=["completed_at", "updated_at"])
        refresh_enrollment_progress(row.access, touch_access=False)
    return row
