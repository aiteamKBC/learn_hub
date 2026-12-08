"""Keep content/quiz proof and local tutor decisions as separate requirements."""

from django.utils import timezone

from core.errors import ServiceError
from core.lms_content import playback_policy

from .lms_models import LmsAttempt, LmsProgress
from .lms_work_models import LmsSubmission


def reviewed(access, component_id):
    return LmsSubmission.objects.filter(
        access=access, component_id=component_id, topic_id="", status="accepted"
    ).exists()


def complete_reviewed(access, component, *, touch_access=False):
    from .lms_reflection import required
    from .lms_services import refresh_enrollment_progress

    if required(component, access) and not reviewed(access, component["id"]):
        return False
    kind = component["type"]
    if kind == "live_session":
        from .lms_attendance import reconcile

        return reconcile(access, component, touch_access=touch_access)
    if kind == "recording_placeholder":
        from .lms_delivery import complete_watched_components, rows_for

        scope, _, rows = rows_for(access)
        complete_watched_components(
            user=access.user, access=access, scope=scope, rows=rows, touch_access=touch_access
        )
        return LmsProgress.objects.filter(
            access=access, component_id=component["id"], completed_at__isnull=False
        ).exists()
    if (
        kind == "quiz"
        and not LmsAttempt.objects.filter(
            access=access, component_id=component["id"], status="graded", result__passed=True
        ).exists()
    ):
        return False
    if kind in {"video", "podcast"}:
        policy = playback_policy(component.get("settings") or {})
        progress = LmsProgress.objects.filter(access=access, component_id=component["id"]).first()
        if (
            policy is None
            or policy[1]
            and (
                not progress
                or sum(end - start for start, end in progress.watched_intervals) < policy[0] * policy[1] / 100
            )
        ):
            return False
    if kind not in {"reading", "reflection", "powerpoint", "quiz", "video", "podcast"}:
        raise ServiceError(
            "completion_policy_review", "This activity's completion requirements need review.", status=409
        )
    progress, _ = LmsProgress.objects.get_or_create(
        access=access,
        revision=access.revision,
        component_id=component["id"],
        defaults={"user_id": access.user_id, "org_id": access.org_id},
    )
    if not progress.completed_at:
        progress.completed_at = timezone.now()
        progress.save(update_fields=["completed_at", "updated_at"])
    refresh_enrollment_progress(access, touch_access=touch_access)
    return True
