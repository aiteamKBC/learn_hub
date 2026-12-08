"""Resolve pinned local receipts before reading any purchased Source activity.

All parts of one Source module share the same local learning history. Buying
another part changes the allowed IDs; it does not reset attempts or copy lessons.
"""

from copy import deepcopy
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from apps.catalog.lms_models import LmsContentRevision, LmsCourse
from apps.catalog.lms_selection import IDENTITY_FIELDS, same_delivery
from core.errors import ServiceError

from .lms_models import LmsAccess
from .lms_sale_models import LmsSaleBinding


def dynamic(access):
    return bool((getattr(access, "entitlement_scope", None) or {}).get("commercial_partial"))


def hard_revoked(user_id, course_id, offer_id=None):
    from django.db.models import Q

    from apps.platform.models import ContentEntitlement

    target = Q(scope="course", target_id=course_id)
    if offer_id:
        target |= Q(scope="material", target_id=offer_id)
    return ContentEntitlement.objects.filter(
        target, user_id=user_id, source="admin_grant", revoked_at__isnull=False
    ).exists()


def assert_delivery(access, scope):
    saved = access.entitlement_scope
    # Dates can subsequently be amended through the existing audited staff flow.
    if any(str(saved.get(key) or "") != str(scope.get(key) or "") for key in IDENTITY_FIELDS[:5]):
        raise ServiceError(
            "delivery_conflict",
            "The purchased parts belong to a different delivery. Ask the course administrator to review this access.",
            status=409,
        )


def _base_full(access):
    base = access.entitlement_scope.get("base_full")
    if not base:
        return False
    from .lms_delivery import instant

    if base.get("expires_at") and instant(base["expires_at"]) <= timezone.now():
        return False
    if base.get("order_item_id"):
        from apps.commerce.models import OrderItem

        if not OrderItem.objects.filter(
            pk=base["order_item_id"],
            user_id=access.user_id,
            org_id=access.org_id,
            refunded_at__isnull=True,
            order__status__in=["paid", "partially_refunded"],
            lms_source_course_id=access.source_course_id,
        ).exists():
            return False
    if access.enrollment_id:
        from .services import _check_access

        if access.enrollment.status not in {"active", "completed"}:
            return False
        try:
            _check_access(access.enrollment)
        except ServiceError:
            return False
    return True


def _stage_selection(binding, now, purchases=None):
    from apps.commerce.instalments import add_months
    from apps.commerce.models import CourseInstalmentPurchase

    purchase = (
        purchases.get(binding.receipt_id)
        if purchases is not None
        else (
            CourseInstalmentPurchase.objects.filter(
                pk=binding.receipt_id,
                user_id=binding.user_id,
                org_id=binding.org_id,
                course_id=binding.enrollment.course_id,
                status__in=["active", "complete", "cancelled"],
            )
            .select_related("plan")
            .prefetch_related("instalments", "plan__stages")
            .first()
        )
    )
    if (
        not purchase
        or purchase.course_id != binding.enrollment.course_id
        or purchase.access_expires_at
        and purchase.access_expires_at <= now
    ):
        return set()
    if purchase.plan.lms_scope != binding.scope:
        return set()
    payments = {row.number: row for row in purchase.instalments.all()}
    if len(payments) == purchase.instalment_count and all(row.status == "paid" for row in payments.values()):
        return None
    allowed = set()
    for stage in purchase.plan.stages.all():
        # Only this purchase's payments count; a stage can have many purchasers.
        if not stage.instalment_numbers or not all(
            number in payments and payments[number].status == "paid" for number in stage.instalment_numbers
        ):
            continue
        if (
            purchase.early_release == "scheduled"
            and add_months(purchase.schedule_start, stage.release_month - 1) > now.date()
        ):
            continue
        allowed.update(stage.lecture_keys)
    return allowed


def _token_selection(binding, now, tokens=None):
    from apps.platform.models import ContentEntitlement

    full = binding.receipt_kind == "course_token"
    ent = (
        tokens.get(binding.receipt_id)
        if tokens is not None
        else ContentEntitlement.objects.filter(
            pk=binding.receipt_id,
            user_id=binding.user_id,
            org__isnull=True,
            scope="course" if full else "material",
            source="full_course_token_unlock" if full else "token_unlock",
            target_id=binding.enrollment.course_id if full else binding.scope.get("offer_id"),
            revoked_at__isnull=True,
        ).first()
    )
    if (
        not ent
        or ent.expires_at
        and ent.expires_at <= now
        or ent.scope != ("course" if full else "material")
        or ent.source != ("full_course_token_unlock" if full else "token_unlock")
        or str(ent.target_id) != str(binding.enrollment.course_id if full else binding.scope.get("offer_id"))
    ):
        return set()
    return None if full else set(binding.scope.get("component_ids") or [])


