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
    if item["type"] == "quiz":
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
            {"id": a["id"], "kind": a["kind"]} for a in item.get("assets", []) if a["kind"] != "image"
        ],
        "duration_seconds": lms_services._duration(item["quiz"]) if item.get("quiz") else duration(item),
        "quiz": quiz,
        "quiz_fingerprint": quiz_fingerprint,
        "requirements": requirements,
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


def media(source_id, component_id, asset_id):
    row = listing(source_id)
    item = lms_services.component_for(context(row), component_id)
    asset = next((a for a in item.get("assets", []) if a["id"] == asset_id), None)
    if asset is None:
        raise ServiceError("not_found", "This file does not belong to the selected activity.", status=404)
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
