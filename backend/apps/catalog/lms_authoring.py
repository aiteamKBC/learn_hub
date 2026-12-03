"""Local curriculum additions and layout; never writes to the LMS."""

from copy import deepcopy
from uuid import uuid4

from django.db import transaction

from core import html
from core.errors import ServiceError

KINDS = {"reading", "video", "podcast", "powerpoint", "quiz"}


def local_component(row, identity, *, draft=False):
    from .lms_overrides import rules

    return deepcopy(rules(row, draft=draft).get("_local", {}).get("components", {}).get(identity))


def structure(payload, policy):
    local = policy.get("_local", {})
    for collection in ("weeks", "components"):
        known = {item["id"] for item in payload[collection]}
        payload[collection].extend(
            deepcopy([item for key, item in local.get(collection, {}).items() if key not in known])
        )
    for week in payload["weeks"]:
        week["title"] = local.get("titles", {}).get(week["id"], week["title"])
    for item in payload["components"]:
        item["week_id"] = local.get("placements", {}).get(item["id"], item["week_id"])
    for collection, key in (("weeks", "week_order"), ("components", "component_order")):
        order = {identity: index for index, identity in enumerate(local.get(key, []))}
        # New Source items are still included after the explicitly ordered items.
        payload[collection].sort(
            key=lambda item: (order.get(item["id"], len(order)), item.get("display_order", 0), item["id"])
        )
        for index, item in enumerate(payload[collection]):
            item["display_order"] = index
    return payload


@transaction.atomic
def save(*, source_id, expected_version, operation, target_id="", week_id="", title="", kind="", order=None):
    from apps.learning.lms_grading import NATIVE_ENGINE

    from . import lms_overrides, lms_review

    row = lms_review.listing(source_id, lock=True)
    previous = lms_review.check_version(row, expected_version)
    raw = lms_overrides.raw_outline(row, refresh=True)
    payload = lms_overrides.apply_outline(row, raw, draft=True)
    policy = lms_overrides.rules(row, draft=True)
    local = policy.setdefault("_local", {})
    weeks = {w["id"] for w in payload["weeks"]}
    components = {c["id"] for c in payload["components"]}
    title = html.plain(title, 160).strip()
    if operation in {"add_week", "add_component", "rename_week"} and not title:
        raise ServiceError("title_required", "Enter a title.")
    if len(weeks) >= 500 or len(components) >= 10000:
        raise ServiceError("course_too_large", "This course has reached its authoring limit.")
    if operation == "add_week":
        identity = "LOCAL-W-" + uuid4().hex
        local.setdefault("weeks", {})[identity] = {
            "id": identity,
            "title": title,
            "display_order": len(weeks),
            "origin": "local",
        }
    elif operation == "add_component":
        if week_id not in weeks or kind not in KINDS:
            raise ServiceError("invalid_activity", "Choose a week and a supported activity type.")
        identity = "LOCAL-C-" + uuid4().hex
        item = {
            "id": identity,
            "week_id": week_id,
            "title": title,
            "type": kind,
            "settings": {},
            "assets": [],
            "display_order": len(components),
            "origin": "local",
            "expected_otjh": 0,
            "has_body": False,
        }
        if kind == "quiz":
            item["quiz"] = {
                "id": identity,
                "engine": NATIVE_ENGINE,
                "questions": [],
                "duration": 0,
                "time_unit": "seconds",
                "passing_grade": 70,
                "limit_attempts": False,
            }
        local.setdefault("components", {})[identity] = item
    elif operation == "rename_week":
        if target_id not in weeks:
            raise ServiceError("week_changed", "Choose a current week.", status=409)
        local.setdefault("titles", {})[target_id] = title
    elif operation == "move_component":
        if target_id not in components or week_id not in weeks:
            raise ServiceError("activity_changed", "Choose a current activity and week.", status=409)
        local.setdefault("placements", {})[target_id] = week_id
    elif operation in {"order_weeks", "order_components"}:
        eligible = (
            weeks
            if operation == "order_weeks"
            else {c["id"] for c in payload["components"] if c["week_id"] == week_id}
        )
        if not order or len(order) != len(set(order)) or set(order) != eligible:
            raise ServiceError("structure_changed", "Reload the full list before reordering.", status=409)
        key = "week_order" if operation == "order_weeks" else "component_order"
        local[key] = [*order, *[i for i in local.get(key, []) if i not in eligible]]
    else:
        raise ServiceError("invalid_operation", "Choose a supported structure change.")
    return lms_overrides.persist(row, previous, expected_version, raw, policy)
