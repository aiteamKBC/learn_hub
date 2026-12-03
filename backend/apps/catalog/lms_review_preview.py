"""Staff-only Source content/media and stateless assessment previews."""

from decimal import Decimal
from types import SimpleNamespace
from urllib.parse import quote, urlsplit
from uuid import uuid4

from django.utils import timezone

from apps.learning import lms_services
from apps.learning.lms_grading import NATIVE_ENGINE, _grade_question, quiz_submission_error
from apps.learning.lms_legacy_grading import grade_quiz as grade_legacy_quiz
from core import html
from core.errors import ServiceError

from .lms_live import LiveSource, is_live
from .lms_review import digest, duration, listing
from .lms_source import ApprenticeSource, SourceConfig, SourceError


def context(row):
    if not row.latest_revision or not row.source_present:
        raise ServiceError("source_unavailable", "This course is unavailable from the LMS.", status=409)
    return SimpleNamespace(source_course=row, revision=row.latest_revision, review_workspace=True)


def image_path(row, component_id, asset_id):
    return f"/api/v1/console/lms-sources/{row.pk}/preview/{quote(component_id, safe='')}/images/{asset_id}"


def component(source_id, component_id):
    row = listing(source_id)
    item = lms_services.component_for(context(row), component_id)
    quiz = None
    quiz_fingerprint = None
    if item["type"] == "quiz" and (item.get("quiz") or {}).get("questions"):
        snapshot = lms_services._quiz(context(row), item)
        quiz_fingerprint = digest(snapshot)
        attempt = SimpleNamespace(
            pk=uuid4(),
            status="preview",
            attempt_no=0,
            started_at=timezone.now(),
            question_snapshot=snapshot,
            revision=row.latest_revision,
            access_id="preview",
            component_id=component_id,
        )
        quiz = lms_services.safe_quiz(attempt)
        for question in quiz["questions"]:
            for part in [question, *question["answers"]]:
                if part.get("imageAssetId"):
                    part["imageUrl"] = image_path(row, component_id, part["imageAssetId"])
                for field in ("text",):
                    if isinstance(part.get(field), str):
                        part[field] = part[field].replace(
                            "/api/v1/learning/lms/preview/components/",
                            f"/api/v1/console/lms-sources/{row.pk}/preview/",
                        )
    requirements = [
        label
        for flag, label in (
            ("reflection_required", "Reflection required"),
            ("workplace_evidence_required", "Workplace evidence required"),
            ("tutor_validation_required", "Tutor review required"),
            ("coach_validation_required", "Coach review required"),
        )
        if item.get(flag)
    ]
    return {
        "id": item["id"],
        "title": html.plain(item["title"]),
        "kind": item["type"],
        "body": lms_services.activity_body(
            item, image_url=lambda asset: image_path(row, component_id, asset)
        ),
        "assets": [
            {"id": a["id"], "kind": a["kind"]}
            for a in item.get("assets", [])
            if a["kind"] != "image" or a.get("origin") == "local" and item["type"] != "quiz"
        ],
        "duration_seconds": lms_services._duration(item["quiz"]) if item.get("quiz") else duration(item),
        "quiz": quiz,
        "quiz_fingerprint": quiz_fingerprint,
        "requirements": requirements,
        "response": response_definition(item),
        "settings": {
            k: v
            for k, v in item.get("settings", {}).items()
            if k
            in {
                "attemptsAllowed",
                "passMarkPercentage",
                "requiredProgressPercentage",
                "completionRule",
                "evidenceRequired",
                "completionConfirmationRequired",
            }
        },
        "has_delivery": item["type"] in {"live_session", "recording_placeholder"}
        or bool(
            item.get("settings", {}).get("recordingSeriesId")
            or item.get("settings", {}).get("teamsLiveSessionId")
        ),
        "hidden": bool(item.get("local_hidden")),
        "removed": bool(item.get("local_removed")),
    }


def response_definition(item):
    """Public authoring requirements only; never accesses learner submission tables."""
    from apps.learning.lms_markup import source_html

    policy = item.get("work_requirements") or item.get("reflection_requirements") or {}
    if item["type"] not in {"assignment", "reflection"} and not policy:
        return None

    def clean(value):
        if isinstance(value, list):
            return "".join("<p>" + clean(part) + "</p>" for part in value)
        if isinstance(value, dict):
            return " ".join(
                html.plain(str(key)).replace("_", " ") + ": " + clean(part) for key, part in value.items()
            )
        return source_html(str(value or ""), item.get("assets", []))

    return {
        "kind": "assignment" if item["type"] == "assignment" else "reflection",
        "topics": [
            {
                "id": str(topic["id"]),
                "name": html.plain(topic.get("name", "")),
                "question": clean(topic.get("question")),
                "instructions": clean(topic.get("instructions")),
            }
            for topic in policy.get("topics", [])
        ],
        "ksbs": [
            {key: html.plain(str(value.get(key) or "")) for key in ("code", "title", "description")}
            for value in policy.get("ksbs", [])
        ],
        "benefits": policy.get("benefits", []),
        "evidence_required": bool(
            policy.get("evidence_required") or item.get("settings", {}).get("evidenceRequired")
        ),
        "expected_hours": float(policy.get("expected_otjh") or 0),
        "rubric": clean(item.get("settings", {}).get("markingRubric", "")),
        "fingerprint": digest({"policy": policy, "settings": item.get("settings", {})}),
    }


