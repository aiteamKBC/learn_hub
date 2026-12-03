"""Existing local teaching identities; Source lecturer text is never an account."""

from django.shortcuts import get_object_or_404

from apps.identity.models import InstructorProfile
from core.errors import ServiceError


def validate(identity):
    if not identity:
        return None
    return get_object_or_404(
        InstructorProfile.objects.select_related("user"),
        user_id=identity,
        user__is_active=True,
        status=InstructorProfile.Status.APPROVED,
    )


def assign(row, identity):
    from .models import CourseInstructor

    profile = validate(identity)
    info = dict(row.mapping_info)
    previous = info.get("owned_tutor_link_id")
    if previous and str(info.get("tutor_id") or "") != str(identity or ""):
        original = info.get("tutor_link_previous_state") or {"is_visible": False, "can_edit": False}
        CourseInstructor.objects.filter(pk=previous, course_id=row.course_id).update(**original)
        info.pop("owned_tutor_link_id", None)
        info.pop("tutor_link_previous_state", None)
    if profile:
        if not row.course_id:
            raise ServiceError("course_mapping_required", "Choose a course before assigning an instructor.")
        link, created = CourseInstructor.objects.get_or_create(
            course_id=row.course_id,
            user=profile.user,
            defaults={"can_edit": True, "is_visible": True, "position": 0},
        )
        if str(link.pk) != info.get("owned_tutor_link_id"):
            info["tutor_link_previous_state"] = (
                {"is_visible": False, "can_edit": False}
                if created
                else {"is_visible": link.is_visible, "can_edit": link.can_edit}
            )
        link.is_visible, link.can_edit = True, True
        link.save(update_fields=["is_visible", "can_edit"])
        info["owned_tutor_link_id"] = str(link.pk)
        info["tutor_id"] = str(identity)
    else:
        info.pop("tutor_id", None)
    row.mapping_info = info
    row.save(update_fields=["mapping_info"])
