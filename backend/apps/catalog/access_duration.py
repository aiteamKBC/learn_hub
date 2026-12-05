"""Calendar access periods; purchase receipts and existing expiry instants stay pinned."""

from calendar import monthrange
from datetime import timedelta

from core.errors import ServiceError

FACTORS = {"days": 1, "months": 30, "years": 365}
LIMITS = {"days": 3650, "months": 120, "years": 10}


def validate(value):
    if value is None:
        return None
    unit, count = value.get("unit"), value.get("count")
    if unit not in FACTORS or type(count) is not int or not 1 <= count <= LIMITS[unit]:
        raise ServiceError("invalid_access_duration", "Choose a positive access period of up to ten years.")
    return {"unit": unit, "count": count}


def days(value):
    value = validate(value)
    return value["count"] * FACTORS[value["unit"]] if value else None


def for_course(course):
    from .lms_models import LmsCourse

    rows = list(
        LmsCourse.objects.filter(course_id=course.pk, published_revision__isnull=False).values_list(
            "mapping_info", flat=True
        )[:2]
    )
    value = rows[0].get("course_setup", {}).get("access_duration") if len(rows) == 1 else None
    # Another editor can still set a native days value; it takes precedence.
    return value if value and days(value) == course.access_days else None


def expires(start, scope):
    value = scope.get("access_duration")
    if not value:
        return start + timedelta(days=scope["access_days"]) if scope.get("access_days") else None
    value = validate(value)
    unit, count = value["unit"], value["count"]
    if unit == "days":
        return start + timedelta(days=count)
    offset = count * (12 if unit == "years" else 1)
    year, month = divmod(start.year * 12 + start.month - 1 + offset, 12)
    month += 1
    return start.replace(year=year, month=month, day=min(start.day, monthrange(year, month)[1]))


def course_expiry(course, start):
    return expires(start, {"access_days": course.access_days, "access_duration": for_course(course)})
