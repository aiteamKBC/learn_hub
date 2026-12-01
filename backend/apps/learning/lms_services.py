"""Rights, progress and attempts are local transactions, never LMS mutations."""

import hashlib
import time
from copy import deepcopy
from datetime import datetime, timedelta
from decimal import Decimal
from urllib.parse import urlsplit
from uuid import uuid4

from django.core.cache import cache
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from apps.catalog.lms_models import LmsCourse
from core import html
from core.errors import ServiceError
from core.lms_content import playback_policy, quiz_images_supported

from .lms_grading import NATIVE_ENGINE, _grade_question, _scrub_answer_key, quiz_submission_error
from .lms_models import LmsAccess, LmsAttempt, LmsProgress


def access_for(user, access_id, *, lock=False, cached=None, light=False):
    query = LmsAccess.objects.select_related("source_course", "revision", "enrollment__user")
    if lock:
        query = LmsAccess.objects.select_for_update()
    elif light:
        query = query.defer("revision__payload", "source_course__source_metadata")
    access = (
        cached
        if cached is not None and cached.pk == access_id and cached.user_id == user.pk
        else get_object_or_404(query, pk=access_id, user=user)
    )
    if access.status != "active" or (access.access_expires_at and access.access_expires_at <= timezone.now()):
        raise ServiceError("no_access", "Your access to this material has ended.", status=403)
    if access.enrollment_id:
        from .services import _check_access

        _check_access(access.enrollment)
        if access.enrollment.user_id != access.user_id or access.enrollment.org_id != access.org_id:
            raise ServiceError("no_access", "The enrolment does not match this access.", status=403)
    if access.revision.source_course_id != access.source_course_id:
        raise ServiceError(
            "invalid_binding", "This content version does not belong to the course.", status=409
        )
    return access


@transaction.atomic
def grant(*, user, source_course, grant_key, org_id=None, enrollment=None):
    course = LmsCourse.objects.select_for_update().get(pk=source_course.pk)
    if course.course_id and course.course.owner_org_id and course.course.owner_org_id != org_id:
        raise ServiceError(
            "company_enrolment_required", "Assign this material through its company's enrolment.", status=409
        )
    revision = course.published_revision
    if (
        not revision
        or not revision.supported
        or revision.source_course_id != course.pk
        or course.archived_at
        or not course.source_present
        or course.delivery_kind != "recorded"
    ):
        raise ServiceError("not_ready", "This material has not been approved for learning.", status=409)
    if enrollment and (
        enrollment.user_id != user.pk
        or enrollment.org_id != org_id
        or enrollment.course_id != course.course_id
    ):
        raise ServiceError(
            "invalid_binding", "The enrolment belongs to a different learner or course.", status=409
        )
    previous = LmsAccess.objects.filter(grant_key=grant_key).first()
    if previous:
        if (previous.user_id, previous.org_id, previous.source_course_id) != (user.pk, org_id, course.pk):
            raise ServiceError("idempotency_conflict", "This grant key was already used.", status=409)
        return previous
    current = LmsAccess.objects.filter(
        user=user, org_id=org_id, source_course=course, status="active"
    ).first()
    if current:
        return current
    return LmsAccess.objects.create(
        user=user,
        org_id=org_id,
        source_course=course,
        revision=revision,
        enrollment=enrollment,
        grant_key=grant_key,
        granted_at=timezone.now(),
        access_expires_at=enrollment.access_expires_at if enrollment else None,
    )


@transaction.atomic
def revoke(access):
    LmsAccess.objects.filter(pk=access.pk, status="active").update(
        status="revoked", revoked_at=timezone.now()
    )


def bind_enrollment(enrollment):
    if enrollment.status not in {"active", "completed"}:
        return None
    # Staged/lecture purchases need an explicit component mapping. A partial
    # purchase must never turn into a whole mirrored curriculum right.
    if enrollment.source not in {"purchase", "free", "organization", "admin_grant"}:
        return None
    candidates = list(
        LmsCourse.objects.filter(
            course_id=enrollment.course_id,
            published_revision__supported=True,
            archived_at__isnull=True,
            is_public=True,
            source_present=True,
            delivery_kind="recorded",
        )[:2]
    )
    if not candidates:
        return None
    if len(candidates) > 1:
        raise ServiceError(
            "delivery_required", "Choose the delivery group before granting learning access.", status=409
        )
    return grant(
        user=enrollment.user,
        org_id=enrollment.org_id,
        source_course=candidates[0],
        enrollment=enrollment,
        grant_key="enrollment:" + str(enrollment.pk),
    )


def component_for(access, component_id):
    item = next((c for c in access.revision.payload["components"] if c["id"] == component_id), None)
    if not item:
        raise ServiceError("not_found", "This activity is not part of your content version.", status=404)
    return item


