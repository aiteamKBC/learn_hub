"""B2C-05 — Token unlock: spend tokens to gain access to content.

Server-authoritative: the price is looked up on the server, never trusted from
the client. On success a ContentEntitlement row is created (source=token_unlock
or full_course_token_unlock) and the wallet is debited via wallet.spend_tokens().
"""

from __future__ import annotations

from uuid import UUID

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.platform.models import ContentEntitlement
from apps.platform.services import audit_request

from . import wallet


class AlreadyUnlocked(Exception):
    pass


class NoPriceSet(Exception):
    pass


@transaction.atomic
def unlock_lecture(*, user, lecture_id: UUID, actor=None, request=None) -> ContentEntitlement:
    from apps.catalog.models import Lecture

    lec = Lecture.objects.select_related("section__version__course").filter(pk=lecture_id).first()
    if lec is None:
        raise ValueError("Lecture not found.")

    if lec.token_price is None or lec.token_price <= 0:
        raise NoPriceSet("This lecture does not have a token price.")

    existing = (
        ContentEntitlement.objects.filter(
            user=user,
            scope=ContentEntitlement.Scope.LECTURE,
            target_id=lecture_id,
            revoked_at__isnull=True,
        )
        .filter(Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now()))
        .first()
    )
    if existing:
        raise AlreadyUnlocked("You already have access to this lecture.")

    course = lec.section.version.course
    course_id = course.id
    instructor_id = _instructor_id(course_id)

    spend = wallet.spend_tokens(
        user=user,
        scope="lecture",
        target_id=lecture_id,
        tokens=lec.token_price,
        course_id=course_id,
        instructor_id=instructor_id,
        actor=actor or user,
        request=request,
    )

    ent = ContentEntitlement.objects.create(
        user=user,
        scope=ContentEntitlement.Scope.LECTURE,
        target_id=lecture_id,
        source=ContentEntitlement.Source.TOKEN_UNLOCK,
        source_ref=spend.id,
        source_ref_kind="token_spend",
        granted_at=timezone.now(),
    )

    spend.entitlement = ent
    spend.save(update_fields=["entitlement", "updated_at"])

    if request:
        audit_request(
            request,
            "content.unlock",
            "lecture",
            str(lecture_id),
            {
                "tokens": lec.token_price,
                "spend_id": str(spend.id),
            },
        )

    return ent


@transaction.atomic
def unlock_material(*, user, material_id: UUID, actor=None, request=None) -> ContentEntitlement:
    from apps.catalog.models import LectureResource

    res = (
        LectureResource.objects.select_related("lecture__section__version__course")
        .filter(pk=material_id)
        .first()
    )
    if res is None:
        raise ValueError("Material not found.")

    if res.token_price is None or res.token_price <= 0:
        raise NoPriceSet("This material does not have a token price.")

    existing = (
        ContentEntitlement.objects.filter(
            user=user,
            scope=ContentEntitlement.Scope.MATERIAL,
            target_id=material_id,
            revoked_at__isnull=True,
        )
        .filter(Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now()))
        .first()
    )
    if existing:
        raise AlreadyUnlocked("You already have access to this material.")

    course = res.lecture.section.version.course
    course_id = course.id
    instructor_id = _instructor_id(course_id)

    spend = wallet.spend_tokens(
        user=user,
        scope="material",
        target_id=material_id,
        tokens=res.token_price,
        course_id=course_id,
        instructor_id=instructor_id,
        actor=actor or user,
        request=request,
    )

    ent = ContentEntitlement.objects.create(
        user=user,
        scope=ContentEntitlement.Scope.MATERIAL,
        target_id=material_id,
        source=ContentEntitlement.Source.TOKEN_UNLOCK,
        source_ref=spend.id,
        source_ref_kind="token_spend",
        granted_at=timezone.now(),
    )

    spend.entitlement = ent
    spend.save(update_fields=["entitlement", "updated_at"])

    if request:
        audit_request(
            request,
            "content.unlock",
            "material",
            str(material_id),
            {
                "tokens": res.token_price,
                "spend_id": str(spend.id),
            },
        )

    return ent


