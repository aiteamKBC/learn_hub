"""Atomic staff assignment operations; never rewrite earnings or commission rates."""

from decimal import Decimal

from django.db import transaction

from apps.identity.models import InstructorProfile
from core.errors import ServiceError

from .models import Course, CourseInstructor


@transaction.atomic
def save_assignments(*, user_id, assignments, editing=False):
    profile = InstructorProfile.objects.select_for_update().filter(user_id=user_id).first()
    if profile is None or profile.status not in ("approved", "suspended"):
        raise ServiceError("not_instructor", "Approve this instructor before assigning courses.")
    ids = [a.course_id for a in assignments]
    if not ids or len(ids) > 50 or len(ids) != len(set(ids)):
        raise ServiceError("invalid_courses", "Choose 1–50 distinct courses.")
    courses = list(Course.objects.select_for_update().filter(
        pk__in=ids, deleted_at__isnull=True, ownership=Course.Ownership.INSTRUCTOR,
    ).order_by("id"))
    if len(courses) != len(ids):
        raise ServiceError("invalid_courses", "Only existing marketplace courses can be assigned.")
    existing = {link.course_id: link for link in CourseInstructor.objects.filter(user_id=user_id, course_id__in=ids)}
    if (editing and set(existing) != set(ids)) or (not editing and existing):
        raise ServiceError("assignment_changed", "Assignments changed. Refresh and edit existing assignments separately.", status=409)
    results = []
    for a in assignments:
        link = existing.get(a.course_id) or CourseInstructor(user_id=user_id, course_id=a.course_id)
        before = {k: getattr(link, k) for k in ("can_edit", "is_visible", "revenue_share_bps")} if editing else None
        link.can_edit, link.is_visible = a.can_edit, a.is_visible
        link.revenue_share_bps = round(Decimal(str(a.revenue_share_pct)) * 100)
        link.save()
        results.append((link, before))
    return results


@transaction.atomic
def remove_assignment(*, user_id, course_id):
    Course.objects.select_for_update().get(pk=course_id)
    links = CourseInstructor.objects.filter(course_id=course_id)
    link = links.filter(user_id=user_id).first()
    if link is None:
        raise ServiceError("not_found", "Assignment no longer exists.", status=404)
    if not links.exclude(user_id=user_id).exists():
        raise ServiceError("last_instructor", "Assign a replacement before removing the last instructor.")
    before = {k: getattr(link, k) for k in ("can_edit", "is_visible", "revenue_share_bps")}
    link.delete()
    return before
