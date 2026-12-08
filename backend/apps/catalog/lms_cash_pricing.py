"""Course review prices use the existing checkout, FX and promotion engines.

Drafts only contain configuration. Publication owns a separate tier per course,
so entering a price here cannot change another course's shared tier.
"""

from datetime import UTC, datetime
from uuid import uuid4

from django.db.models import OuterRef, Q, Subquery
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from core.errors import ServiceError

KEY = "review_cash_pricing"
NO_END = datetime(9999, 1, 1, tzinfo=UTC)
LIMIT = 10**9


def ownership(row):
    meta = row.mapping_info.get(KEY) or {}
    return meta if meta.get("course_id") == str(row.course_id) else {}


def owned_promotion(row, *, lock=False):
    from apps.commerce.models import Promotion

    identity = ownership(row).get("promotion_id")
    if not identity:
        return None
    query = Promotion.objects.select_for_update() if lock else Promotion.objects
    promo = query.filter(pk=identity, kind="campaign", code="").first()
    if not promo or promo.min_order_minor or promo.per_user_limit is not None:
        return None
    targets = list(promo.targets.values_list("target_type", "target_id", "segment"))
    # A campaign expanded in Promotions is no longer exclusively owned here.
    if targets != [("course", row.course_id, "")]:
        return None
    return promo


def configuration(row):
    """Fingerprint configuration, excluding counts changed by ordinary purchases."""
    from apps.commerce.models import CoursePrice, PriceTierAmount, RegionalPrice

    price = CoursePrice.objects.filter(course_id=row.course_id).first()
    tier_id = price.tier_id if price else None
    promo = owned_promotion(row)
    regional_scope = Q(course_id=row.course_id)
    if tier_id:
        regional_scope |= Q(tier_id=tier_id)
    return {
        "ownership": ownership(row),
        "amounts": list(
            PriceTierAmount.objects.filter(tier_id=tier_id)
            .order_by("currency_id")
            .values_list("currency_id", "amount_minor", "is_locked")
        )
        if tier_id
        else [],
        "regions": list(
            RegionalPrice.objects.filter(regional_scope)
            .order_by("country", "course_id", "tier_id")
            .values_list("course_id", "tier_id", "country", "currency_id", "amount_minor", "is_active")
        )
        if row.course_id
        else [],
        "promotion": {
            key: getattr(promo, key)
            for key in (
                "id",
                "percent_off",
                "starts_at",
                "ends_at",
                "max_redemptions",
                "is_active",
                "status",
                "min_order_minor",
                "per_user_limit",
            )
        }
        if promo
        else None,
    }


def initial(row):
    from apps.commerce.models import CoursePrice, PriceTierAmount, RegionalPrice

    price = CoursePrice.objects.filter(course_id=row.course_id).select_related("tier").first()
    tier = price.tier if price and price.tier_id else None
    amounts = list(PriceTierAmount.objects.filter(tier=tier)) if tier else []
    code = ownership(row).get("currency", "GBP")
    primary = next((a for a in amounts if a.currency_id == code), None)
    if code != "GBP" and not primary:
        code = "GBP"
    regions = {}
    if tier:
        for r in RegionalPrice.objects.filter(tier=tier, is_active=True).order_by("country"):
            regions[r.country] = r
    if row.course_id:
        for r in RegionalPrice.objects.filter(course_id=row.course_id, is_active=True).order_by("country"):
            regions[r.country] = r
    promo = owned_promotion(row)
    meta = ownership(row)
    extra = meta.get("coaching_extra_minor") if tier and meta.get("tier_id") == str(tier.pk) else None
    amount = (primary.amount_minor if primary else tier.gbp_minor) if tier else None
    if extra and amount is not None and amount > extra:
        amount -= extra
    else:
        extra = None
    return {
        "currency": code,
        "amount_minor": amount,
        "coaching_extra_minor": extra,
        "currency_prices": [
            {"currency": a.currency_id, "amount_minor": a.amount_minor}
            for a in sorted(amounts, key=lambda a: a.currency_id)
            if a.is_locked and a.currency_id != code
        ],
        "regional_prices": [
            {"country": country, "currency": r.currency_id, "amount_minor": r.amount_minor}
            for country, r in sorted(regions.items())
        ],
        "offer": {
            "percent_off": promo.percent_off,
            "starts_at": promo.starts_at.isoformat(),
            "ends_at": promo.ends_at.isoformat() if promo.ends_at < NO_END else None,
            "max_redemptions": promo.max_redemptions,
        }
        if promo and promo.is_active and promo.status != "draft"
        else None,
    }