@transaction.atomic
def unlock_course(
    *, user, course_id: UUID, actor=None, request=None, expected_price=None, expected_version=None
) -> ContentEntitlement:
    from apps.catalog.access_duration import course_expiry
    from apps.catalog.models import Course

    from . import conversion

    course = Course.objects.select_related("cash_price_tier").filter(pk=course_id).first()
    if course is None:
        raise ValueError("Course not found.")

    from apps.catalog.lms_models import LmsCourse
    from apps.catalog.lms_selection import approved_scope
    from apps.catalog.lms_token_campaigns import quote
    from apps.learning.lms_sale_access import ensure_compatible
    from apps.learning.lms_token_sales import owned_access
    from core.errors import ServiceError

    sources = list(
        LmsCourse.objects.select_for_update()
        .filter(course_id=course_id)
        .filter(Q(is_public=True, archived_at__isnull=True) | Q(mapping_info__has_key="token_terms_version"))
        .order_by("pk")
    )
    lms_scope = approved_scope(course)
    terms = None
    if not lms_scope and any(source.mapping_info.get("token_policy") for source in sources):
        raise ServiceError("source_not_published", "This course has no available token delivery.", status=409)
    if lms_scope:
        ensure_compatible(user=user, scope=lms_scope, full_purchase=True)
        row = next((r for r in sources if str(r.pk) == lms_scope["source_course_id"]), None)
        if row and row.mapping_info.get("token_policy"):
            from apps.platform.access import resolve

            _, selected = owned_access(user, row.pk)
            if selected is None or resolve(user, "course", course.pk).allowed:
                raise AlreadyUnlocked("You already have full access to this course.")
            terms = quote(row, user, selected, delivery=lms_scope["delivery"])
            if not terms or expected_version != terms["version"] or expected_price is None:
                raise ServiceError(
                    "offer_changed", "Review the current full-course token offer before buying.", status=409
                )
    if terms:
        token_price = terms["price"]
    else:
        try:
            token_price = conversion.course_token_price(course)
        except conversion.NoTokenRate as exc:
            raise NoPriceSet(str(exc)) from exc
    if token_price is None or (token_price <= 0 and not terms):
        raise NoPriceSet("This course does not have a full-course token price.")
    if expected_price is not None and expected_price != token_price:
        raise ServiceError(
            "offer_changed", "The full course token price changed. Refresh it before unlocking.", status=409
        )

    existing = (
        ContentEntitlement.objects.filter(
            user=user,
            scope=ContentEntitlement.Scope.COURSE,
            target_id=course_id,
            source=ContentEntitlement.Source.FULL_COURSE_TOKEN_UNLOCK,
            revoked_at__isnull=True,
        )
        .filter(Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now()))
        .first()
    )
    if existing:
        raise AlreadyUnlocked("You already have full access to this course.")

    instructor_id = _instructor_id(course_id)

    spend = (
        wallet.spend_tokens(
            user=user,
            scope="course",
            target_id=course_id,
            tokens=token_price,
            course_id=course_id,
            instructor_id=instructor_id,
            actor=actor or user,
            request=request,
        )
        if token_price
        else None
    )

    from core.tenancy import tenant_context

    with tenant_context(user_id=user.pk, staff=True):
        ContentEntitlement.objects.filter(
            user=user,
            scope="course",
            target_id=course_id,
            source="full_course_token_unlock",
            revoked_at__isnull=True,
            expires_at__lte=timezone.now(),
        ).update(revoked_at=timezone.now(), revoked_reason="Replaced after expiry")
        ent = ContentEntitlement.objects.create(
            user=user,
            scope=ContentEntitlement.Scope.COURSE,
            target_id=course_id,
            source=ContentEntitlement.Source.FULL_COURSE_TOKEN_UNLOCK,
            source_ref=spend.id if spend else None,
            source_ref_kind="token_spend" if spend else "",
            granted_at=timezone.now(),
            expires_at=course_expiry(course, timezone.now()),
        )

    if spend:
        spend.entitlement = ent
        spend.save(update_fields=["entitlement", "updated_at"])
    if terms:
        from apps.catalog.lms_offer_models import LmsTokenRedemption

        lms_scope["token_quote"] = terms
        if spend and terms["campaign_id"]:
            LmsTokenRedemption.objects.create(
                campaign_id=terms["campaign_id"], user=user, entitlement_id=ent.pk
            )

    if lms_scope:
        from apps.learning.lms_token_sales import enrol_and_bind

        enrol_and_bind(
            user=user, course=course, scope=lms_scope, receipt_kind="course_token", receipt_id=ent.pk
        )

    if request:
        audit_request(
            request,
            "content.unlock",
            "course",
            str(course_id),
            {
                "tokens": token_price,
                "spend_id": str(spend.id) if spend else None,
            },
        )

    return ent


def _instructor_id(course_id):
    from apps.catalog.models import CourseInstructor

    ci = CourseInstructor.objects.filter(course_id=course_id).order_by("position").first()
    return ci.user_id if ci else None
