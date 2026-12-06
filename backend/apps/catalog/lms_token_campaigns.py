"""Published full-course token terms and transaction-time learner quotes."""

from datetime import datetime, timedelta
from uuid import uuid4

from django.db.models import Q, Sum
from django.utils import timezone

from core.errors import ServiceError

from .lms_offer_models import LmsTokenRedemption
from .lms_review import digest


def instant(value):
    return datetime.fromisoformat(value) if value else None


def audience(row, offer):
    kind = offer.get("audience")
    if not kind:
        return "", []
    from apps.identity.models import User
    from apps.learning.lms_models import LmsAccess

    key = kind + "_id"
    source_id = str(row.source_metadata.get(key) or "")
    if not source_id:
        raise ServiceError("audience_missing", "The LMS has no matching cohort or group for this delivery.")
    identity = f"{kind}:{source_id}"
    existing = row.mapping_info.get("token_campaign") or {}
    if existing.get("audience") == identity:
        if set(offer.get("roster") or []) != set(
            (row.mapping_info.get("token_policy", {}).get("offer") or {}).get("roster") or []
        ):
            raise ServiceError(
                "audience_frozen", "End and publish this offer before replacing its frozen roster."
            )
        return identity, existing["members"]
    roster = {email.strip().lower() for email in offer.get("roster", []) if email.strip()}
    if roster:
        users = list(User.objects.filter(is_active=True, email__in=roster).values_list("email", "pk"))
        if {email for email, _ in users} != roster:
            raise ServiceError(
                "unknown_learner", "Each roster address must match an active LearnHub account."
            )
        members = [str(pk) for _, pk in users]
    else:
        field = "entitlement_scope__" + key
        learners = LmsAccess.objects.filter(
            Q(**{field: source_id}) | Q(**{field: row.source_metadata[key]}),
            source_course__connection_id=row.connection_id,
            status="active",
            user__is_active=True,
        )
        learners = learners.filter(
            Q(access_expires_at__isnull=True) | Q(access_expires_at__gt=timezone.now())
        )
        members = [str(pk) for pk in learners.values_list("user_id", flat=True).distinct() if pk]
    return identity, sorted(set(members))


def offer_price(offer, regular):
    return offer["value"] if offer["mode"] == "price" else (regular * (100 - offer["value"]) + 99) // 100


def validate_offer(row, offer, regular):
    if (
        not regular
        or (offer["mode"] == "percent" and offer["value"] >= 100)
        or not 0 < offer_price(offer, regular) < regular
    ):
        raise ServiceError(
            "offer_price_invalid", "The offer must reduce the regular whole-course token price."
        )
    start, end = instant(offer.get("starts_at")), instant(offer.get("ends_at"))
    if (end and start and end <= start) or (end and offer.get("days")):
        raise ServiceError("offer_window_invalid", "Choose a later end date or a duration in days.")
    percent = offer.get("audience_percent")
    if bool(percent) != bool(offer.get("audience")) or (offer.get("roster") and not percent):
        raise ServiceError(
            "audience_invalid", "Choose a cohort or group with a percentage of eligible learners."
        )
    identity, members = audience(row, offer)
    cap = offer.get("first_buyers")
    if percent:
        quota = len(members) * percent // 100
        if not quota:
            raise ServiceError(
                "audience_empty", "The selected percentage allows no buyers. Review the roster or percentage."
            )
        cap = min(quota, cap) if cap else quota
    return identity, members, cap


def publish_terms(row, data, payload):
    policy = data.get("token_policy")
    if policy is None:
        return {}
    offer = policy.get("offer")
    previous = row.mapping_info.get("token_campaign") or {}
    campaign = None
    if offer:
        identity, members, cap = validate_offer(row, offer, data["full_course_tokens"])
        if previous and previous["audience"] != identity:
            raise ServiceError(
                "audience_frozen", "End and publish the existing offer before changing its audience."
            )
        start = instant(offer.get("starts_at")) or instant(previous.get("start")) or timezone.now()
        end = instant(offer.get("ends_at"))
        if offer.get("days"):
            end = start + timedelta(days=offer["days"])
        if end and end <= start:
            raise ServiceError("offer_window_invalid", "The offer must end after its start.")
        campaign = {
            "id": previous.get("id") or str(uuid4()),
            "start": start.isoformat(),
            "end": end.isoformat() if end else None,
            "audience": identity,
            "members": members,
            "cap": cap,
        }
    visible = {
        i["id"] for i in payload["components"] if not i.get("local_hidden") and not i.get("local_removed")
    }
    prices = {i["component_id"]: i["token_price"] for i in data["components"] if i["component_id"] in visible}
    return {
        "token_policy": policy,
        "token_campaign": campaign,
        "token_activity_prices": prices,
        "token_regular_price": data["full_course_tokens"],
        "token_pricing_agreement": digest([str(row.pk), data["full_course_tokens"], prices]),
        "token_terms_version": digest([data["full_course_tokens"], policy, campaign, prices]),
    }


