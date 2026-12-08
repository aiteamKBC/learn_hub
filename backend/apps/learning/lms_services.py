"""Rights, progress and attempts are local transactions, never LMS mutations."""

import hashlib
import time
from collections import defaultdict
from copy import deepcopy
from datetime import datetime, timedelta
from decimal import Decimal
from urllib.parse import quote, urlsplit, urlunsplit
from uuid import uuid4

from django.core.cache import cache
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from apps.catalog.lms_live import LiveSource, is_live, read_live
from apps.catalog.lms_models import LmsCourse
from apps.catalog.lms_source import SourceError
from core import html
from core.errors import ServiceError
from core.lms_content import playback_policy, public_quiz_image, quiz_images_supported

from .lms_grading import NATIVE_ENGINE, _grade_question, _scrub_answer_key, quiz_submission_error
from .lms_legacy_grading import LEGACY_ENGINE
from .lms_legacy_grading import grade_quiz as grade_legacy_quiz
from .lms_markup import source_html
from .lms_models import LmsAccess, LmsAttempt, LmsProgress


def access_for(user, access_id, *, lock=False, cached=None, light=False):
    query = LmsAccess.objects.select_related("source_course__connection", "revision", "enrollment__user")
    if lock:
        query = LmsAccess.objects.select_for_update()
    elif light:
        query = query.defer("revision__payload", "source_course__source_metadata")
    access = (
        cached
        if cached is not None and cached.pk == access_id and cached.user_id == user.pk
        else get_object_or_404(query, pk=access_id, user=user)
    )
    from .lms_sale_access import dynamic, selection

    partial = dynamic(access)
    if access.status != "active" or (
        not partial and access.access_expires_at and access.access_expires_at <= timezone.now()
    ):
        raise ServiceError("no_access", "Your access to this material has ended.", status=403)
    if access.enrollment_id:
        from .services import _check_access

        if not partial:
            _check_access(access.enrollment)
        elif access.enrollment.status in {"revoked", "superseded"}:
            raise ServiceError("no_access", "Your course enrolment is no longer active.", status=403)
        if access.enrollment.user_id != access.user_id or access.enrollment.org_id != access.org_id:
            raise ServiceError("no_access", "The enrolment does not match this access.", status=403)
        if access.org_id is None:
            from .lms_sale_access import hard_revoked

            if hard_revoked(access.user_id, access.enrollment.course_id):
                raise ServiceError(
                    "admin_revoked", "The course administrator has withdrawn this access.", status=403
                )
    if access.revision.source_course_id != access.source_course_id:
        raise ServiceError(
            "invalid_binding", "This content version does not belong to the course.", status=409
        )
    if is_live(access.revision) and not access.source_course.source_present:
        raise ServiceError(
            "source_unavailable", "This material is no longer available from the LMS.", status=409
        )
    if partial and selection(access, refresh=True) == set():
        raise ServiceError(
            "no_access",
            "No paid content is currently available. Check your payments or unlock a part of this course.",
            status=403,
        )
    return access


