"""Pinned source pure rules. Ownership, storage and bookings are verified locally."""

import calendar
import hashlib
import json
import math
from datetime import date, timedelta
from urllib.parse import urlparse

from django.core import signing

from .booking_calendar import booking_date_restriction
from .context import missing_dependency as approved_evidence_ids
from .context import missing_dependency as available_ksb_codes
from .context import missing_dependency as booked_coaching
from .context import missing_dependency as valid_answer_file
from .context import valid_uploaded_presentation

connections = {}  # No source database connection exists in this project policy.


def text(value):
    return value.strip() if isinstance(value, str) else ""


def words(value):
    return len(text(value).split())


def mapping(value):
    return value if isinstance(value, dict) else {}


def items(value):
    return value if isinstance(value, list) else []


def month_bounds(month):
    try:
        start = date.fromisoformat(text(month) + "-01")
        end = start.replace(day=calendar.monthrange(start.year, start.month)[1])
        return start, end
    except ValueError:
        return None, None


def valid_time_entries(monthly, hours, *, daily_limit=False, today=None):
    # Older submissions retain their original aggregate time.
    if "timeEntries" not in monthly:
        return True
    entries = monthly.get("timeEntries")
    start, _ = month_bounds(monthly.get("month"))
    if not start or not isinstance(entries, list) or not entries:
        return False
    if today is None:
        from django.utils import timezone

        today = timezone.localdate()
    if daily_limit:
        from .assignment_hours import daily_limit_error

        if daily_limit_error(entries):
            return False
    total = 0
    for entry in entries:
        if not isinstance(entry, dict) or not text(entry.get("topic")):
            return False
        try:
            duration = float(entry.get("hours"))
            day = date.fromisoformat(text(entry.get("date")))
        except (ValueError, TypeError):
            return False
        if (
            not math.isfinite(duration)
            or not 0 < duration <= 8
            or day > today
            or booking_date_restriction(day, today=day)
        ):
            return False
        total += duration
    return math.isfinite(total) and math.isclose(total, hours, rel_tol=0, abs_tol=1 / 3600)


def coaching_booking_bounds(month):
    start, end = month_bounds(month)
    if not start:
        return None, None
    return start.replace(day=20), end + timedelta(days=5)


def coaching_booking_windows(month):
    first = coaching_booking_bounds(month)
    if not first[0]:
        return []
    following_month = first[1].strftime("%Y-%m")
    return [first, coaching_booking_bounds(following_month)]