def upgrade_credit(row, user, selected, delivery):
    from apps.commerce.models import TokenLedgerEntry, TokenSpend
    from apps.learning.lms_sale_models import LmsSaleBinding

    from .lms_selection import same_delivery

    if not selected or not user or not user.is_authenticated:
        return {}
    bindings = LmsSaleBinding.objects.filter(
        user=user,
        access__source_course=row,
        access__status="active",
        receipt_kind="token",
        enrollment__course_id=row.course_id,
    )
    receipt_ids = [
        b.receipt_id
        for b in bindings
        if same_delivery(b.scope.get("delivery", {}), delivery)
        and b.scope.get("token_pricing_agreement") == row.mapping_info.get("token_pricing_agreement")
        and set(b.scope.get("component_ids") or []) <= selected
    ]
    spends = list(
        TokenSpend.objects.filter(
            user=user,
            course_id=row.course_id,
            entitlement_id__in=receipt_ids,
            entitlement__revoked_at__isnull=True,
        ).filter(Q(entitlement__expires_at__isnull=True) | Q(entitlement__expires_at__gt=timezone.now()))
    )
    reversals = dict(
        TokenLedgerEntry.objects.filter(
            spend_id__in=[s.pk for s in spends], user=user, kind=TokenLedgerEntry.Kind.REFUND_REVERSAL
        )
        .values("spend_id")
        .annotate(total=Sum("amount"))
        .values_list("spend_id", "total")
    )
    return {
        str(s.pk): net
        for s in spends
        if (net := max(0, (s.paid_tokens_used or 0) - abs(reversals.get(s.pk, 0))))
    }


def quote(row, user=None, selected=(), *, delivery=None, now=None):
    regular = row.mapping_info.get("token_regular_price", row.course.full_course_token_price)
    policy = row.mapping_info.get("token_policy")
    if not policy or not regular:
        return None
    now = now or timezone.now()
    campaign = row.mapping_info.get("token_campaign")
    offer = policy.get("offer")
    price, remaining, available, end = regular, None, False, None
    if campaign and offer:
        end = instant(campaign["end"])
        buyers = LmsTokenRedemption.objects.filter(campaign_id=campaign["id"])
        if campaign["cap"] is not None:
            remaining = max(0, campaign["cap"] - buyers.count())
        eligible = not campaign["audience"] or str(getattr(user, "pk", "")) in campaign["members"]
        available = (
            eligible and instant(campaign["start"]) <= now and (end is None or now < end) and remaining != 0
        )
        if available and getattr(user, "is_authenticated", False) and buyers.filter(user=user).exists():
            available = False
        if available:
            price = offer_price(offer, regular)
    from apps.learning.lms_delivery import scope_for

    funding = upgrade_credit(row, user, selected, delivery if delivery is not None else scope_for(row))
    credit = sum(funding.values())
    payable = max(0, price - credit)
    remaining_prices = [
        v for k, v in row.mapping_info.get("token_activity_prices", {}).items() if k not in (selected or ())
    ]
    if credit and all(v is not None for v in remaining_prices):
        payable = min(payable, sum(remaining_prices))
    return {
        "regular": regular,
        "offer_price": price if available else None,
        "price": payable,
        "discount_percent": ((regular - price) * 10000 // regular) / 100,
        "upgrade_credit": price - payable,
        "remaining": remaining if available else None,
        "ends_at": end.isoformat() if available and end else None,
        "campaign_id": campaign["id"] if available else None,
        "eligible_spends": funding,
        "agreement": row.mapping_info.get("token_pricing_agreement"),
        "version": row.mapping_info["token_terms_version"],
    }