@transaction.atomic
def grant(*, user, source_course, grant_key, org_id=None, enrollment=None, purchase_item=None):
    course = LmsCourse.objects.select_for_update().get(pk=source_course.pk)
    paid = None
    if purchase_item is not None:
        from apps.commerce.models import OrderItem

        paid = (
            OrderItem.objects.select_related("order", "lms_source_revision")
            .filter(pk=purchase_item.pk)
            .first()
        )
        if (
            not paid
            or not enrollment
            or paid.user_id != user.pk
            or paid.order.user_id != user.pk
            or paid.org_id != org_id
            or paid.order.org_id != org_id
            or paid.course_id != enrollment.course_id
            or paid.lms_source_course_id != course.pk
            or paid.order.status != "paid"
            or paid.refunded_at
            or paid.lms_scope.get("approved") is not True
            or not paid.lms_source_revision_id
            or paid.lms_source_revision.source_course_id != course.pk
        ):
            raise ServiceError(
                "invalid_purchase_binding",
                "This purchase does not authorise the requested material.",
                status=409,
            )
    if not paid and course.course_id and course.course.owner_org_id and course.course.owner_org_id != org_id:
        raise ServiceError(
            "company_enrolment_required", "Assign this material through its company's enrolment.", status=409
        )
    revision = paid.lms_source_revision if paid else course.published_revision
    if (
        not revision
        or revision.source_course_id != course.pk
        or (
            not paid
            and (
                not revision.supported
                or course.archived_at
                or not course.source_present
                or (
                    course.delivery_kind != "recorded"
                    and not (
                        is_live(revision)
                        and course.delivery_kind in {"live", "mix"}
                        and course.mapping_info.get("delivery_scope")
                    )
                )
            )
        )
        or (paid and paid.lms_scope.get("delivery_kind") not in {"recorded", "live", "mix"})
    ):
        raise ServiceError("not_ready", "This material has not been approved for learning.", status=409)
    if enrollment and (
        enrollment.user_id != user.pk
        or enrollment.org_id != org_id
        or (not paid and enrollment.course_id != course.course_id)
    ):
        raise ServiceError(
            "invalid_binding", "The enrolment belongs to a different learner or course.", status=409
        )
    previous = LmsAccess.objects.filter(grant_key=grant_key).first()
    if previous:
        if (previous.user_id, previous.org_id, previous.source_course_id) != (user.pk, org_id, course.pk):
            raise ServiceError("idempotency_conflict", "This grant key was already used.", status=409)
        from .lms_sale_access import dynamic

        if not paid or not dynamic(previous):
            return previous
    current = LmsAccess.objects.filter(
        user=user, org_id=org_id, source_course=course, status="active"
    ).first()
    if current:
        from .lms_sale_access import attach, dynamic

        if paid and dynamic(current):
            return attach(
                enrollment=enrollment,
                receipt_kind="paid_order",
                receipt_id=paid.pk,
                scope={
                    "source_course_id": str(course.pk),
                    "source_revision_id": str(revision.pk),
                    "course_id": str(enrollment.course_id),
                    "delivery": deepcopy(paid.lms_scope),
                },
            )
        if enrollment and current.enrollment_id is None and enrollment.access_expires_at is None:
            current.enrollment = enrollment
            current.save(update_fields=["enrollment", "updated_at"])
        return current
    from .lms_delivery import scope_for

    return LmsAccess.objects.create(
        user=user,
        org_id=org_id,
        source_course=course,
        revision=revision,
        enrollment=enrollment,
        grant_key=grant_key,
        entitlement_scope=deepcopy(paid.lms_scope) if paid else scope_for(course),
        granted_at=timezone.now(),
        access_expires_at=enrollment.access_expires_at if enrollment else None,
    )


@transaction.atomic
def revoke(access):
    LmsAccess.objects.filter(pk=access.pk, status="active").update(
        status="revoked", revoked_at=timezone.now()
    )


