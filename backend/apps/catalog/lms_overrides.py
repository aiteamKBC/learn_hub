"""Explicit local exceptions only; unedited curriculum is never persisted here."""

from copy import deepcopy

from django.db import transaction
from django.utils import timezone

from core import html
from core.errors import ServiceError

from .lms_live import is_live
from .lms_source import SourceError


def rules(row, *, draft=False):
    saved = (row.mapping_info.get("review_workspace") or {}).get("pending_content") if draft else None
    return deepcopy(saved if saved is not None else row.mapping_info.get("content_overrides") or {})


def raw_outline(row, *, refresh=False):
    from apps.learning.lms_services import read_live

    try:
        return (
            read_live(row, refresh=refresh)["payload"]
            if is_live(row.latest_revision)
            else deepcopy(row.latest_revision.payload)
        )
    except SourceError:
        raise ServiceError(
            "source_unavailable", "The current LMS structure is unavailable.", status=503
        ) from None


def raw_component(row, identity, *, refresh=False):
    from apps.learning.lms_services import read_live

    if is_live(row.latest_revision):
        try:
            return read_live(row, identity, refresh=refresh)["payload"]
        except SourceError:
            raise ServiceError(
                "source_unavailable", "The current LMS activity is unavailable.", status=503
            ) from None
    payload = row.latest_revision.payload
    item = next((c for c in payload["components"] if c["id"] == identity), None)
    if not item:
        raise ServiceError("not_found", "This activity is unavailable.", status=404)
    item = deepcopy(item)
    if item["type"] == "quiz":
        quiz_id = str(item.get("settings", {}).get("linkedQuizId"))
        item["quiz"] = next((q for q in payload.get("quizzes", []) if str(q["id"]) == quiz_id), None)
    return item


def apply_component(row, item, *, draft=False):
    policy = rules(row, draft=draft)
    specific = policy.get("component:" + item["id"])
    week = policy.get("week:" + str(item.get("week_id")))
    if week and week["mode"] == "freeze":
        item = deepcopy(week.get("components", {}).get(item["id"], item))
    if specific:
        if specific["mode"] == "freeze":
            item = deepcopy(specific["snapshot"])
        else:
            item = deepcopy(item)
        if specific.get("title") is not None:
            item["title"] = specific["title"]
        if specific.get("body") is not None:
            item["local_body"] = specific["body"]
    from .lms_component_edits import apply

    return apply(item, specific or {})


def apply_outline(row, payload, *, draft=False):
    payload = deepcopy(payload)
    for key, policy in rules(row, draft=draft).items():
        if not key.startswith("week:") or policy["mode"] != "freeze":
            continue
        week_id = key[5:]
        payload["components"] = [c for c in payload["components"] if c["week_id"] != week_id]
        payload["components"].extend(deepcopy(policy["outline_components"]))
        payload["weeks"] = [w for w in payload["weeks"] if w["id"] != week_id]
        payload["weeks"].append(deepcopy(policy["week"]))
    for key, policy in rules(row, draft=draft).items():
        if key.startswith("component:") and policy["mode"] == "freeze":
            item = policy["snapshot"]
            if not any(c["id"] == item["id"] for c in payload["components"]):
                payload["components"].append(deepcopy(item))
            if policy.get("week") and not any(w["id"] == item["week_id"] for w in payload["weeks"]):
                payload["weeks"].append(deepcopy(policy["week"]))
    payload["weeks"].sort(key=lambda w: (w.get("display_order", 0), w["id"]))
    payload["components"] = [apply_component(row, c, draft=draft) for c in payload["components"]]
    for item in payload["components"]:
        if item.get("quiz"):
            item["quiz_summary"] = {
                "question_count": len(item["quiz"].get("questions", [])),
                "limit_attempts": bool(item["quiz"].get("limit_attempts")),
            }
        if "local_body" in item:
            item["has_body"] = bool(html.plain(item["local_body"]).strip())
    week_order = {w["id"]: index for index, w in enumerate(payload["weeks"])}
    payload["components"].sort(
        key=lambda c: (week_order.get(c["week_id"], 0), c.get("display_order", 0), c["id"])
    )
    return payload


def frozen_component(row, identity, *, draft=False):
    policy = rules(row, draft=draft)
    specific = policy.get("component:" + identity)
    if specific and specific["mode"] == "freeze":
        return apply_component(row, deepcopy(specific["snapshot"]), draft=draft)
    for key, week in policy.items():
        if key.startswith("week:") and identity in week.get("components", {}):
            return apply_component(row, deepcopy(week["components"][identity]), draft=draft)
    return None


def describe(row):
    return [
        {"scope": key.split(":", 1)[0], "target_id": key.split(":", 1)[1], "mode": item["mode"]}
        for key, item in sorted(rules(row, draft=True).items())
    ]


def editor(row, identity):
    from apps.learning import lms_services

    from .lms_review import digest

    current = raw_component(row, identity)
    item = apply_component(row, current, draft=True)
    rule = rules(row, draft=True).get("component:" + identity) or {}
    values = dict(item.get("settings", {}))
    if item.get("quiz"):
        values.setdefault("durationMinutes", lms_services._duration(item["quiz"]) / 60)
        values.setdefault("passMarkPercentage", item["quiz"].get("passing_grade", 0))
        if not item["quiz"].get("limit_attempts"):
            values.setdefault("attemptsAllowed", 0)
    return {
        "component_id": identity,
        "source_fingerprint": digest(current),
        "mode": rule.get("mode", "follow"),
        "title": html.plain(item["title"], 160),
        "body": lms_services.activity_body(item),
        "source_kind": current["type"],
        "settings": {
            key: value
            for key, value in values.items()
            if key
            in {
                "durationMinutes",
                "durationSeconds",
                "passMarkPercentage",
                "attemptsAllowed",
                "required",
                "optional",
                "evidenceRequired",
            }
        },
        "hidden": bool(item.get("local_hidden")),
        "removed": bool(item.get("local_removed")),
        "questions": [
            {
                "id": str(q["id"]),
                "text": html.clean(q["text"]),
                "type": q["type"],
                "points": q.get("points") or 1,
                "answers": [
                    {"id": str(a["id"]), "text": a["text"], "is_correct": bool(a.get("isCorrect"))}
                    for a in q.get("answers", [])
                ],
            }
            for q in (item.get("quiz") or {}).get("questions", [])
        ],
    }


