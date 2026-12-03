"""Publication checks current source workflows without persisting curriculum."""

from .lms_live import inspect_outline, is_live


def review(course, revision, *, refresh=False):
    from apps.learning.lms_delivery import scope_for, scoped_occurrences, source_delivery
    from apps.learning.lms_services import content_outline

    content = content_outline(course, revision, refresh=refresh)
    # Validate the activities being offered here. Hidden/removed references stay
    # available for staff review and historical rights, but cannot block new sales.
    content = {
        **content,
        "components": [
            item
            for item in content["components"]
            if not item.get("local_hidden") and not item.get("local_removed")
        ],
    }
    if not is_live(revision):
        from .lms_sync import inspect_content

        return inspect_content({"payload": content}), None
    errors = inspect_outline(
        content, sessions_supported=True, assignments_supported=True, reflections_supported=True
    )
    from types import SimpleNamespace

    from apps.learning.lms_services import _quiz, component_for
    from core.errors import ServiceError

    from .lms_overrides import rules

    # Explicit local assessment edits need their current full definition checked.
    # Catalogue and week browsing still read metadata only.
    policy = rules(course)
    for summary in content["components"]:
        entry = policy.get("component:" + summary["id"], {})
        if summary["type"] != "quiz" or not (
            entry.get("questions") or entry.get("quiz_structure") or entry.get("assets")
        ):
            continue
        access = SimpleNamespace(source_course=course, revision=revision)
        try:
            _quiz(access, component_for(access, summary["id"], refresh=refresh))
        except ServiceError:
            errors.append("invalid_quiz:" + summary["id"])
        else:
            errors = [error for error in errors if error != "missing_quiz:" + summary["id"]]
    from apps.learning.lms_reflection import required as reflection_required
    from apps.learning.lms_work_rules.reflection_policy import engine as reflection_engine

    if (
        any(reflection_required(component) for component in content["components"])
        and content.get("reflection_engine") != reflection_engine()
    ):
        errors.append("reflection_policy_review")
    assignments = [c for c in content["components"] if c["type"] == "assignment"]
    if assignments:
        from django.utils import timezone

        from apps.learning.lms_work_models import LmsCoachingSlot
        from apps.learning.lms_work_rules import engine
        from core.errors import ServiceError

        from .lms_live import read_live
        from .lms_source import SourceError

        if not LmsCoachingSlot.objects.filter(
            source_course=course,
            starts_at__gt=timezone.now(),
            cancelled_at__isnull=True,
            reserved_at__isnull=True,
            coach__is_active=True,
        ).exists():
            errors.append("coaching_availability_required")
        for assignment in assignments:
            try:
                activity = read_live(course, assignment["id"], refresh=refresh)["payload"]
            except SourceError as exc:
                raise ServiceError(
                    exc.code, "The source assignment is temporarily unavailable.", status=503
                ) from None
            policy = activity.get("work_requirements") or {}
            if policy.get("engine") != engine():
                errors.append("assignment_policy_review:" + assignment["id"])
            if not policy.get("ksbs"):
                errors.append("assignment_ksbs_missing:" + assignment["id"])
            if not policy.get("topics"):
                errors.append("assignment_topics_missing:" + assignment["id"])
    components = [c for c in content["components"] if c["type"] in {"live_session", "recording_placeholder"}]
    scope = None
    if components or course.delivery_kind in {"live", "mix"}:
        delivery = source_delivery(course, refresh=refresh)
        scope = scope_for(course, delivery=delivery)
        previous = course.mapping_info.get("delivery_scope") or {}
        if course.is_public and any(
            key in previous and str(previous[key] or "") != str(scope.get(key) or "")
            for key in ("module_id", "group_id", "cohort_id", "schedule_module_id")
        ):
            errors.append("delivery_identity_changed")
        rows = scoped_occurrences(scope, delivery)
        if not rows:
            errors.append("missing_schedule")
        for component in components:
            linked = [r for r in rows if component["id"] in r.get("component_ids", [])]
            if not linked:
                errors.append("missing_schedule:" + component["id"])
            if course.delivery_kind == "recorded":
                for row in linked:
                    assets = row.get("recordings", [])
                    identities = {a.get("media_identity") or a["id"] for a in assets}
                    if not identities or any(
                        not any(
                            a["state"] == "ready"
                            for a in assets
                            if (a.get("media_identity") or a["id"]) == identity
                        )
                        for identity in identities
                    ):
                        errors.append("recording_not_ready:" + component["id"])
    return errors, scope