def bind_enrollment(enrollment, *, purchase_item=None):
    # A verified full-course receipt can upgrade an existing partial enrolment,
    # including one whose older, independent access window has ended.
    if purchase_item is not None and purchase_item.lms_source_course_id:
        source = get_object_or_404(LmsCourse, pk=purchase_item.lms_source_course_id)
        return grant(
            user=enrollment.user,
            org_id=enrollment.org_id,
            source_course=source,
            enrollment=enrollment,
            grant_key="enrollment:" + str(enrollment.pk),
            purchase_item=purchase_item,
        )
    if enrollment.status not in {"active", "completed"}:
        return None
    # Staged/lecture purchases need an explicit component mapping. A partial
    # purchase must never turn into a whole mirrored curriculum right.
    if enrollment.source not in {"purchase", "free", "organization", "admin_grant", "subscription"}:
        return None
    if enrollment.source == "subscription":
        from .services import _check_access

        _check_access(enrollment)
    candidates = list(
        LmsCourse.objects.filter(
            course_id=enrollment.course_id,
            published_revision__supported=True,
            archived_at__isnull=True,
            is_public=True,
            source_present=True,
            delivery_kind__in=["recorded", "live", "mix"],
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


def content_outline(source_course, revision, *, refresh=False):
    from apps.catalog.lms_overrides import apply_outline

    if not is_live(revision):
        return revision.payload
    try:
        return apply_outline(source_course, read_live(source_course, refresh=refresh)["payload"])
    except SourceError as exc:
        raise ServiceError(
            exc.code,
            "The LMS content is temporarily unavailable. Your saved progress is preserved.",
            status=503,
        ) from None


def component_for(access, component_id, *, refresh=False):
    from .lms_sale_access import assert_component

    assert_component(access, component_id)
    from apps.catalog.lms_overrides import apply_component, frozen_component

    preview = getattr(access, "review_workspace", False)
    frozen = (
        frozen_component(access.source_course, component_id, draft=preview)
        if is_live(access.revision)
        else None
    )
    if frozen is not None:
        return _check_local_removal(access, frozen)
    if component_id.startswith("LOCAL-C-"):
        raise ServiceError("not_found", "This local activity is not published in your course.", status=404)
    if is_live(access.revision):
        try:
            return _check_local_removal(
                access,
                apply_component(
                    access.source_course,
                    read_live(access.source_course, component_id, refresh=refresh)["payload"],
                    draft=preview,
                ),
            )
        except SourceError as exc:
            raise ServiceError(
                exc.code,
                "This activity is temporarily unavailable from the LMS.",
                status=404 if exc.status == 404 else 503,
            ) from None
    item = next((c for c in access.revision.payload["components"] if c["id"] == component_id), None)
    if not item:
        raise ServiceError("not_found", "This activity is not part of your content version.", status=404)
    return item


def authorised_media(user, access, component_id, asset):
    """Reuse a scoped file grant only after rechecking the learner's local right."""
    from core.lms_content import incomplete_media_reference

    if incomplete_media_reference(asset["uri"]):
        raise ServiceError(
            "source_reference_incomplete",
            "The LMS file reference needs repair. Your saved work is preserved; please contact your tutor.",
            status=409,
        )
    from apps.catalog.lms_source import ApprenticeSource, SourceConfig, SourceError

    from .lms_sale_access import assert_component

    assert_component(access_for(user, access.pk, light=True), component_id, refresh=True)
    if asset.get("origin") == "local":
        from apps.catalog.lms_materials import grant

        current = component_for(access, component_id, refresh=True)
        attached = next(
            (a for a in current.get("assets", []) if a["id"] == asset["id"] and a.get("origin") == "local"),
            None,
        )
        if attached is None:
            raise ServiceError("not_found", "This file is no longer attached to the activity.", status=404)
        result = grant(access.source_course, component_id, attached)
        assert_component(access_for(user, access.pk, light=True), component_id, refresh=True)
        return result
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
            "lms-media:typed-files-v1:"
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
                    source_class = LiveSource if is_live(access.revision) else ApprenticeSource
                    from apps.catalog.lms_bunny import playback

                    data = playback(asset["uri"])
                    if data is None:
                        with source_class(SourceConfig.from_env()) as source:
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
    assert_component(access_for(user, access.pk, light=True), component_id, refresh=True)
    return result


def player(access, *, summary=False, refresh_progress=True):
    from .lms_achievement import hours
    from .lms_sale_access import selection

    payload = content_outline(access.source_course, access.revision)
    selected = selection(access)
    progress = {
        p.component_id: p for p in LmsProgress.objects.filter(access=access, revision=access.revision)
    }
    by_week = defaultdict(list)
    known_weeks = {week["id"] for week in payload["weeks"]}
    for component in payload["components"]:
        if component.get("local_hidden") or component["week_id"] not in known_weeks:
            continue
        try:
            _check_local_removal(access, component)
        except ServiceError:
            continue
        by_week[component["week_id"]].append(component)
    weeks = []
    for week in payload["weeks"]:
        children = []
        for component in by_week[week["id"]]:
            p = progress.get(component["id"])
            children.append(
                {
                    "id": component["id"],
                    "title": html.plain(component["title"]),
                    "kind": component["type"],
                    "completed": bool(
                        p and p.completed_at and (selected is None or component["id"] in selected)
                    ),
                    "locked": selected is not None and component["id"] not in selected,
                    "required": bool(hours(component.get("expected_otjh")))
                    if is_live(access.revision)
                    else None,
                }
            )
        weeks.append(
            {
                "id": week["id"],
                "title": html.plain(week["title"]),
                "position": week["display_order"],
                "components": children,
                "component_count": len(children),
                "completed_count": sum(c["completed"] for c in children),
            }
        )
    ordered = [item for week in weeks for item in week["components"]]
    ids = {item["id"] for item in ordered}
    saved = [p for key, p in progress.items() if key in ids and (selected is None or key in selected)]
    latest = max(saved, key=lambda p: p.updated_at, default=None)
    resume = (
        latest.component_id
        if latest and not latest.completed_at
        else next((c["id"] for c in ordered if not c["completed"] and not c["locked"]), None)
    )
    completed = sum(c["completed"] for c in ordered)
    if is_live(access.revision):
        from .lms_achievement import percentage as required_percentage
        from .lms_achievement import required_ids

        percentage = required_percentage(
            required_ids(payload),
            {key for key, p in progress.items() if p.completed_at and (selected is None or key in selected)},
        )
    else:
        percentage = round(completed * 100 / len(ordered), 2) if ordered else 0
    if refresh_progress:
        refresh_enrollment_progress(access, payload=payload, progress=progress)
    resume_week = next(
        (week["id"] for week in weeks if any(c["id"] == resume for c in week["components"])), None
    )
    if summary:
        weeks = [{**week, "components": []} for week in weeks]
    from apps.catalog.lms_course_setup import public_team

    return {
        "teaching_team": public_team(access.source_course),
        "id": access.pk,
        "title": access.source_course.title or access.source_course.source_title,
        "version_id": access.revision_id,
        "source_course_id": access.source_course_id,
        "course_slug": access.enrollment.course.slug if access.enrollment_id else None,
        "weeks": weeks,
        "resume_component_id": resume,
        "resume_week_id": resume_week,
        "completed_count": completed,
        "component_count": len(ordered),
        "progress_pct": percentage,
        "has_delivery": bool(access.source_course.source_metadata.get("session_count"))
        or any(c["type"] in {"live_session", "recording_placeholder"} for c in payload["components"]),
    }


def player_week(access, week_id, cursor=""):
    # Reuse the existing ownership, sold-selection and removal rules. Source
    # outlines are cached metadata, not activity bodies or media grants.
    state = player(access, refresh_progress=False)
    week = next((item for item in state["weeks"] if item["id"] == week_id), None)
    if week is None:
        raise ServiceError("week_missing", "This week is unavailable in your course.", status=404)
    items = week["components"]
    if cursor:
        position = next((i for i, item in enumerate(items) if item["id"] == cursor), None)
        if position is None:
            raise ServiceError("week_changed", "The week changed. Open it again.", status=409)
        items = items[position + 1 :]
    return {
        "week": {**week, "components": items[:100]},
        "next_cursor": items[99]["id"] if len(items) > 100 else None,
    }


def refresh_enrollment_progress(access, *, payload=None, progress=None, touch_access=True):
    if not access.enrollment_id:
        return
    if payload is None:
        try:
            payload = content_outline(access.source_course, access.revision)
        except ServiceError:
            # Grading and saving learner work must commit during source outages.
            # The next player read refreshes the catalogue card's projection.
            return
    if is_live(access.revision):
        from .lms_achievement import required_ids

        ids = required_ids(payload)
    else:
        ids = {c["id"] for c in payload["components"]}
    completed = (
        {key for key, p in progress.items() if p.completed_at}
        if progress is not None
        else set(
            LmsProgress.objects.filter(
                access=access, revision=access.revision, completed_at__isnull=False
            ).values_list("component_id", flat=True)
        )
    )
    from .lms_sale_access import selection

    selected = selection(access)
    if selected is not None:
        completed &= selected
    pct = Decimal(len(ids & completed) * 100) / len(ids) if ids else Decimal(0)
    from .models import Enrollment

    updates = {"progress_pct": pct.quantize(Decimal("0.01")), "updated_at": timezone.now()}
    if touch_access:
        updates["last_accessed_at"] = timezone.now()
    Enrollment.objects.filter(pk=access.enrollment_id).update(**updates)


def component_content(access, component_id):
    from .lms_reflection import required as reflection_required

    component = component_for(access, component_id)
    progress = LmsProgress.objects.filter(
        access=access, revision=access.revision, component_id=component_id
    ).first()
    return {
        "id": component["id"],
        "title": html.plain(component["title"]),
        "kind": component["type"],
        "body": activity_body(
            component,
            image_url=lambda asset_id: (
                f"/api/v1/learning/lms/{access.pk}/components/{quote(component_id, safe='')}/images/{asset_id}"
            ),
        ),
        "assets": [
            {"id": a["id"], "kind": a["kind"]}
            for a in component.get("assets", [])
            if a["kind"] != "image" or a.get("origin") == "local" and component["type"] != "quiz"
        ],
        "position_sec": progress.position_sec if progress else 0,
        "completed": bool(progress and progress.completed_at),
        "response": progress.response if progress else "",
        "reflection_work_required": is_live(access.revision) and reflection_required(component, access),
    }


def activity_body(component, *, image_url=None):
    if "local_body" in component:
        return source_html(component["local_body"], component.get("assets", []), image_url=image_url)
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
        "lessonMaterialsNotes",
        "learnerInstruction",
        "markingRubric",
    )
    assets = component.get("assets", [])
    bodies = [source_html(component.get("description") or "", assets, image_url)]
    bodies += [
        source_html(values[key], assets, image_url)
        for key in fields
        if isinstance(values.get(key), str) and values[key].strip()
    ]
    normalised = [
        " ".join(html.plain(body, limit=8 * 1024 * 1024).split()).casefold() or body for body in bodies
    ]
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
    from .lms_completion import reviewed
    from .lms_reflection import required as reflection_required

    has_reflection_work = is_live(access.revision) and reflection_required(component, access)
    if complete and has_reflection_work and not reviewed(access, component_id):
        raise ServiceError(
            "completion_requires_evidence",
            "Submit this activity's reflection for review before completing it.",
            status=409,
        )
    if (
        complete
        and not has_reflection_work
        and any(
            component.get(flag)
            for flag in (
                "workplace_evidence_required",
                "tutor_validation_required",
                "coach_validation_required",
            )
        )
    ):
        raise ServiceError(
            "completion_requires_evidence",
            "Submit this activity for review before it can be completed.",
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
        # A written reflection is a company (B2B) requirement; personal learners skip it.
        if (
            access.org_id is not None
            and component.get("reflection_required")
            and not has_reflection_work
            and not p.response.strip()
        ):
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
    if complete:
        refresh_enrollment_progress(access)
    return p


def _quiz(access, component):
    reference = str(component["settings"].get("linkedQuizId"))
    quiz = (
        component.get("quiz")
        if is_live(access.revision)
        else next((q for q in access.revision.payload["quizzes"] if str(q["id"]) == reference), None)
    )
    if not quiz or quiz.get("engine") not in {NATIVE_ENGINE, LEGACY_ENGINE}:
        raise ServiceError("unsupported_quiz", "This quiz needs a supported grading definition.", status=409)
    error = quiz_submission_error(quiz, {})
    if error:
        raise ServiceError("invalid_quiz", "The quiz answer key needs review.", status=409)
    if is_live(access.revision):
        quiz = deepcopy(quiz)
        quiz["image_assets"] = [a for a in component.get("assets", []) if a["kind"] == "image"]
        scoped_quiz_images(_scrub_answer_key(quiz), quiz["image_assets"])
    elif not quiz_images_supported(_scrub_answer_key(quiz)["questions"]):
        raise ServiceError(
            "quiz_media_unavailable", "The quiz images need an authorised reading link.", status=409
        )
    return quiz


def scoped_quiz_images(result, assets):
    known = {a["id"] for a in assets}
    for question in result["questions"]:
        for item in [question, *question["answers"]]:
            uri = item.get("imageUrl")
            if not uri:
                continue
            parts = urlsplit(uri)
            canonical = urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))
            identity = hashlib.sha256(("quiz-image\0" + canonical).encode()).hexdigest()[:24]
            if public_quiz_image(canonical):
                item["imageUrl"] = canonical
            elif (
                identity in known
                and parts.scheme in {"", "https"}
                and not parts.username
                and not parts.password
            ):
                item["imageUrl"] = ""
                item["imageAssetId"] = identity
            else:
                raise ServiceError(
                    "quiz_media_unavailable", "A quiz image is temporarily unavailable.", status=409
                )