def try_response(source_id, component_id, *, answers, fingerprint):
    import json

    from pydantic import ValidationError

    from apps.learning.lms_work_rules import engine as assignment_engine
    from apps.learning.lms_work_rules import evaluate
    from apps.learning.lms_work_rules.reflection_policy import engine as reflection_engine
    from apps.learning.lms_work_rules.reflection_policy import reflection_checks
    from apps.learning.lms_work_schemas import LmsReflectionAnswers, LmsWorkAnswers

    row = listing(source_id)
    item = lms_services.component_for(context(row), component_id, refresh=True)
    definition = response_definition(item)
    if not definition:
        raise ServiceError("not_response", "Choose an assignment or reflection.")
    assignment = definition["kind"] == "assignment"
    policy = item.get("work_requirements" if assignment else "reflection_requirements") or {}
    if policy.get("engine") != (assignment_engine() if assignment else reflection_engine()):
        raise ServiceError(
            "response_policy_changed", "The source response rules need a compatibility review.", status=409
        )
    if definition["fingerprint"] != fingerprint:
        raise ServiceError("response_changed", "The instructions changed. Reload the preview.", status=409)
    if len(json.dumps(answers).encode()) > 1024 * 1024:
        raise ServiceError("response_too_large", "Keep the demo answers below 1 MB.")
    try:
        parsed = (
            (LmsWorkAnswers if definition["kind"] == "assignment" else LmsReflectionAnswers)
            .model_validate(answers)
            .model_dump()
        )
    except ValidationError:
        raise ServiceError(
            "invalid_response", "Review the answer fields before checking this demo."
        ) from None
    codes = {ksb["code"] for ksb in definition["ksbs"]}
    if definition["kind"] == "assignment":
        checks = evaluate(
            parsed,
            files={},
            meeting_booked=False,
            allowed_ksbs=codes,
            claimed_hours={},
            today=timezone.localdate(),
        )
    else:
        checks = reflection_checks(
            parsed, allowed_ksbs=codes, files={}, evidence_required=definition["evidence_required"]
        )
    return {"checks": checks, "saved_submission": False, "files_verified": False, "meeting_booked": False}


def media(source_id, component_id, asset_id):
    row = listing(source_id)
    item = lms_services.component_for(context(row), component_id)
    asset = next((a for a in item.get("assets", []) if a["id"] == asset_id), None)
    if asset is None:
        raise ServiceError("not_found", "This file does not belong to the selected activity.", status=404)
    if asset.get("origin") == "local":
        from .lms_materials import grant

        return grant(row, component_id, asset)
    from core.lms_content import incomplete_media_reference

    if incomplete_media_reference(asset["uri"]):
        raise ServiceError(
            "source_reference_incomplete",
            "The LMS supplied a viewer without its file reference. Restore the original file link in the LMS before publishing.",
            status=409,
        )
    from .lms_bunny import playback

    if urlsplit(asset["uri"]).hostname in {"iframe.mediadelivery.net", "player.mediadelivery.net"}:
        # Source signs other file grants against its current activity itself.
        # A locally signed Bunny link needs this additional fresh association check.
        current = lms_services.component_for(context(row), component_id, refresh=True)
        asset = next((a for a in current.get("assets", []) if a["id"] == asset_id), None)
        if asset is None:
            raise ServiceError("not_found", "This resource is no longer linked to this activity.", status=404)
    bunny = playback(asset["uri"])
    if bunny:
        return bunny
    config = SourceConfig.from_env()
    if config.source_id != row.connection.source_id:
        raise ServiceError("wrong_source", "The source connection needs review.", status=503)
    try:
        with LiveSource(config) if is_live(row.latest_revision) else ApprenticeSource(config) as reader:
            result = reader.media(row.external_id, component_id, asset_id)
    except SourceError:
        raise ServiceError(
            "media_unavailable", "This learning resource is temporarily unavailable.", status=503
        ) from None
    return {key: result[key] for key in ("url", "kind", "expires_at")}