@transaction.atomic
def save(
    *,
    source_id,
    expected_version,
    scope,
    target_id,
    mode,
    source_fingerprint="",
    title=None,
    body=None,
    settings=None,
    question_edits=None,
    hidden=None,
    removed=None,
):
    from . import lms_review

    row = lms_review.listing(source_id, lock=True)
    previous = lms_review.check_version(row, expected_version)
    payload = raw_outline(row, refresh=True)
    policy = rules(row, draft=True)
    key = scope + ":" + target_id
    if mode == "follow":
        policy.pop(key, None)
    elif (
        scope == "component"
        and title is None
        and body is None
        and settings is None
        and question_edits is None
        and mode != "freeze"
    ):
        if not any(c["id"] == target_id for c in payload["components"]):
            raise ServiceError("activity_changed", "Choose a current activity.", status=409)
        entry = policy.get(key) or {"mode": "protect"}
        if hidden is not None:
            entry["hidden"] = hidden
        if removed is not None:
            entry["removed"] = removed
            entry["removed_at"] = timezone.now().isoformat() if removed else None
        entry["saved_at"] = timezone.now().isoformat()
        policy[key] = entry
    elif scope == "component":
        if not any(c["id"] == target_id for c in payload["components"]):
            raise ServiceError("activity_changed", "Reload the current LMS activity.", status=409)
        current = raw_component(row, target_id, refresh=True)
        if lms_review.digest(current) != source_fingerprint:
            raise ServiceError(
                "activity_changed", "The LMS activity changed. Reload it before editing.", status=409
            )
        title = html.plain(title, 160).strip() if title is not None else None
        if title == "":
            raise ServiceError("title_required", "Enter an activity title.")
        entry = {
            **{k: v for k, v in policy.get(key, {}).items() if k in {"settings", "questions"}},
            "mode": mode,
            "title": title if title is not None else policy.get(key, {}).get("title"),
            "body": html.clean(body) if body is not None else policy.get(key, {}).get("body"),
            "source_fingerprint": source_fingerprint,
            "saved_at": timezone.now().isoformat(),
        }
        if mode == "freeze":
            entry["snapshot"] = frozen_component(row, target_id, draft=True) or current
            entry["week"] = next(w for w in payload["weeks"] if w["id"] == current["week_id"])
        elif mode == "protect":
            from apps.learning.lms_services import activity_body

            if entry["body"] == html.clean(activity_body(current)):
                entry["body"] = None
            if entry["title"] == current["title"]:
                entry["title"] = None
        from .lms_component_edits import quiz_patches, settings_patch

        if settings is not None:
            entry["settings"] = {**(policy.get(key) or {}).get("settings", {}), **settings_patch(settings)}
        if question_edits is not None:
            week_rule = policy.get("week:" + str(current.get("week_id"))) or {}
            # Compare with the immutable week base, before earlier component
            # patches, so saving an unchanged edited question cannot erase it.
            base = entry.get("snapshot") or week_rule.get("components", {}).get(target_id) or current
            entry["questions"] = quiz_patches(base.get("quiz"), question_edits)
        for field, value in (("hidden", hidden), ("removed", removed)):
            if value is not None:
                entry[field] = value
            elif field in policy.get(key, {}):
                entry[field] = policy[key][field]
        if entry.get("removed"):
            entry["removed_at"] = (policy.get(key) or {}).get("removed_at") or timezone.now().isoformat()
        policy[key] = entry
    else:
        week = next((w for w in payload["weeks"] if w["id"] == target_id), None)
        if not week:
            raise ServiceError("week_changed", "Reload the current LMS week.", status=409)
        items = [c for c in payload["components"] if c["week_id"] == target_id]
        if len(items) > 100:
            raise ServiceError(
                "week_too_large", "Freeze smaller groups of activities individually.", status=409
            )
        policy[key] = {
            "mode": "freeze",
            "week": week,
            "outline_components": items,
            "components": {c["id"]: raw_component(row, c["id"], refresh=True) for c in items},
            "saved_at": timezone.now().isoformat(),
        }
    state = lms_review.workspace(row)
    saved = {
        **previous,
        "version": expected_version + 1,
        "data": previous.get("data") or state["data"],
        "base_signature": previous.get("base_signature", state["base_signature"]),
        "base_data": previous.get("base_data", state["current"]),
        "base_visibility": previous.get("base_visibility", row.is_public),
        "source_fingerprint": previous.get("source_fingerprint", lms_review.curriculum_fingerprint(payload)),
        "pending_content": policy,
        "saved_at": timezone.now().isoformat(),
    }
    row.mapping_info = {**row.mapping_info, "review_workspace": saved}
    result = lms_review.workspace(row)
    row.mapping_info["review_workspace"]["data"] = result["data"]
    row.save(update_fields=["mapping_info", "updated_at"])
    return result