def _paid_selection(binding, access, now, paid_items=None):
    from apps.commerce.models import OrderItem

    item = (
        paid_items.get(binding.receipt_id)
        if paid_items is not None
        else (
            OrderItem.objects.select_related("order")
            .filter(
                pk=binding.receipt_id,
                user_id=binding.user_id,
                org_id=binding.org_id,
                course_id=binding.enrollment.course_id,
                order__user_id=binding.user_id,
                order__org_id=binding.org_id,
                order__status__in=["paid", "partially_refunded"],
                refunded_at__isnull=True,
                lms_source_course_id=access.source_course_id,
                lms_source_revision_id=access.revision_id,
            )
            .first()
        )
    )
    if not item or item.lms_scope.get("approved") is not True or not item.order.paid_at:
        return set()
    if item.lms_scope.get("purchase_kind") == "coaching_upgrade":
        return set()
    if item.course_id != binding.enrollment.course_id:
        return set()
    assert_delivery(access, item.lms_scope)
    from apps.catalog.access_duration import expires

    end = expires(item.order.paid_at, item.lms_scope)
    if end and end <= now:
        return set()
    return None


def selection(access, *, refresh=False):
    """None means full access; a set is the exact currently paid selection."""
    if not dynamic(access):
        return None
    if not refresh and hasattr(access, "_lms_paid_selection"):
        return access._lms_paid_selection
    if access.enrollment_id and hard_revoked(access.user_id, access.enrollment.course_id):
        return set()
    if _base_full(access):
        access._lms_paid_selection = None
        return None
    if access.enrollment_id:
        from apps.platform.access import _subscription_allows

        if _subscription_allows(access.user, access.enrollment.course_id, timezone.now()):
            access._lms_paid_selection = None
            return None
    allowed = set()
    bindings = list(LmsSaleBinding.objects.filter(access=access).select_related("enrollment"))
    from apps.commerce.models import CourseInstalmentPurchase, OrderItem
    from apps.platform.models import ContentEntitlement

    kinds = {
        kind: [row.receipt_id for row in bindings if row.receipt_kind == kind]
        for kind in ("instalment", "token", "course_token", "paid_order")
    }
    purchases = (
        {
            row.pk: row
            for row in CourseInstalmentPurchase.objects.filter(
                pk__in=kinds["instalment"],
                user_id=access.user_id,
                org_id=access.org_id,
                status__in=["active", "complete", "cancelled"],
            )
            .select_related("plan")
            .prefetch_related("instalments", "plan__stages")
        }
        if kinds["instalment"]
        else {}
    )
    tokens = (
        {
            row.pk: row
            for row in ContentEntitlement.objects.filter(
                pk__in=[*kinds["token"], *kinds["course_token"]],
                user_id=access.user_id,
                org__isnull=True,
                revoked_at__isnull=True,
            )
        }
        if kinds["token"] or kinds["course_token"]
        else {}
    )
    token_targets = [
        row.scope.get("offer_id")
        for row in bindings
        if row.receipt_kind == "token" and row.scope.get("offer_id")
    ]
    revoked_targets = (
        {
            str(value)
            for value in ContentEntitlement.objects.filter(
                user_id=access.user_id,
                scope="material",
                target_id__in=token_targets,
                source="admin_grant",
                revoked_at__isnull=False,
            ).values_list("target_id", flat=True)
        }
        if token_targets
        else set()
    )
    paid_items = (
        {
            row.pk: row
            for row in OrderItem.objects.filter(
                pk__in=kinds["paid_order"],
                user_id=access.user_id,
                org_id=access.org_id,
                order__user_id=access.user_id,
                order__org_id=access.org_id,
                order__status__in=["paid", "partially_refunded"],
                refunded_at__isnull=True,
                lms_source_course_id=access.source_course_id,
                lms_source_revision_id=access.revision_id,
            ).select_related("order")
        }
        if kinds["paid_order"]
        else {}
    )
    for binding in bindings:
        scope = binding.scope
        if (
            binding.user_id != access.user_id
            or binding.org_id != access.org_id
            or binding.enrollment_id != access.enrollment_id
            or scope.get("source_course_id") != str(access.source_course_id)
            or scope.get("source_revision_id") != str(access.revision_id)
            or scope.get("course_id") != str(binding.enrollment.course_id)
        ):
            continue
        assert_delivery(access, scope.get("delivery") or {})
        if binding.receipt_kind == "instalment":
            selected = _stage_selection(binding, timezone.now(), purchases)
        elif binding.receipt_kind in {"token", "course_token"}:
            if binding.receipt_kind == "token" and scope.get("offer_id") in revoked_targets:
                continue
            selected = _token_selection(binding, timezone.now(), tokens)
        elif binding.receipt_kind == "paid_order":
            selected = _paid_selection(binding, access, timezone.now(), paid_items)
        else:
            continue
        if selected is None:
            access._lms_paid_selection = None
            return None
        allowed.update(selected)
    access._lms_paid_selection = allowed
    return allowed


