"""Spend existing local wallet tokens on receipt-pinned Source references."""

from copy import deepcopy

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from apps.catalog.lms_live import is_live
from apps.catalog.lms_offer_models import LmsTokenOffer
from apps.catalog.lms_selection import approved_scope, references, validate_ids
from core.errors import ServiceError
from core.tenancy import tenant_context

from .lms_models import LmsAccess
from .lms_sale_access import attach, ensure_compatible, hard_revoked, selection


def owned_access(user, source_course_id):
    if not user or not user.is_authenticated:
        return None, set()
    from .lms_services import access_for

    access = LmsAccess.objects.filter(
        user=user, org__isnull=True, source_course_id=source_course_id, status="active"
    ).first()
    if access:
        try:
            access = access_for(user, access.pk)
        except ServiceError as error:
            if error.status != 403:
                raise
        else:
            return access, selection(access)
    return None, set()


def enrol_and_bind(*, user, course, scope, receipt_kind, receipt_id):
    from .models import Enrollment
    from .services import enrol

    enrollment = enrol(
        user=user,
        course=course,
        source=Enrollment.Source.LMS_PARTIAL,
        source_ref=receipt_id,
        use_course_access_days=False,
    )
    return attach(enrollment=enrollment, receipt_kind=receipt_kind, receipt_id=receipt_id, scope=scope)


@transaction.atomic
def unlock_full(*, user, course_id, expected_price, expected_version=None, request=None):
    from apps.catalog.models import Course
    from apps.commerce import unlock, wallet
    from apps.commerce.services import personal_only

    from .lms_sale_models import LmsSaleBinding

    personal_only(user)
    course = get_object_or_404(
        Course, pk=course_id, status="published", deleted_at__isnull=True, owner_org__isnull=True
    )
    if not approved_scope(course):
        raise ServiceError("source_not_published", "This course has no published LMS delivery.", status=409)
    from apps.platform.access import resolve

    if resolve(user, "course", course.pk).allowed:
        raise ServiceError(
            "already_included",
            "This course is already included in your access. Start learning from the course page.",
            status=409,
        )
    entitlement = unlock.unlock_course(
        user=user,
        course_id=course.pk,
        request=request,
        expected_price=expected_price,
        expected_version=expected_version,
    )
    binding = LmsSaleBinding.objects.get(receipt_kind="course_token", receipt_id=entitlement.pk, user=user)
    return {
        "access_id": binding.access_id,
        "entitlement_id": entitlement.pk,
        "tokens_spent": expected_price,
        "balance": wallet.get_balance(user),
    }


@transaction.atomic
def unlock(*, user, offer_id, expected_version, request=None):
    from apps.commerce import wallet
    from apps.commerce.token_api import _personal_only
    from apps.commerce.unlock import _instructor_id
    from apps.platform.models import ContentEntitlement

    _personal_only(user)
    from apps.catalog.lms_models import LmsCourse

    source_id = get_object_or_404(
        LmsTokenOffer.objects.only("source_course_id"), pk=offer_id
    ).source_course_id
    get_object_or_404(LmsCourse.objects.select_for_update(), pk=source_id)
    get_object_or_404(LmsTokenOffer.objects.select_for_update(), pk=offer_id, is_active=True)
    offer = get_object_or_404(
        LmsTokenOffer.objects.select_related("course", "source_course__latest_revision"),
        pk=offer_id,
        is_active=True,
        course__owner_org__isnull=True,
        course__status="published",
        course__deleted_at__isnull=True,
        source_course__is_public=True,
        source_course__source_present=True,
        source_course__archived_at__isnull=True,
    )
    if offer.version != expected_version:
        raise ServiceError(
            "offer_changed",
            "This offer changed. Refresh its selection and price before unlocking.",
            status=409,
        )
    if offer.source_course.course_id != offer.course_id or not is_live(offer.source_course.latest_revision):
        raise ServiceError("source_mapping_changed", "This LMS offer needs administrator review.", status=409)
    scope = approved_scope(offer.course)
    if not scope or scope["source_course_id"] != str(offer.source_course_id):
        raise ServiceError(
            "source_mapping_changed", "The published LMS delivery changed. Refresh this offer.", status=409
        )
    ensure_compatible(user=user, scope=scope)
    if hard_revoked(user.pk, offer.course_id, offer.pk):
        raise ServiceError("admin_revoked", "This content access needs administrator review.", status=403)
    _, outline = references(offer.course, refresh=True)
    ids = validate_ids(offer.component_ids, outline)
    _, selected = owned_access(user, offer.source_course_id)
    if selected is None or set(ids) <= selected:
        raise ServiceError(
            "already_unlocked", "You already have access to all activities in this offer.", status=409
        )
    from apps.platform.access import resolve

    if resolve(user, "course", offer.course_id).allowed:
        raise ServiceError(
            "already_included",
            "This course is already included in your access. Start learning from the course page.",
            status=409,
        )
    spend = (
        wallet.spend_tokens(
            user=user,
            scope="material",
            target_id=offer.pk,
            tokens=offer.token_price,
            course_id=offer.course_id,
            instructor_id=_instructor_id(offer.course_id),
            actor=user,
            request=request,
        )
        if offer.token_price
        else None
    )
    # The owning user cannot forge an entitlement. Elevate only the fixed,
    # already-paid receipt write, then restore the request's own RLS context.
    with tenant_context(user_id=user.pk, staff=True):
        ContentEntitlement.objects.filter(
            user=user,
            scope="material",
            target_id=offer.pk,
            source="token_unlock",
            revoked_at__isnull=True,
            expires_at__lte=timezone.now(),
        ).update(revoked_at=timezone.now(), revoked_reason="Replaced after expiry")
        entitlement = ContentEntitlement.objects.create(
            user=user,
            scope="material",
            target_id=offer.pk,
            source="token_unlock",
            source_ref=spend.pk if spend else None,
            source_ref_kind="token_spend" if spend else "",
            granted_at=timezone.now(),
        )
    if spend:
        spend.entitlement = entitlement
        spend.save(update_fields=["entitlement", "updated_at"])
    scope = {
        **deepcopy(scope),
        "component_ids": ids,
        "offer_id": str(offer.pk),
        "offer_version": offer.version,
        "tokens_paid": offer.token_price,
        **(
            {"token_pricing_agreement": offer.source_course.mapping_info["token_pricing_agreement"]}
            if offer.source_course.mapping_info.get("token_pricing_agreement")
            else {}
        ),
    }
    access = enrol_and_bind(
        user=user, course=offer.course, scope=scope, receipt_kind="token", receipt_id=entitlement.pk
    )
    return {
        "access_id": access.pk,
        "entitlement_id": entitlement.pk,
        "tokens_spent": offer.token_price,
        "balance": wallet.get_balance(user),
    }
