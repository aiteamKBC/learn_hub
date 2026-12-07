"""Source-authored activity reflections with owned local drafts and marking."""

import json
from copy import deepcopy

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from apps.catalog.lms_live import is_live
from core import html
from core.errors import ServiceError

from .lms_services import access_for, component_for
from .lms_work import document_out, files_for, lock_learner, plain_payload, record_revision
from .lms_work_models import LmsSubmission
from .lms_work_rules.reflection_policy import engine, reflection_checks
from .lms_work_schemas import LmsReflectionAnswers


def required(component, access=None):
    """Whether this activity needs a reflection before it counts as complete.

    Reflections belong to company (B2B) learning only: a personal (B2C) access, which
    has no company, never asks for one, so its activities complete without it. Called
    without an access (course-level publication checks), only the activity is judged."""
    if access is not None and access.org_id is None:
        return False
    return component["type"] != "assignment" and (
        component["type"] == "reflection"
        or any(
            component.get(flag)
            for flag in (
                "reflection_required",
                "workplace_evidence_required",
                "tutor_validation_required",
                "coach_validation_required",
            )
        )
    )


def work_component(access, component_id, *, refresh=False):
    if not is_live(access.revision):
        raise ServiceError(
            "reflection_unavailable",
            "This historical material has no current reflection reference.",
            status=409,
        )
    component = component_for(access, component_id, refresh=refresh)
    if not required(component, access):
        raise ServiceError(
            "not_reflection", "This activity does not require a reflection workflow.", status=404
        )
    if (component.get("reflection_requirements") or {}).get("engine") != engine():
        raise ServiceError(
            "reflection_policy_changed",
            "The source reflection rules need a compatibility review. Your saved work is safe.",
            status=409,
        )
    return component


def quality(access, component, answers):
    policy = component["reflection_requirements"]
    files = {
        str(row.pk): row
        for row in files_for(access, component["id"])
        if row.status == "ready" and row.purpose == "evidence"
    }
    return reflection_checks(
        answers,
        allowed_ksbs={item["code"] for item in policy["ksbs"]},
        files=files,
        evidence_required=policy["evidence_required"],
    )


def context(component):
    return {
        "workflow": "reflection",
        "kind": component["type"],
        "source_revision": component["source_revision"],
        "engine": engine(),
        "title": html.plain(component["title"]),
        "topic_id": "",
        "topic_name": "",
        "question": html.plain(
            component["settings"].get("reflectionPrompt")
            or "How can this learning be applied in your workplace?",
            100000,
        ),
        "instructions": "",
        "expected_hours": component["reflection_requirements"].get("expected_otjh") or 0,
    }


def page(*, user, access_id, component_id):
    access = access_for(user, access_id)
    component = work_component(access, component_id)
    policy = component["reflection_requirements"]
    row = (
        LmsSubmission.objects.filter(access=access, component_id=component_id, topic_id="")
        .prefetch_related("revisions")
        .first()
    )
    if row and row.status == "accepted":
        from .lms_completion import complete_reviewed

        try:
            complete_reviewed(access, component, touch_access=True)
        except ServiceError:
            # A temporarily unavailable recording/schedule must not hide feedback.
            pass
    document = document_out(row, topic_id="", component=component)
    if document["answers"]["reflection"] is None:
        document["answers"]["reflection"] = LmsReflectionAnswers().model_dump()
    return {
        "source_revision": component["source_revision"],
        "engine": engine(),
        "title": html.plain(component["title"]),
        "kind": component["type"],
        "prompt": context(component)["question"],
        "expected_hours": float(policy.get("expected_otjh") or 0),
        "ksbs": [
            {key: html.plain(item.get(key) or "") for key in ("code", "title", "description")}
            for item in policy["ksbs"]
        ],
        "benefits": policy["benefits"],
        "calendar": policy["calendar"],
        "evidence_required": policy["evidence_required"],
        "files": list(files_for(access, component_id)),
        "document": document,
    }


def save(*, user, access_id, component_id, expected_version, source_revision, answers):
    access = access_for(user, access_id)
    component = work_component(access, component_id)
    if component["source_revision"] != source_revision:
        raise ServiceError(
            "reflection_changed",
            "Review the current source instructions before saving this draft.",
            status=409,
        )
    answers = plain_payload(LmsReflectionAnswers.model_validate(answers).model_dump())
    if len(json.dumps(answers).encode()) > 3 * 1024 * 1024:
        raise ServiceError(
            "work_too_large", "Split this reflection into smaller explanations and evidence items."
        )
    with transaction.atomic():
        lock_learner(user.pk)
        access = access_for(user, access_id, lock=True)
        row = (
            LmsSubmission.objects.select_for_update()
            .filter(access=access, component_id=component_id, topic_id="")
            .first()
        )
        if (row.version if row else 0) != expected_version or row and row.status in {"submitted", "accepted"}:
            raise ServiceError(
                "work_changed",
                "This reflection changed or has already been submitted. Reload your saved work.",
                status=409,
            )
        if row is None:
            row = LmsSubmission(
                access=access,
                user=user,
                org_id=access.org_id,
                component_id=component_id,
                topic_id="",
                version=0,
            )
        row.payload = {"reflection": deepcopy(answers)}
        row.source_context = context(component)
        row.checks = quality(access, component, answers)
        row.status = "draft"
        row.version += 1
        row.save()
        record_revision(row, user)
        return document_out(row, topic_id="", component=component)


def submit(*, user, access_id, component_id, expected_version):
    access = access_for(user, access_id)
    component = work_component(access, component_id, refresh=True)
    with transaction.atomic():
        lock_learner(user.pk)
        access = access_for(user, access_id, lock=True)
        row = get_object_or_404(
            LmsSubmission.objects.select_for_update(), access=access, component_id=component_id, topic_id=""
        )
        if row.version != expected_version or row.status in {"submitted", "accepted"}:
            raise ServiceError("work_changed", "This reflection changed. Reload the saved work.", status=409)
        if row.source_context.get("source_revision") != component["source_revision"]:
            raise ServiceError(
                "reflection_changed",
                "Review the current source instructions and save your draft before submitting.",
                status=409,
            )
        checks = quality(access, component, row.payload["reflection"])
        if not all(check["passed"] for check in checks):
            raise ServiceError(
                "reflection_incomplete",
                "Complete the remaining reflection requirements. Your draft is saved.",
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
        return document_out(row, topic_id="", component=component)