def safe_quiz(attempt):
    result = _scrub_answer_key(attempt.question_snapshot)
    if is_live(attempt.revision):
        scoped_quiz_images(result, attempt.question_snapshot.get("image_assets", []))
    elif not quiz_images_supported(result["questions"]):
        raise ServiceError(
            "quiz_media_unavailable", "The quiz images need an authorised reading link.", status=409
        )
    for question in result["questions"]:
        question.pop("explanation", None)

        def image_url(asset_id):
            return f"/api/v1/learning/lms/{attempt.access_id}/components/{quote(attempt.component_id, safe='')}/images/{asset_id}"

        question["text"] = source_html(
            question["text"], attempt.question_snapshot.get("image_assets", []), image_url
        )
        for answer in question["answers"]:
            if isinstance(answer.get("text"), str):
                answer["text"] = source_html(
                    answer["text"], attempt.question_snapshot.get("image_assets", []), image_url
                )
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
    from .lms_sale_access import assert_component

    assert_component(access, component_id)
    current = LmsAttempt.objects.filter(
        access=access, component_id=component_id, status="in_progress"
    ).first()
    if current:
        if not _expire_attempt(current):
            return current
    # A running attempt keeps its immutable question definition even when the
    # author changes the current LMS quiz or the source is temporarily offline.
    try:
        component = component_for(access, component_id)
        if component["type"] != "quiz":
            raise ServiceError("not_quiz", "This activity is not a quiz.")
        quiz = _quiz(access, component)
    except ServiceError as error:
        return error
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
    snapshot["completion_requires_review"] = any(
        component.get(flag) and (flag != "reflection_required" or is_live(access.revision))
        for flag in (
            "reflection_required",
            "workplace_evidence_required",
            "tutor_validation_required",
            "coach_validation_required",
        )
    )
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
    from .lms_sale_access import assert_component

    assert_component(access, attempt.component_id)
    if attempt.status == "graded":
        return attempt
    if attempt.revision_id != access.revision_id:
        raise ServiceError("version_mismatch", "This attempt belongs to another content version.", status=409)
    quiz = attempt.question_snapshot
    if quiz.get("engine") not in {NATIVE_ENGINE, LEGACY_ENGINE}:
        raise ServiceError("unsupported_quiz", "The grading engine is unavailable.", status=409)
    error = quiz_submission_error(quiz, answers)
    if error:
        raise ServiceError("invalid_answers", "The selected answers do not match this quiz.")
    if _expire_attempt(attempt):
        return attempt
    if quiz["engine"] == LEGACY_ENGINE:
        original = quiz.get("original_quiz") or {}
        mapped = {}
        try:
            for index, q in enumerate(original.get("questions", []), 1):
                submitted = answers.get(str(index))
                selected = (
                    submitted if isinstance(submitted, list) else [] if submitted is None else [submitted]
                )
                mapped[q["id"]] = [
                    q["options"][int(value) - 1]["id"]
                    for value in selected
                    if isinstance(value, int)
                    and not isinstance(value, bool)
                    and 1 <= value <= len(q["options"])
                ]
                if len(mapped[q["id"]]) != len(selected):
                    raise ValueError()
            legacy_result = grade_legacy_quiz({"quiz": original}, mapped)
        except (ValueError, KeyError, TypeError, IndexError):
            raise ServiceError(
                "invalid_answers", "Answer every question with valid options before submitting."
            ) from None
        questions = legacy_result["review"]
        earned = Decimal(sum(q["is_correct"] for q in questions))
        possible = Decimal(len(questions))
        percentage = legacy_result["score_percent"]
        passed = legacy_result["passed"]
    else:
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
    from .lms_completion import reviewed

    if passed and (not quiz.get("completion_requires_review") or reviewed(access, attempt.component_id)):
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
        refresh_enrollment_progress(access)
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


def _check_local_removal(access, item):
    if item.get("local_removed") and not getattr(access, "review_workspace", False):
        from django.utils.dateparse import parse_datetime

        removed = parse_datetime(item.get("local_removed_at") or "")
        granted = getattr(access, "granted_at", None)
        if not removed or not granted or granted >= removed:
            raise ServiceError(
                "activity_removed", "This activity is no longer included for new learners.", status=404
            )
    return item
