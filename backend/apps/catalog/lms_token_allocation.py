"""Read-only, deterministic study-time allocation of an administrator's token budget."""

import math

from core import html
from core.errors import ServiceError

from . import lms_review

# Fallback study minutes are suggestions, never claimed as measured durations.
DEFAULT_MINUTES = {
    "reading": 10,
    "article": 10,
    "video": 20,
    "podcast": 15,
    "quiz": 10,
    "powerpoint": 15,
    "live_session": 60,
    "recording_placeholder": 60,
    "assignment": 60,
    "reflection": 15,
    "external_link": 10,
    "download": 10,
}


def study_time(component, reviewed=None):
    if reviewed is not None:
        if type(reviewed) is not int or not 1 <= reviewed <= 10080:
            raise ServiceError("invalid_estimate", "Study time must be 1 to 10,080 minutes.")
        return reviewed * 60, "reviewed"
    seconds = lms_review.duration(component)
    if seconds:
        return max(1, seconds), "duration"
    if component["type"] in {"reading", "article"}:
        text = html.plain((component.get("settings") or {}).get("readingContent") or "")
        if text.strip():
            return max(60, math.ceil(len(text.split()) * 60 / 180)), "reading"
    if component["type"] == "quiz":
        count = (component.get("quiz_summary") or {}).get("question_count")
        if type(count) is int and count > 0:
            return min(10080, count * 2) * 60, "questions"
    return DEFAULT_MINUTES.get(component["type"], 15) * 60, "estimate"


def allocate(components, total_tokens, estimates=None):
    if type(total_tokens) is not int or not 1 <= total_tokens <= 10**9:
        raise ServiceError("invalid_token_budget", "Enter a positive whole-number token budget.")
    visible = [c for c in components if not c.get("local_hidden") and not c.get("local_removed")]
    if not visible:
        raise ServiceError("no_activities", "Add visible course activities before distributing tokens.")
    if total_tokens < len(visible):
        raise ServiceError(
            "budget_too_small",
            f"Use at least {len(visible)} tokens so each visible activity receives at least one.",
        )
    estimates = estimates or {}
    times = [study_time(c, estimates.get(c["id"])) for c in visible]
    total_seconds = sum(seconds for seconds, _ in times)
    remaining, weight = total_tokens, total_seconds
    prices = [0] * len(visible)
    # Fix only shares that would be below one, then apportion the remaining
    # budget proportionally. This retains exact ratios whenever possible.
    for index in sorted(range(len(times)), key=lambda i: times[i][0]):
        if remaining * times[index][0] >= weight:
            break
        prices[index] = 1
        remaining -= 1
        weight -= times[index][0]
    shares = {}
    for index, (seconds, _) in enumerate(times):
        if not prices[index]:
            prices[index], shares[index] = divmod(remaining * seconds, weight)
    leftover = total_tokens - sum(prices)
    for index in sorted(shares, key=lambda i: (-shares[i], i))[:leftover]:
        prices[index] += 1
    return {
        "total_tokens": total_tokens,
        "total_seconds": total_seconds,
        "estimated_count": sum(source in {"estimate", "reading", "questions"} for _, source in times),
        "items": [
            {
                "component_id": c["id"],
                "seconds": seconds,
                "minutes": math.ceil(seconds / 60),
                "basis": basis,
                "token_price": price,
            }
            for c, (seconds, basis), price in zip(visible, times, prices, strict=True)
        ],
    }


def preview(*, source_id, expected_version, base_signature, source_fingerprint, total_tokens, components):
    row = lms_review.listing(source_id)
    lms_review.check_version(row, expected_version)
    state = lms_review.workspace(row)
    if state["base_signature"] != base_signature or state["source_fingerprint"] != source_fingerprint:
        raise ServiceError(
            "review_changed", "The course changed. Reload before distributing tokens.", status=409
        )
    payload = lms_review.outline(row)
    known = {c["id"] for c in payload["components"]}
    identities = [c["component_id"] for c in components]
    if len(set(identities)) != len(identities) or set(identities) != known:
        raise ServiceError(
            "curriculum_changed", "Reload the current activity list before distributing tokens.", status=409
        )
    estimates = {c["component_id"]: c.get("estimated_minutes") for c in components}
    return allocate(payload["components"], total_tokens, estimates)