def options(row):
    from apps.commerce.models import Currency, FxRate
    from apps.platform.services import get_setting

    currencies = []
    latest = FxRate.objects.filter(currency_id=OuterRef("code")).order_by("-rate_date")
    for currency in Currency.objects.filter(is_active=True).annotate(
        available_rate=Subquery(latest.values("rate")[:1])
    ):
        currencies.append(
            {
                "code": currency.code,
                "name": currency.name,
                "exponent": currency.exponent,
                "rate_available": currency.code == "GBP"
                or bool(currency.available_rate and currency.available_rate > 0),
            }
        )
    promo = owned_promotion(row)
    return {
        "currencies": currencies,
        "regional_enabled": bool(get_setting("pricing.regional_enabled")),
        "initial": initial(row),
        "offer_redeemed": promo.redeemed_count if promo else 0,
    }


def lock_configuration(row):
    """Coordinate publication with the existing global pricing editors."""
    from apps.commerce.models import CoursePrice, PriceTier, PriceTierAmount, RegionalPrice

    tier_id = CoursePrice.objects.filter(course_id=row.course_id).values_list("tier_id", flat=True).first()
    scope = Q(course_id=row.course_id)
    if tier_id:
        list(PriceTier.objects.select_for_update().filter(pk=tier_id))
        list(PriceTierAmount.objects.select_for_update().filter(tier_id=tier_id).order_by("id"))
        scope |= Q(tier_id=tier_id)
    list(RegionalPrice.objects.select_for_update().filter(scope).order_by("id"))
    promo = owned_promotion(row, lock=True)
    if promo:
        list(promo.targets.select_for_update().order_by("id"))


def _date(value):
    parsed = parse_datetime(value) if isinstance(value, str) else value
    if parsed is None or timezone.is_naive(parsed):
        raise ServiceError("invalid_offer_date", "Choose a valid offer date and time with a timezone.")
    return parsed


def validate(spec, *, publishing=False):
    from apps.commerce.models import Currency
    from apps.commerce.pricing import gbp_equivalent, latest_rate

    amounts = [{"currency": spec["currency"], "amount_minor": spec["amount_minor"]}]
    amounts += spec.get("currency_prices", []) + spec.get("regional_prices", [])
    codes = [p["currency"] for p in amounts]
    currencies = {c.code: c for c in Currency.objects.filter(code__in=codes, is_active=True)}
    rates = {}
    extra = spec.get("coaching_extra_minor")
    if extra is not None:
        if type(extra) is not int or not 1 <= extra <= LIMIT:
            raise ServiceError(
                "invalid_coaching_charge",
                "Enter a positive coaching charge, or include coaching at no extra charge.",
            )
        if spec["amount_minor"] is not None:
            amounts[0]["amount_minor"] += extra
    for item in amounts:
        code, amount = item["currency"], item["amount_minor"]
        if code not in currencies:
            raise ServiceError("bad_currency", f"Enable {code} in Pricing before using it here.")
        if code not in rates:
            rates[code] = latest_rate(code)
        rate = rates[code]
        if amount is None and item is amounts[0] and not publishing:
            continue
        if type(amount) is not int or not 1 <= amount <= LIMIT:
            raise ServiceError("price_required", "Enter a price greater than zero, or mark the course free.")
        if not 1 <= gbp_equivalent(amount, currencies[code].exponent, rate) <= LIMIT:
            raise ServiceError("invalid_price", "The price must be between GBP 0.01 and GBP 10,000,000.")
    overrides = [p["currency"] for p in spec.get("currency_prices", [])]
    if len(set(overrides)) != len(overrides) or spec["currency"] in overrides:
        raise ServiceError("duplicate_currency", "Enter only one course price for each currency.")
    countries = [r["country"] for r in spec.get("regional_prices", [])]
    if len(set(countries)) != len(countries) or any(
        len(country) != 2 or not country.isascii() or not country.isalpha() or not country.isupper()
        for country in countries
    ):
        raise ServiceError("invalid_country", "Choose each country once, using its two-letter country code.")
    offer = spec.get("offer")
    if offer:
        if type(offer["percent_off"]) is not int or not 1 <= offer["percent_off"] <= 95:
            raise ServiceError("invalid_discount", "Enter a discount from 1% to 95%.")
        count = offer.get("max_redemptions")
        if count is not None and (type(count) is not int or not 1 <= count <= LIMIT):
            raise ServiceError("invalid_offer_limit", "Enter a positive purchase limit.")
        if not offer.get("ends_at") and count is None:
            raise ServiceError("offer_limit_required", "Choose an offer end date, a purchase limit, or both.")
        start = _date(offer["starts_at"]) if offer.get("starts_at") else timezone.now()
        end = _date(offer["ends_at"]) if offer.get("ends_at") else NO_END
        if end <= start:
            raise ServiceError("invalid_offer_dates", "The offer must end after it starts.")
    return currencies


