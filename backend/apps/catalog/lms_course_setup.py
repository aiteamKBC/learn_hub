"""Reviewed catalogue details and teaching roles over existing course/profile records."""

from copy import deepcopy

from core import html
from core.errors import ServiceError

from .models import Course, CourseInstructor


def current(row):
    course = row.course if row.course_id else None
    result = {
        "level": course.level if course else "all",
        "language": course.language if course else "en",
        "outcomes": list(course.outcomes) if course else [],
        "access_days": course.access_days if course else None,
        "coach_required": bool(row.mapping_info.get("course_setup", {}).get("coach_required")),
        "team": deepcopy(row.mapping_info.get("course_setup", {}).get("team", [])),
    }
    if "coach_included" in row.mapping_info.get("course_setup", {}):
        result["coach_included"] = row.mapping_info["course_setup"]["coach_included"]
    duration = row.mapping_info.get("course_setup", {}).get("access_duration")
    if duration:
        from .access_duration import days

        if days(duration) == result["access_days"]:
            result["access_duration"] = deepcopy(duration)
    return result


def coaching_included(setup):
    chosen = setup.get("coach_included")
    return (
        chosen
        if chosen is not None
        else bool(
            setup.get("coach_required")
            or any(m["role"] in {"coach", "co_instructor"} for m in setup.get("team", []))
        )
    )


def validate(value, tutor_id=None):
    from .access_duration import days
    from .access_duration import validate as duration
    from .lms_tutors import validate as tutor
    from .services import LANGUAGES

    if value.get("access_duration") is not None:
        value["access_duration"] = duration(value["access_duration"])
        value["access_days"] = days(value["access_duration"])

    if value.get("coach_included") is False and value.get("coach_required"):
        raise ServiceError("invalid_coaching", "A course without coaching cannot require a coach.")

    if value["level"] not in Course.Level.values or value["language"] not in LANGUAGES:
        raise ServiceError("invalid_course_details", "Choose a valid course level and language.")
    value["outcomes"] = [text for item in value["outcomes"] if (text := html.plain(item, 200).strip())]
    identities = [str(item["user_id"]) for item in value["team"]]
    if len(identities) != len(set(identities)) or str(tutor_id) in identities:
        raise ServiceError(
            "duplicate_teacher", "Choose each person once; the main instructor is already included."
        )
    for item in value["team"]:
        if item["role"] not in {"co_instructor", "coach"}:
            raise ServiceError("invalid_teaching_role", "Choose Coach for course support.")
        tutor(item["user_id"])
        if item.get("booking_url"):
            from .course_coaching import booking_url

            item["booking_url"] = booking_url(item["booking_url"])
        item["role"] = "coach"


def home_issues(presentation):
    if not presentation.get("featured"):
        return []
    details = presentation.get("setup") or {}
    required = [
        ("caption", presentation.get("caption")),
        ("image", presentation.get("image_url")),
        ("overview", presentation.get("overview")),
        ("category", presentation.get("category_id")),
        ("instructor", presentation.get("tutor_id")),
        ("outcomes", details.get("outcomes")),
    ]
    issues = [
        "home_" + key + "_required"
        for key, value in required
        if not value or isinstance(value, str) and not html.plain(value).strip()
    ]
    if details.get("coach_required") and not any(
        p["role"] in {"coach", "co_instructor"} for p in details.get("team", [])
    ):
        issues.append("home_coach_required")
    return issues


def publication_issues(presentation):
    issues = home_issues(presentation)
    setup = presentation.get("setup") or {}
    if (setup.get("coach_required") or setup.get("coach_included") is True) and not any(
        m["role"] in {"coach", "co_instructor"} for m in setup.get("team", [])
    ):
        if "home_coach_required" not in issues:
            issues.append("course_coach_required")
    if (
        setup.get("coach_included") is True
        and setup.get("team")
        and not all(member.get("booking_url") for member in setup["team"])
    ):
        issues.append("course_coach_booking_required")
    return issues


def apply(row, value):
    """Called inside publication's transaction; draft saves do not change permissions."""
    from .lms_tutors import validate as tutor

    if not row.course_id:
        raise ServiceError("course_mapping_required", "Choose a catalogue course before assigning the team.")
    previous = row.mapping_info.get("owned_teaching_links", {})
    wanted = {str(item["user_id"]): item for item in value["team"]}
    retained = {}
    tutor_previous = None
    for identity, saved in previous.items():
        if identity == str(row.mapping_info.get("tutor_id")):
            tutor_previous = saved["before"]
        elif identity not in wanted:
            CourseInstructor.objects.filter(pk=saved["id"], course_id=row.course_id).update(**saved["before"])
    for position, (identity, item) in enumerate(wanted.items(), 1):
        profile = tutor(identity)
        link, created = CourseInstructor.objects.get_or_create(
            course_id=row.course_id,
            user=profile.user,
            defaults={"can_edit": False, "is_visible": False, "position": position},
        )
        saved = previous.get(identity)
        retained[identity] = (
            saved
            if saved and saved["id"] == str(link.pk)
            else {
                "id": str(link.pk),
                "before": {
                    "can_edit": False if created else link.can_edit,
                    "is_visible": False if created else link.is_visible,
                    "position": link.position,
                },
            }
        )
        shown = item.get("show_to_learners", True)
        if item["role"] == "coach" and value.get("coach_included") is False:
            shown = False
        link.can_edit, link.is_visible, link.position = item["can_edit"], shown, position
        link.save(update_fields=["can_edit", "is_visible", "position"])
    row.mapping_info = {**row.mapping_info, "course_setup": deepcopy(value), "owned_teaching_links": retained}
    if tutor_previous:
        row.mapping_info["tutor_link_previous_state"] = tutor_previous
    row.save(update_fields=["mapping_info"])
    course = row.course
    for key in ("level", "language", "access_days", "outcomes"):
        setattr(course, key, value[key])
    course.save(update_fields=["level", "language", "access_days", "outcomes", "updated_at"])


def role_map(row):
    if not row:
        return {}
    result = {
        str(item["user_id"]): "coach" for item in row.mapping_info.get("course_setup", {}).get("team", [])
    }
    if row.mapping_info.get("tutor_id"):
        result[str(row.mapping_info["tutor_id"])] = "lead_instructor"
    return result


def public_team(row):
    if not row.course_id:
        return []
    roles = role_map(row)
    links = (
        CourseInstructor.objects.filter(
            course_id=row.course_id,
            is_visible=True,
            user__is_active=True,
            user__instructor_profile__status="approved",
        )
        .select_related("user__instructor_profile")
        .order_by("position", "id")
    )
    return [
        {
            "id": link.user_id,
            "name": link.user.full_name,
            "avatar_url": link.user.avatar_url,
            "headline": link.user.instructor_profile.headline,
            "slug": link.user.instructor_profile.public_slug,
            "role": roles.get(str(link.user_id), "instructor"),
        }
        for link in links
    ]