def assert_component(access, component_id, *, refresh=False):
    selected = selection(access, refresh=refresh)
    if selected is not None and component_id not in selected:
        raise ServiceError(
            "not_found", "This activity is not included in your purchased content.", status=404
        )


def other_paid_rights(enrollment_id):
    access = (
        LmsAccess.objects.filter(
            enrollment_id=enrollment_id, status="active", entitlement_scope__commercial_partial=True
        )
        .select_related("enrollment")
        .first()
    )
    if not access or access.enrollment.status in {"revoked", "superseded"}:
        return False
    try:
        return selection(access, refresh=True) != set()
    except ServiceError:
        return False


def ensure_compatible(*, user, scope, full_purchase=False, settled=False):
    """Run before charging: do not silently move existing history to another group."""
    if not settled and hard_revoked(user.pk, scope["course_id"]):
        raise ServiceError(
            "admin_revoked",
            "This course access needs administrator review before another purchase.",
            status=403,
        )
    rows = LmsAccess.objects.filter(
        user=user, org__isnull=True, source_course_id=scope["source_course_id"]
    ).select_related("enrollment")
    active = rows.filter(status="active").first()
    if active:
        assert_delivery(active, scope["delivery"])
        if not settled and not same_delivery(active.entitlement_scope, scope["delivery"]):
            raise ServiceError(
                "delivery_conflict",
                "The delivery dates changed. Ask the administrator to review your existing access before purchase.",
                status=409,
            )
        if active.enrollment_id and str(active.enrollment.course_id) != scope["course_id"]:
            raise ServiceError(
                "course_binding_changed",
                "This learner's existing course mapping needs administrator review.",
                status=409,
            )
        if full_purchase:
            from .lms_services import access_for

            try:
                owned = access_for(user, active.pk)
            except ServiceError as error:
                if error.status != 403:
                    raise
            else:
                if selection(owned) is None:
                    raise ServiceError(
                        "already_owned", "You already have full access to this LMS material.", status=409
                    )
    elif rows.exists():
        if not full_purchase or rows.filter(enrollment__status__in=["active", "completed"]).exists():
            raise ServiceError(
                "access_review",
                "Ask the course administrator to review the previous material access before another purchase.",
                status=409,
            )


@transaction.atomic
def attach(*, enrollment, receipt_kind, receipt_id, scope):
    """Only trusted payment services pass a validated, server-created scope here."""
    if scope.get("course_id") != str(enrollment.course_id) or enrollment.org_id is not None:
        raise ServiceError(
            "invalid_purchase_binding",
            "This purchase does not match its personal course enrolment.",
            status=409,
        )
    material = LmsCourse.objects.select_for_update().get(pk=UUID(scope["source_course_id"]))
    revision = LmsContentRevision.objects.get(pk=UUID(scope["source_revision_id"]), source_course=material)
    ensure_compatible(user=enrollment.user, scope=scope, settled=True)
    access = LmsAccess.objects.filter(
        user=enrollment.user, org__isnull=True, source_course=material, status="active"
    ).first()
    if access is None:
        access = LmsAccess.objects.create(
            user=enrollment.user,
            enrollment=enrollment,
            source_course=material,
            revision=revision,
            grant_key=f"source-parts:{enrollment.pk}",
            granted_at=timezone.now(),
            entitlement_scope={**deepcopy(scope["delivery"]), "commercial_partial": True, "base_full": None},
        )
    else:
        assert_delivery(access, scope["delivery"])
        saved = deepcopy(access.entitlement_scope)
        if not dynamic(access):
            saved["base_full"] = {
                "expires_at": access.access_expires_at.isoformat() if access.access_expires_at else None
            }
            if (
                access.enrollment_id
                and access.enrollment.source in {"purchase", "free"}
                and access.enrollment.source_ref
            ):
                saved["base_full"]["order_item_id"] = str(access.enrollment.source_ref)
        saved["commercial_partial"] = True
        access.entitlement_scope = saved
        if access.enrollment_id is None:
            access.enrollment = enrollment
        if access.enrollment_id != enrollment.pk or access.revision_id != revision.pk:
            raise ServiceError(
                "invalid_purchase_binding",
                "The existing material access needs administrator review.",
                status=409,
            )
        access.save(update_fields=["entitlement_scope", "enrollment", "updated_at"])
    binding, created = LmsSaleBinding.objects.get_or_create(
        receipt_kind=receipt_kind,
        receipt_id=receipt_id,
        defaults={
            "access": access,
            "enrollment": enrollment,
            "user": enrollment.user,
            "scope": deepcopy(scope),
        },
    )
    if not created and (binding.access_id != access.pk or binding.scope != scope):
        raise ServiceError(
            "idempotency_conflict", "This receipt is already bound to another content selection.", status=409
        )
    return access
