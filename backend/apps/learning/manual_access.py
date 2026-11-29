"""Staff orchestration around canonical learning and entitlement services.

Never changes purchase rights, learning evidence or financial records.
"""

from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.catalog.models import Lecture, LectureResource
from apps.commerce.models import OrderItem
from apps.identity.models import User
from apps.platform import access
from apps.platform.models import ContentEntitlement
from core.errors import ServiceError

from . import services
from .models import Enrollment


def validate_duration(actor, duration, days):
    if duration not in {"default", "custom", "unlimited"}:
        raise ServiceError("bad_duration", "Choose a valid access duration.")
    if duration != "default" and not actor.is_superuser:
        raise ServiceError("forbidden", "Only a superuser may override course access duration.", status=403)
    if duration == "custom" and (days is None or not 1 <= days <= 36500):
        raise ServiceError("bad_duration", "Custom duration must be between 1 and 36500 days.")
    if duration != "custom" and days is not None:
        raise ServiceError("bad_duration", "Days are only allowed for custom duration.")


@transaction.atomic
def grant(*, user, course, actor, org=None, duration="default", days=None):
    validate_duration(actor, duration, days)
    # Serialize console grants, including the absent-enrolment case. The database
    # unique constraint remains the final guard against other enrolment writers.
    User.objects.select_for_update().get(pk=user.pk)
    existing = Enrollment.objects.filter(user=user, course=course, org=org).exclude(
        status=Enrollment.Status.SUPERSEDED
    ).first()
    if existing:
        return existing, False
    if org is None:
        decision = access.resolve(user, access.SCOPE_COURSE, course.id)
        if decision.reason_code == access.R_DENY_REVOKED:
            raise ServiceError("admin_revoked", "Resolve the explicit entitlement restriction first.")
    elif duration != "default":
        raise ServiceError("company_duration", "Company access duration is managed through company entitlements.")
    period = days if duration == "custom" else course.access_days if duration == "default" else None
    enrollment = services.enrol(
        user=user, course=course,
        source=Enrollment.Source.ORGANIZATION if org else Enrollment.Source.ADMIN_GRANT,
        org_id=org.id if org else None,
        access_expires_at=timezone.now() + timedelta(days=period) if period and not org else None,
    )
    return enrollment, True


@transaction.atomic
def change_access(*, enrollment, action):
    enrollment = Enrollment.objects.select_for_update().select_related("user").get(pk=enrollment.pk)
    if enrollment.org_id or enrollment.source != Enrollment.Source.ADMIN_GRANT:
        raise ServiceError("managed_access", "Manage this access through its purchase, subscription or company workflow.")
    if OrderItem.objects.filter(enrollment_id=enrollment.pk).exists():
        raise ServiceError("managed_access", "This learning record has purchase history; use its purchase workflow.")
    # A player row can also represent independent purchases or migrated rights.
    # Do not revoke the shared player or override the resolver's explicit deny.
    lectures = Lecture.objects.filter(version__course_id=enrollment.course_id).values("id")
    materials = LectureResource.objects.filter(lecture__version__course_id=enrollment.course_id).values("id")
    if ContentEntitlement.objects.filter(user_id=enrollment.user_id).filter(
        Q(scope=access.SCOPE_COURSE, target_id=enrollment.course_id)
        | Q(scope=access.SCOPE_LECTURE, target_id__in=lectures)
        | Q(scope=access.SCOPE_MATERIAL, target_id__in=materials)
    ).exists() or access.has_staged_course_access(enrollment.user, enrollment.course_id) or access._subscription_allows(
        enrollment.user, enrollment.course_id, timezone.now()
    ):
        raise ServiceError("managed_access", "This enrolment has additional entitlement history; manage its canonical entitlements first.")
    if action == "restore":
        if enrollment.status != Enrollment.Status.REVOKED:
            raise ServiceError("not_revoked", "Only revoked manual grants can be restored.")
        if enrollment.access_expires_at and enrollment.access_expires_at <= timezone.now():
            raise ServiceError("access_expired", "The original access period has expired; restore cannot extend it.")
        decision = access.resolve(enrollment.user, access.SCOPE_COURSE, enrollment.course_id)
        if decision.reason_code == access.R_DENY_REVOKED:
            raise ServiceError("admin_revoked", "Resolve the explicit entitlement restriction first.")
        enrollment.status = Enrollment.Status.COMPLETED if enrollment.completed_at else Enrollment.Status.ACTIVE
    elif action == "revoke":
        enrollment.status = Enrollment.Status.REVOKED
    else:
        raise ServiceError("bad_action", "Choose revoke or restore.")
    enrollment.save(update_fields=["status", "updated_at"])
    return enrollment