def try_quiz(source_id, component_id, *, answers, fingerprint):
    row = listing(source_id)
    item = lms_services.component_for(context(row), component_id, refresh=True)
    if item["type"] != "quiz":
        raise ServiceError("not_quiz", "Choose a quiz to try it.")
    quiz = lms_services._quiz(context(row), item)
    if digest(quiz) != fingerprint:
        raise ServiceError("quiz_changed", "The quiz changed. Reload before trying it again.", status=409)
    error = quiz_submission_error(quiz, answers)
    if error:
        raise ServiceError("invalid_answers", "Choose valid answers before checking this preview.")
    if quiz["engine"] == NATIVE_ENGINE:
        rows = [_grade_question(q, answers.get(str(q["id"]))) for q in quiz["questions"]]
        earned = sum(float(q["earned"]) for q in rows)
        possible = sum(float(q["possible"]) for q in rows)
        percentage = round(earned / possible * 100, 1) if possible else 0.0
        passed = percentage >= float(quiz.get("passing_grade") or 0)
    else:
        original = quiz.get("original_quiz") or {}
        mapped = {}
        for index, question in enumerate(original.get("questions", []), 1):
            answer = answers.get(str(index))
            selected = answer if isinstance(answer, list) else [] if answer is None else [answer]
            try:
                mapped[question["id"]] = [
                    question["options"][n - 1]["id"]
                    for n in selected
                    if isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= len(question["options"])
                ]
                if len(mapped[question["id"]]) != len(selected):
                    raise ValueError()
            except (ValueError, TypeError, IndexError):
                raise ServiceError("invalid_answers", "Choose valid quiz options.") from None
        result = grade_legacy_quiz({"quiz": original}, mapped)
        rows, percentage, passed = result["review"], result["score_percent"], result["passed"]
        earned, possible = Decimal(sum(q["is_correct"] for q in rows)), len(rows)
    return {
        "grade_pct": percentage,
        "passed": passed,
        "earned": float(earned),
        "possible": float(possible),
        "question_results": rows,
        "saved_attempt": False,
    }


def delivery(source_id, mode="mix", component_id=""):
    from apps.learning.lms_delivery import (
        TIMEZONE_ALIASES,
        instant,
        scope_for,
        scoped_occurrences,
        source_delivery,
    )

    if mode not in {"live", "mix", "recorded"}:
        raise ServiceError("invalid_delivery", "Choose Live, Mix or Recorded.")
    row = listing(source_id)
    context(row)
    payload = source_delivery(row)
    scope = {**scope_for(row, delivery=payload), "delivery_kind": mode}
    sessions = []
    for item in scoped_occurrences(scope, payload):
        if component_id and component_id not in item.get("component_ids", []):
            continue
        groups = {}
        for asset in item.get("recordings", []):
            groups.setdefault(asset.get("media_identity") or asset["id"], []).append(asset)
        assets = [
            next((a for a in aliases if a["state"] == "ready"), aliases[0]) for aliases in groups.values()
        ]
        sessions.append(
            {
                "id": item["id"],
                "session_number": item["session_number"],
                "start_at": item["start_at"],
                "end_at": item["end_at"],
                "timezone": TIMEZONE_ALIASES.get(item["timezone"], item["timezone"]),
                "join_url": safe_join_url(item.get("join_url")),
                "can_join": mode in {"live", "mix"}
                and instant(item["end_at"]) > timezone.now()
                and bool(safe_join_url(item.get("join_url"))),
                "component_ids": item.get("component_ids", []),
                "recordings": [
                    {"id": a["id"], "state": a["state"], "duration_seconds": a.get("duration_seconds")}
                    for a in assets
                ],
            }
        )
    return {"mode": mode, "sessions": sessions}


def recording(source_id, occurrence_id, artifact_id):
    current = delivery(source_id)
    session = next((s for s in current["sessions"] if s["id"] == occurrence_id), None)
    if not session or not any(
        a["id"] == artifact_id and a["state"] == "ready" for a in session["recordings"]
    ):
        raise ServiceError(
            "recording_unavailable", "This recording is unavailable for this course.", status=404
        )
    row = listing(source_id)
    config = SourceConfig.from_env()
    if config.source_id != row.connection.source_id:
        raise ServiceError("wrong_source", "The source configuration needs review.", status=503)
    try:
        with LiveSource(config) as source:
            return source.recording(row.external_id, occurrence_id, artifact_id)
    except SourceError:
        raise ServiceError(
            "recording_unavailable", "This recording is temporarily unavailable.", status=503
        ) from None


def safe_join_url(value):
    from urllib.parse import urlsplit

    parsed = urlsplit(str(value or ""))
    return (
        str(value)
        if parsed.scheme == "https"
        and parsed.hostname in {"teams.microsoft.com", "teams.live.com", "teams.cloud.microsoft"}
        and not parsed.username
        and not parsed.password
        else None
    )