def presentation_fingerprint(payload):
    monthly = mapping(payload.get("monthlyAssignment"))
    contents = {key: payload.get(key) for key in ("learnerKind", "learnerId", "activityId")}
    # Timer ticks and booking selection must not invalidate a deck; changes to
    # the learner's written/evidence content do require a new reviewed export.
    contents.update(
        {key: payload.get(key) for key in ("assignmentAnswer", "whatYouLearned", "businessImpact")}
    )
    contents["monthly"] = {
        key: value
        for key, value in monthly.items()
        if key not in ("step", "meetingKey", "presentationReviewed", "presentationToken")
    }
    return hashlib.sha256(json.dumps(contents, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def valid_presentation(payload):
    monthly = mapping(payload.get("monthlyAssignment"))
    if monthly.get("presentationReviewed") is not True:
        return False
    if valid_uploaded_presentation(payload):
        return True
    slides = items(monthly.get("slides"))
    if not (1 <= len(slides) <= 200 and monthly.get("presentationReviewed") is True):
        return False
    try:
        digest = signing.loads(text(monthly.get("presentationToken")), salt="monthly-assignment-pptx")
        return digest == presentation_fingerprint(payload)
    except signing.BadSignature:
        return False


def assignment_checks(
    payload,
    *,
    evidence_ids=None,
    meeting_booked=None,
    allowed_ksbs=None,
    claimed_hours=None,
    today=None,
    answer_file_valid=None,
):
    """Dependencies are injectable for schema-free tests; production verifies DB ownership."""
    monthly = mapping(payload.get("monthlyAssignment"))
    has_answer_file = bool(text(mapping(monthly.get("answerFile")).get("id")))
    file_is_valid = (
        (valid_answer_file(payload) if answer_file_valid is None else answer_file_valid)
        if has_answer_file
        else False
    )
    answer_valid = (words(payload.get("assignmentAnswer")) >= 120 or file_is_valid) and (
        not has_answer_file or file_is_valid
    )
    evidence = [mapping(e) for e in items(monthly.get("evidence"))]
    owned = approved_evidence_ids(payload) if evidence_ids is None and evidence else (evidence_ids or set())
    answer_lines = [
        line.strip() for line in text(payload.get("assignmentAnswer")).splitlines() if line.strip()
    ]
    linked_ids = set()
    evidence_valid = True
    for entry in evidence:
        entry_id = text(entry.get("id"))
        url = text(entry.get("url"))
        is_link = (
            entry_id.startswith("link:")
            and urlparse(url).scheme in ("https", "http")
            and bool(urlparse(url).hostname)
        )
        point_text = text(entry.get("points")).strip()
        try:
            points = [int(p.strip()) for p in point_text.split(",") if p.strip()]
        except ValueError:
            points = []
        valid_points = not point_text or (bool(points) and all(1 <= p <= len(answer_lines) for p in points))
        if entry_id and (is_link or entry_id in owned) and valid_points:
            linked_ids.add(entry_id)
        else:
            evidence_valid = False
    claims = [mapping(c) for c in items(monthly.get("claims"))]
    allowed = available_ksb_codes(payload) if allowed_ksbs is None and claims else (allowed_ksbs or set())
    claimed_codes = [text(c.get("code")) for c in claims]
    try:
        hours = float(payload.get("actualTimeHours") or 0)
    except (TypeError, ValueError):
        hours = 0
    booked = booked_coaching(payload) if meeting_booked is None else meeting_booked
    # Personal study has its own account-owned storage; extra activities retain
    # their existing rules. Neither participates in official assignment claims.
    daily_limit = payload.get("activityType") == "assignment" and str(payload.get("learnerId", "")).isdigit()
    hours_error = ""
    if daily_limit and "timeEntries" in monthly:
        from .assignment_hours import daily_totals, daily_limit_error, saved_daily_totals  # noqa: I001 - source AST order

        if claimed_hours is None and daily_totals(monthly["timeEntries"]):
            with connections["enrolment"].cursor() as cur:
                claimed_hours = saved_daily_totals(
                    cur,
                    payload["learnerKind"],
                    payload["learnerId"],
                    payload["activityId"],
                    payload.get("assignmentTopicId"),
                )
        hours_error = daily_limit_error(monthly["timeEntries"], claimed_hours)
    hours_label = (
        "Record positive hours with a maximum of 8 per day across all assignments, including saved drafts"
        if daily_limit
        else "Record each topic with positive hours (maximum 8 per topic)"
    )
    hours_label += " and a working date on or before today (no weekends or bank holidays)"
    checks = [
        ("answer", "Assignment answer: at least 120 words or an approved PDF/Word file", answer_valid),
        (
            "learning",
            "Learned, understood and gained skills: at least 20 words each",
            all(
                words(v) >= 20
                for v in [
                    payload.get("whatYouLearned"),
                    monthly.get("understood"),
                    monthly.get("gainedSkills"),
                ]
            ),
        ),
        (
            "evidence",
            "Evidence files and links are optional; any provided items and answer point numbers must be valid",
            evidence_valid,
        ),
        (
            "ksbs",
            "Every claimed programme KSB has a 20-word explanation; evidence links are optional and must be valid if selected",
            bool(claims)
            and len(set(claimed_codes)) == len(claimed_codes)
            and set(claimed_codes) <= allowed
            and all(
                words(c.get("explanation")) >= 20
                and set(str(e) for e in items(c.get("evidenceIds"))) <= linked_ids
                for c in claims
            ),
        ),
        ("planned", "Planned hours and KSBs reviewed", monthly.get("plannedReviewed") is True),
        (
            "declarations",
            "New learning, skills and employer evidence-sharing declarations confirmed",
            all(monthly.get(k) is True for k in ["newKnowledge", "newSkills", "sharingConsent"]),
        ),
        (
            "hours",
            hours_error or hours_label,
            math.isfinite(hours)
            and hours > 0
            and valid_time_entries(monthly, hours, daily_limit=daily_limit, today=today)
            and not hours_error,
        ),
        (
            "reflection",
            "Monthly LMS reflection and integrated understanding: at least 20 words each",
            all(words(monthly.get(k)) >= 20 for k in ["lmsReflection", "integratedReflection"]),
        ),
        (
            "benefit",
            "Employer benefit confirmed and measurable outcomes described (20 words)",
            monthly.get("employerBenefit") is True and words(payload.get("businessImpact")) >= 20,
        ),
        (
            "impact",
            "Career, job and employer impacts: at least 20 words each",
            all(words(monthly.get(k)) >= 20 for k in ["careerImpact", "jobImpact", "employerImpact"]),
        ),
        (
            "action",
            "Action plan and EPA preparedness: at least 20 words each",
            all(words(monthly.get(k)) >= 20 for k in ["actionPlan", "epaPreparedness"]),
        ),
        ("meeting", "Coaching meeting booked", booked),
        (
            "presentation",
            "MCM PowerPoint uploaded or generated and exported; presentation reviewed",
            valid_presentation(payload),
        ),
    ]
    return [{"key": key, "label": label, "passed": bool(passed)} for key, label, passed in checks]