def authorised_media(user, access, component_id, asset):
    """Reuse a scoped file grant only after rechecking the learner's local right."""
    from apps.catalog.lms_source import ApprenticeSource, SourceConfig, SourceError

    access_for(user, access.pk, light=True)
    uri = asset["uri"]
    parts = urlsplit(uri)
    if parts.scheme == "https" and parts.hostname in {"youtube.com", "www.youtube.com", "youtu.be"}:
        # Public video identity is already pinned in the approved snapshot.
        # Its playback does not need a fresh LMS request or an LMS learner account.
        result = {
            "url": uri,
            "kind": asset["kind"],
            "expires_at": (timezone.now() + timedelta(minutes=5)).isoformat(),
        }
    else:
        key = (
            "lms-media:"
            + hashlib.sha256(
                f"{access.source_course.connection_id}:{access.revision_id}:{component_id}:{asset['id']}".encode()
            ).hexdigest()
        )
        result = cache.get(key)
        if result is None:
            lock = key + ":lock"
            lease = uuid4().hex
            if not cache.add(lock, lease, timeout=90):
                # Concurrent learners can share the same file capability. They
                # retain separate authorisation and never share progress data.
                for _ in range(50):
                    time.sleep(0.1)
                    result = cache.get(key)
                    if result is not None:
                        break
                if result is None:
                    raise SourceError("media_grant_in_progress")
            else:
                try:
                    with ApprenticeSource(SourceConfig.from_env()) as source:
                        data = source.media(access.source_course.external_id, component_id, asset["id"])
                    result = {field: data[field] for field in ("url", "kind", "expires_at")}
                    try:
                        ttl = (
                            datetime.fromisoformat(result["expires_at"]) - timezone.now()
                        ).total_seconds() - 30
                    except (TypeError, ValueError):
                        raise SourceError("invalid_media_contract") from None
                    if ttl <= 0:
                        raise SourceError("expired_media_grant")
                    cache.set(key, result, timeout=min(240, int(ttl)))
                finally:
                    if cache.get(lock) == lease:
                        cache.delete(lock)
    access_for(user, access.pk, light=True)
    return result


def player(access):
    payload = access.revision.payload
    progress = {
        p.component_id: p for p in LmsProgress.objects.filter(access=access, revision=access.revision)
    }
    weeks = []
    for week in payload["weeks"]:
        children = []
        for component in payload["components"]:
            if component["week_id"] != week["id"]:
                continue
            p = progress.get(component["id"])
            children.append(
                {
                    "id": component["id"],
                    "title": html.plain(component["title"]),
                    "kind": component["type"],
                    "completed": bool(p and p.completed_at),
                }
            )
        weeks.append(
            {
                "id": week["id"],
                "title": html.plain(week["title"]),
                "position": week["display_order"],
                "components": children,
            }
        )
    return {
        "id": access.pk,
        "title": access.source_course.title or access.source_course.source_title,
        "version_id": access.revision_id,
        "source_course_id": access.source_course_id,
        "weeks": weeks,
    }


def component_content(access, component_id):
    component = component_for(access, component_id)
    progress = LmsProgress.objects.filter(
        access=access, revision=access.revision, component_id=component_id
    ).first()
    return {
        "id": component["id"],
        "title": html.plain(component["title"]),
        "kind": component["type"],
        "body": activity_body(component),
        "assets": [{"id": a["id"], "kind": a["kind"]} for a in component.get("assets", [])],
        "position_sec": progress.position_sec if progress else 0,
        "completed": bool(progress and progress.completed_at),
        "response": progress.response if progress else "",
    }


def activity_body(component):
    values = component["settings"]
    fields = (
        "shortDescription",
        "readingContent",
        "lessonContent",
        "learningBrief",
        "postWatchTask",
        "transcript",
        "speakerNotes",
        "listeningFocus",
        "reflectionPrompt",
        "assignmentBrief",
        "submissionInstructions",
    )
    bodies = [html.clean(component.get("description") or "")]
    bodies += [
        html.clean(values[key]) for key in fields if isinstance(values.get(key), str) and values[key].strip()
    ]
    normalised = [" ".join(html.plain(body, limit=100_000).split()).casefold() or body for body in bodies]
    kept = []
    for index, body in enumerate(bodies):
        text = normalised[index]
        if not body or any(
            text in other and (len(text) < len(other) or previous < index)
            for previous, other in enumerate(normalised)
            if previous != index
        ):
            continue
        kept.append("<div>" + body + "</div>")
    return "\n".join(kept)