def apply(row, data):
    """Called inside the review publication transaction, after the course is locked."""
    from apps.commerce.models import CoursePrice, PriceTier, PriceTierAmount, Promotion, RegionalPrice
    from apps.commerce.pricing import gbp_equivalent, latest_rate, reprice_tier, set_tier_amount

    from .models import Course

    if data["cash_price"] == "free":
        promo = owned_promotion(row, lock=True)
        if promo:
            promo.is_active = False
            promo.save(update_fields=["is_active", "updated_at"])
        return None
    spec = data["pricing"]
    currencies = validate(spec, publishing=True)
    code = spec["currency"]
    primary_total = spec["amount_minor"] + (spec.get("coaching_extra_minor") or 0)
    gbp_minor = gbp_equivalent(primary_total, currencies[code].exponent, latest_rate(code))
    meta = ownership(row)
    previous = CoursePrice.objects.filter(course_id=row.course_id).select_related("tier").first()
    same_base = bool(previous and previous.tier_id and previous.tier.gbp_minor == gbp_minor)
    tier = PriceTier.objects.select_for_update().filter(pk=meta.get("tier_id")).first()
    shared = tier and (
        CoursePrice.objects.filter(tier=tier).exclude(course_id=row.course_id).exists()
        or Course.objects.filter(cash_price_tier=tier).exclude(pk=row.course_id).exists()
    )
    if not tier or shared or not previous or previous.tier_id != tier.pk:
        tier = PriceTier.objects.create(
            name=f"{row.title[:22]} {uuid4().hex[:16]}", gbp_minor=gbp_minor, is_template=False
        )
        # Preserve stable FX prices when only optional settings were edited.
        if previous and previous.tier_id and previous.tier.gbp_minor == gbp_minor:
            PriceTierAmount.objects.bulk_create(
                [
                    PriceTierAmount(
                        tier=tier,
                        currency_id=a.currency_id,
                        amount_minor=a.amount_minor,
                        is_locked=a.is_locked,
                        fx_rate=a.fx_rate,
                    )
                    for a in PriceTierAmount.objects.filter(tier_id=previous.tier_id)
                ]
            )
    changed_base = tier.gbp_minor != gbp_minor
    tier.gbp_minor, tier.is_active = gbp_minor, True
    tier.save(update_fields=["gbp_minor", "is_active", "updated_at"])
    explicit = {p["currency"]: p["amount_minor"] for p in spec.get("currency_prices", [])}
    explicit[code] = primary_total
    # Removing an override restores the platform's FX price, never a stale locked value.
    PriceTierAmount.objects.filter(tier=tier, is_locked=True).exclude(currency_id__in=explicit).delete()
    if changed_base:
        PriceTierAmount.objects.filter(tier=tier, is_locked=False).delete()
    for currency, amount in explicit.items():
        set_tier_amount(tier=tier, code=currency, amount_minor=amount)
    if not same_base:
        reprice_tier(tier)
    countries = []
    for regional in spec.get("regional_prices", []):
        countries.append(regional["country"])
        RegionalPrice.objects.update_or_create(
            course_id=row.course_id,
            country=regional["country"],
            defaults={
                "tier": None,
                "currency_id": regional["currency"],
                "amount_minor": regional["amount_minor"],
                "is_active": True,
            },
        )
    RegionalPrice.objects.filter(course_id=row.course_id).exclude(country__in=countries).update(
        is_active=False
    )
    # Inherited rules were copied to course rows. This tier is exclusively owned
    # now; leaving a tier rule active would make a removed country price return.
    RegionalPrice.objects.filter(tier=tier).update(is_active=False)
    promo = owned_promotion(row, lock=True)
    offer = spec.get("offer")
    if offer:
        if promo is None:
            promo = Promotion.objects.create(
                name=f"{row.title[:100]} offer",
                percent_off=offer["percent_off"],
                starts_at=_date(offer["starts_at"]) if offer.get("starts_at") else timezone.now(),
                ends_at=_date(offer["ends_at"]) if offer.get("ends_at") else NO_END,
            )
            promo.targets.create(target_type="course", target_id=row.course_id)
        promo.percent_off = offer["percent_off"]
        promo.starts_at = _date(offer["starts_at"]) if offer.get("starts_at") else promo.starts_at
        promo.ends_at = _date(offer["ends_at"]) if offer.get("ends_at") else NO_END
        promo.max_redemptions = offer.get("max_redemptions")
        promo.is_active, promo.status = True, Promotion.Status.ACTIVE
        promo.per_user_limit, promo.min_order_minor = None, 0
        promo.save(
            update_fields=[
                "percent_off",
                "starts_at",
                "ends_at",
                "max_redemptions",
                "is_active",
                "status",
                "per_user_limit",
                "min_order_minor",
                "updated_at",
            ]
        )
    elif promo:
        promo.is_active = False
        promo.save(update_fields=["is_active", "updated_at"])
    row.mapping_info = {
        **row.mapping_info,
        KEY: {
            "course_id": str(row.course_id),
            "tier_id": str(tier.pk),
            "currency": code,
            "promotion_id": str(promo.pk) if promo else None,
            **(
                {"coaching_extra_minor": spec["coaching_extra_minor"]}
                if spec.get("coaching_extra_minor")
                else {}
            ),
        },
    }
    return tier