@transaction.atomic
def save_progress(*, user, access_id, component_id, position_sec=None, complete=False, response=None):
    access = access_for(user, access_id, lock=True)
    component = component_for(access, component_id)
    if complete and component["type"] in {"quiz", "assignment", "live_session", "recording_placeholder"}:
        raise ServiceError(
            "completion_requires_evidence",
            "This activity must be completed through its assessment or attendance workflow.",
            status=409,
        )
    if position_sec is not None and (
        not isinstance(position_sec, int)
        or isinstance(position_sec, bool)
        or not 0 <= position_sec <= 7 * 24 * 3600
    ):
        raise ServiceError("invalid_position", "The playback position is invalid.")
    p, _ = LmsProgress.objects.get_or_create(
        access=access,
        revision=access.revision,
        component_id=component_id,
        defaults={"user": user, "org_id": access.org_id},
    )
    position_sec = p.position_sec if position_sec is None else position_sec
    now = timezone.now()
    if component["type"] in {"video", "podcast"}:
        policy = playback_policy(component["settings"])
        if policy is None:
            if complete:
                raise ServiceError(
                    "completion_policy_review", "The playback completion policy needs review.", status=409
                )
        elif policy[1] == 0:
            pass
        elif p.last_heartbeat_at:
            duration, threshold = policy
            elapsed = max(0, min(30, (now - p.last_heartbeat_at).total_seconds()))
            advance = position_sec - p.position_sec
            if 0 < advance <= elapsed + 2:
                end = min(position_sec, duration)
                earned = min(advance, elapsed)
                intervals = [*p.watched_intervals, [max(0, end - earned), end]]
                merged = []
                for start, end in sorted(intervals):
                    if end <= start:
                        continue
                    if merged and start <= merged[-1][1]:
                        merged[-1][1] = max(merged[-1][1], end)
                    else:
                        merged.append([start, end])
                if len(merged) > 5000:
                    raise ServiceError("coverage_limit", "Too many disconnected playback ranges.", status=409)
                p.watched_intervals = merged
            if (
                complete
                and sum(end - start for start, end in p.watched_intervals) < duration * threshold / 100
            ):
                raise ServiceError(
                    "watch_required",
                    "Watch the required portion before completing this activity.",
                    status=409,
                )
        elif complete:
            raise ServiceError(
                "watch_required", "Watch the required portion before completing this activity.", status=409
            )
        p.last_heartbeat_at = now
    p.position_sec = position_sec
    if response is not None:
        p.response = html.plain(response[:20000], limit=20000)
    if complete and not p.completed_at:
        if component.get("reflection_required") and not p.response.strip():
            raise ServiceError(
                "reflection_required", "Enter your reflection before completing this activity."
            )
        p.completed_at = timezone.now()
    p.save(
        update_fields=[
            "position_sec",
            "response",
            "completed_at",
            "watched_intervals",
            "last_heartbeat_at",
            "updated_at",
        ]
    )
    return p


def _quiz(access, component):
    reference = str(component["settings"].get("linkedQuizId"))
    quiz = next((q for q in access.revision.payload["quizzes"] if str(q["id"]) == reference), None)
    if not quiz or quiz.get("engine") != NATIVE_ENGINE:
        raise ServiceError("unsupported_quiz", "This quiz needs a supported grading definition.", status=409)
    error = quiz_submission_error(quiz, {})
    if error:
        raise ServiceError("invalid_quiz", "The quiz answer key needs review.", status=409)
    if not quiz_images_supported(_scrub_answer_key(quiz)["questions"]):
        raise ServiceError(
            "quiz_media_unavailable", "The quiz images need an authorised reading link.", status=409
        )
    return quiz


def safe_quiz(attempt):
    result = _scrub_answer_key(attempt.question_snapshot)
    if not quiz_images_supported(result["questions"]):
        raise ServiceError(
            "quiz_media_unavailable", "The quiz images need an authorised reading link.", status=409
        )
    for question in result["questions"]:
        question.pop("explanation", None)
    # A compact explicit envelope excludes server policy and answer snapshots.
    return {
        "id": attempt.pk,
        "status": attempt.status,
        "attempt_no": attempt.attempt_no,
        "started_at": attempt.started_at,
        "questions": result["questions"],
        "duration_seconds": _duration(attempt.question_snapshot),
    }


def _duration(quiz):
    value = int(quiz.get("duration") or 0)
    return (
        value * 60
        if quiz.get("time_unit") == "minutes"
        else value * 3600
        if quiz.get("time_unit") == "hours"
        else value
    )


def _expire_attempt(attempt):
    duration = _duration(attempt.question_snapshot)
    if (
        attempt.status == "in_progress"
        and duration
        and timezone.now() > attempt.started_at + timedelta(seconds=duration + 30)
    ):
        attempt.status = "graded"
        attempt.submitted_at = timezone.now()
        attempt.result = {
            "earned": "0",
            "possible": str(sum(float(q.get("points") or 0) for q in attempt.question_snapshot["questions"])),
            "grade_pct": 0.0,
            "passed": False,
            "timed_out": True,
        }
        attempt.save(update_fields=["status", "submitted_at", "result", "updated_at"])
        return True
    return False


def start_attempt(*, user, access_id, component_id):
    result = _start_attempt(user=user, access_id=access_id, component_id=component_id)
    if isinstance(result, ServiceError):
        # Save a timed-out result before refusing a retake. Raising inside the
        # transaction would roll that result back when the attempt limit is hit.
        raise result
    return result


@transaction.atomic
def _start_attempt(*, user, access_id, component_id):
    access = access_for(user, access_id, lock=True)
    component = component_for(access, component_id)
    if component["type"] != "quiz":
        raise ServiceError("not_quiz", "This activity is not a quiz.")
    quiz = _quiz(access, component)
    current = LmsAttempt.objects.filter(
        access=access, component_id=component_id, status="in_progress"
    ).first()
    if current:
        if not _expire_attempt(current):
            return current
    history = LmsAttempt.objects.filter(access=access, component_id=component_id)
    if not quiz.get("retake_after_pass") and history.filter(status="graded", result__passed=True).exists():
        return ServiceError("already_passed", "You have already passed this quiz.", status=409)
    count = history.count()
    if quiz.get("limit_attempts"):
        allowed = component["settings"].get("attemptsAllowed")
        if not isinstance(allowed, int) or allowed < 1:
            return ServiceError(
                "attempt_policy_unavailable", "The source attempt limit needs review.", status=409
            )
        if count >= allowed:
            return ServiceError("attempt_limit", "You have used the available attempts.", status=409)
    snapshot = deepcopy(quiz)
    return LmsAttempt.objects.create(
        user=user,
        org_id=access.org_id,
        access=access,
        revision=access.revision,
        component_id=component_id,
        attempt_no=count + 1,
        question_snapshot=snapshot,
        started_at=timezone.now(),
    )


@transaction.atomic
def submit_attempt(*, user, access_id, attempt_id, answers):
    access = access_for(user, access_id, lock=True)
    attempt = get_object_or_404(
        LmsAttempt.objects.select_for_update(), pk=attempt_id, access=access, user=user
    )
    if attempt.status == "graded":
        return attempt
    if attempt.revision_id != access.revision_id:
        raise ServiceError("version_mismatch", "This attempt belongs to another content version.", status=409)
    quiz = attempt.question_snapshot
    if quiz.get("engine") != NATIVE_ENGINE:
        raise ServiceError("unsupported_quiz", "The grading engine is unavailable.", status=409)
    error = quiz_submission_error(quiz, answers)
    if error:
        raise ServiceError("invalid_answers", "The selected answers do not match this quiz.")
    if _expire_attempt(attempt):
        return attempt
    questions = [_grade_question(q, answers.get(str(q["id"]))) for q in quiz["questions"]]
    earned = sum(Decimal(str(q["earned"])) for q in questions)
    possible = sum(Decimal(str(q["possible"])) for q in questions)
    # Native endpoint sums floats and rounds the percentage to one decimal.
    native_earned = sum(float(q["earned"]) for q in questions)
    native_possible = sum(float(q["possible"]) for q in questions)
    percentage = round(native_earned / native_possible * 100, 1) if native_possible else 0.0
    passed = percentage >= float(quiz.get("passing_grade") or 0)
    attempt.answers = answers
    attempt.result = {
        "earned": str(earned),
        "possible": str(possible),
        "grade_pct": percentage,
        "passed": passed,
        "questions": questions,
    }
    attempt.status = "graded"
    attempt.submitted_at = timezone.now()
    attempt.save(update_fields=["answers", "result", "status", "submitted_at", "updated_at"])
    if passed:
        LmsProgress.objects.get_or_create(
            access=access,
            revision=attempt.revision,
            component_id=attempt.component_id,
            defaults={"user": user, "org_id": access.org_id, "completed_at": timezone.now()},
        )
        LmsProgress.objects.filter(
            access=access,
            revision=attempt.revision,
            component_id=attempt.component_id,
            completed_at__isnull=True,
        ).update(completed_at=timezone.now())
    return attempt


def attempt_result(attempt):
    result = {
        k: attempt.result[k]
        for k in ("earned", "possible", "grade_pct", "passed", "timed_out")
        if k in attempt.result
    }
    if attempt.status == "graded" and attempt.question_snapshot.get("show_correct_answer"):
        result["questions"] = attempt.result.get("questions", [])
    return {"id": attempt.pk, "status": attempt.status, "attempt_no": attempt.attempt_no, "result": result}
