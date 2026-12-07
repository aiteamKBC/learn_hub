"""Local review drafts and atomic publication; curriculum remains authoritative in LMS."""

import hashlib
import json
import math
from collections import Counter
from copy import deepcopy
from datetime import date
from uuid import UUID

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from core import html
from core.errors import ServiceError

from .lms_models import LmsCourse
from .lms_offer_models import LmsTokenOffer

FIELDS = (
    "title",
    "caption",
    "overview",
    "image_url",
    "lecturer_name",
    "lecturer_image_url",
    "group_label",
    "delivery_kind",
    "course_id",
    "programme_id",
    "category_id",
    "featured",
    "sort_order",
)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def listing(source_id, *, lock=False):
    query = (
        LmsCourse.objects.select_for_update()
        if lock
        else LmsCourse.objects.select_related("connection", "latest_revision", "course")
    )
    return get_object_or_404(query, pk=source_id)


def outline(row, *, refresh=False):
    from apps.learning.lms_services import content_outline

    from .lms_overrides import apply_outline, raw_outline

    if not row.latest_revision or not row.source_present:
        raise ServiceError("source_unavailable", "This course is unavailable from the LMS.", status=409)
    if row.mapping_info.get("review_workspace", {}).get("pending_content") is not None:
        return apply_outline(row, raw_outline(row, refresh=refresh), draft=True)
    return content_outline(row, row.latest_revision, refresh=refresh)


def duration(component):
    settings = component.get("settings") or {}
    for key, multiplier in (("durationSeconds", 1), ("durationMinutes", 60)):
        try:
            number = float(settings.get(key) or 0) * multiplier
            if math.isfinite(number) and 0 < number <= 7 * 86400:
                return round(number)
        except (ValueError, TypeError):
            pass
    return None


def curriculum_fingerprint(payload):
    return digest(
        {
            "module": payload.get("module"),
            "components": [
                {key: value for key, value in component.items() if key not in {"assets", "description"}}
                for component in payload["components"]
            ],
            "weeks": payload["weeks"],
        }
    )


def presentation(row):
    result = {field: getattr(row, field) for field in FIELDS}
    for field in ("course_id", "programme_id", "category_id"):
        result[field] = str(result[field]) if result[field] else None
    result["title"] = result["title"] or html.plain(row.source_title, 160)
    from .lms_course_setup import current

    result["tutor_id"] = row.mapping_info.get("tutor_id")
    result["setup"] = current(row)
    return result


def offers(row):
    return list(LmsTokenOffer.objects.filter(source_course=row).order_by("-is_active", "-updated_at", "-id"))


def signature(row, rows=None, *, legacy=False):
    from apps.commerce.models import CoursePrice

    from . import lms_cash_pricing

    price = (
        CoursePrice.objects.filter(course_id=row.course_id)
        .values("is_free", "tier_id", "tier__gbp_minor", "tier__is_active")
        .first()
    )
    course = row.course if row.course_id else None
    return digest(
        {
            "presentation": presentation(row),
            "price": price,
            **({"cash_configuration": lms_cash_pricing.configuration(row)} if not legacy else {}),
            "tokens": course.full_course_token_price if course else None,
            **(
                {"token_terms": row.mapping_info["token_terms_version"]}
                if row.mapping_info.get("token_terms_version")
                else {}
            ),
            "cash_tier": course.cash_price_tier_id if course else None,
            "content_overrides": row.mapping_info.get("content_overrides"),
            "visibility": (
                row.is_public,
                bool(row.archived_at),
                row.source_present,
                row.published_revision_id,
            ),
            "offers": [
                (r.pk, r.version, r.course_id, r.component_ids, r.token_price, r.is_active)
                for r in (rows if rows is not None else offers(row))
            ],
        }
    )


def matches_signature(row, expected, rows=None, *, current=None):
    """Old saved reviews remain usable when only the fingerprint format changed."""
    return expected == (current or signature(row, rows)) or (
        not row.mapping_info.get("review_cash_pricing") and expected == signature(row, rows, legacy=True)
    )


def merge_saved(data, baseline, current, automatic=()):
    """Keep reviewed edits while following unrelated catalogue changes."""
    conflicts = []

    def choose(label, draft, old, now):
        if draft == old:
            return deepcopy(now)
        if now != old and now != draft and label not in automatic:
            conflicts.append(label)
        return deepcopy(draft)

    result = deepcopy(data)
    for field in (*FIELDS, "tutor_id", "setup"):
        result["presentation"][field] = choose(
            field,
            data["presentation"].get(field),
            baseline["presentation"].get(field),
            current["presentation"].get(field),
        )
    for field in ("full_course_tokens", "bundles", "stage_payment_plan"):
        result[field] = choose(field, data.get(field), baseline.get(field), current.get(field))
    cash = choose(
        "cash_price",
        [data["cash_price"], data.get("cash_price_minor")],
        [baseline["cash_price"], baseline.get("cash_price_minor")],
        [current["cash_price"], current.get("cash_price_minor")],
    )
    result["cash_price"], result["cash_price_minor"] = cash
    result["pricing"] = choose(
        "pricing", data.get("pricing"), baseline.get("pricing"), current.get("pricing")
    )
    result["token_policy"] = choose(
        "token_policy", data.get("token_policy"), baseline.get("token_policy"), current.get("token_policy")
    )
    previous = {item["component_id"]: item for item in baseline["components"]}
    wanted = {item["component_id"]: item for item in data["components"]}
    result["components"] = []
    for item in current["components"]:
        identity = item["component_id"]
        if identity in wanted and identity in previous:
            merged = {"component_id": identity}
            for field in ("token_price", "estimated_minutes"):
                merged[field] = choose(
                    identity + ":" + field, wanted[identity][field], previous[identity][field], item[field]
                )
            result["components"].append(merged)
        else:
            result["components"].append(deepcopy(wanted.get(identity, item)))
    return result, conflicts


def current_data(row, payload, rows):
    from apps.commerce.models import CoursePrice

    from . import lms_cash_pricing

    single, bundles = {}, []
    managed = set(row.mapping_info.get("review_offer_ids", []))
    for offer in rows:
        if not offer.is_active and str(offer.pk) not in managed:
            continue
        if len(offer.component_ids) == 1:
            single.setdefault(offer.component_ids[0], offer)
        else:
            bundles.append(
                {
                    "offer_id": str(offer.pk),
                    "version": offer.version,
                    "title": offer.title,
                    "component_ids": offer.component_ids,
                    "token_price": offer.token_price,
                    "enabled": offer.is_active,
                }
            )
    estimates = row.mapping_info.get("review_estimates", {})
    price = CoursePrice.objects.filter(course_id=row.course_id).select_related("tier").first()
    order = {identity: index for index, identity in enumerate(row.mapping_info.get("review_offer_ids", []))}
    bundles.sort(key=lambda b: order.get(b["offer_id"], len(order)))
    manual = bool(
        price and price.tier_id and lms_cash_pricing.ownership(row).get("tier_id") == str(price.tier_id)
    )
    return {
        "presentation": presentation(row),
        "cash_price": "free"
        if price and price.is_free
        else "manual"
        if manual
        else str(price.tier_id)
        if price and price.tier_id
        else "",
        "cash_price_minor": 0
        if price and price.is_free
        else price.tier.gbp_minor
        if price and price.tier_id
        else None,
        "pricing": lms_cash_pricing.initial(row) if manual else None,
        "full_course_tokens": row.mapping_info.get(
            "token_regular_price", row.course.full_course_token_price if row.course_id else None
        ),
        "token_policy": row.mapping_info.get("token_policy"),
        "components": [
            {
                "component_id": c["id"],
                "token_price": single[c["id"]].token_price
                if c["id"] in single
                and single[c["id"]].is_active
                and not c.get("local_hidden")
                and not c.get("local_removed")
                else None,
                "estimated_minutes": estimates.get(c["id"]),
            }
            for c in payload["components"]
        ],
        "bundles": bundles,
    }


def workspace(row):
    from .lms_overrides import describe, raw_outline
    from .lms_tariffs import pricing_kind

    payload = outline(row)
    rows = offers(row)
    initial = current_data(row, payload, rows)
    saved = row.mapping_info.get("review_workspace") or {}
    source_hash = curriculum_fingerprint(raw_outline(row))
    current_signature = signature(row, rows)
    draft = deepcopy(saved.get("data") or initial)
    if not saved.get("data") and not row.published_revision_id:
        from .lms_defaults import initial_draft

        draft = initial_draft(row, initial, payload)
    if not draft["presentation"].get("setup"):
        draft["presentation"]["setup"] = initial["presentation"]["setup"]
    conflicts = []
    catalogue_changed = not matches_signature(
        row, saved.get("base_signature", current_signature), rows, current=current_signature
    )
    stale = catalogue_changed
    if stale and saved.get("base_data"):
        automatic = {"title", "overview", "image_url", "lecturer_name", "group_label", "delivery_kind"} - set(
            row.manual_fields
        )
        draft, conflicts = merge_saved(draft, saved["base_data"], initial, automatic)
        stale = bool(conflicts)
    known = {c["id"] for c in payload["components"]}
    prices = {c["component_id"]: c for c in draft["components"]}
    draft["components"] = [
        prices.get(c["id"], {"component_id": c["id"], "token_price": None, "estimated_minutes": None})
        for c in payload["components"]
    ]
    invisible = {c["id"] for c in payload["components"] if c.get("local_hidden") or c.get("local_removed")}
    for component in draft["components"]:
        if component["component_id"] in invisible:
            component["token_price"] = None
    return {
        "version": saved.get("version", 0),
        "base_signature": saved.get("base_signature", current_signature) if stale else current_signature,
        "source_fingerprint": source_hash,
        "saved_at": saved.get("saved_at"),
        "published_at": saved.get("published_at"),
        "is_public": row.is_public,
        "stale": stale,
        "catalogue_changed": catalogue_changed,
        "source_changed": bool(
            saved.get("source_fingerprint") and saved["source_fingerprint"] != source_hash
        ),
        "data": draft,
        "current": initial,
        "weeks": [
            {
                "id": w["id"],
                "title": html.plain(w["title"]),
                "component_count": sum(c["week_id"] == w["id"] for c in payload["components"]),
                "origin": w.get("origin", "lms"),
            }
            for w in payload["weeks"]
        ],
        "activity_count": len(payload["components"]),
        "activities": [
            {
                "id": c["id"],
                "week_id": c["week_id"],
                "title": html.plain(c["title"]),
                "kind": c["type"],
                "pricing_kind": pricing_kind(c),
                "duration_seconds": duration(c),
                "question_count": int((c.get("quiz_summary") or {}).get("question_count") or 0),
                "asset_count": len(c.get("assets", [])),
                "hidden": bool(c.get("local_hidden")),
                "removed": bool(c.get("local_removed")),
                "origin": c.get("origin", "lms"),
            }
            for c in payload["components"]
        ],
        "counts": dict(Counter(c["type"] for c in payload["components"])),
        "retired_draft_components": len(set(prices) - known),
        "content_rules": describe(row),
    }


def cash_total(data):
    """Return the primary checkout currency and amount in minor units."""
    if data.get("cash_price") == "manual":
        pricing = data.get("pricing") or {}
        amount = pricing.get("amount_minor")
        if amount is None:
            return pricing.get("currency", "GBP"), None
        return pricing.get("currency", "GBP"), amount + (pricing.get("coaching_extra_minor") or 0)
    if data.get("cash_price") == "free":
        return "GBP", 0
    return "GBP", data.get("cash_price_minor")


def validate_data(data, payload):
    from .lms_selection import validate_ids
    from .lms_tutors import validate as validate_tutor

    validate_tutor(data["presentation"].get("tutor_id"))
    if data["presentation"].get("setup"):
        from .lms_course_setup import validate

        validate(data["presentation"]["setup"], data["presentation"].get("tutor_id"))
    if (data.get("pricing") or {}).get("coaching_extra_minor") is not None:
        from .lms_course_setup import coaching_included

        if not coaching_included(data["presentation"].get("setup") or {}):
            raise ServiceError("coaching_not_included", "Include coaching before adding a coaching charge.")
    known = {c["id"] for c in payload["components"]}
    if not html.plain(data["presentation"]["title"], 160).strip():
        raise ServiceError("title_required", "Enter a course title.")
    if data["cash_price"] == "manual":
        from .lms_cash_pricing import validate

        if not data.get("pricing"):
            raise ServiceError("price_required", "Enter the course price.")
        validate(data["pricing"])
    elif data["cash_price"] not in {"free", ""}:
        try:
            UUID(data["cash_price"])
        except (ValueError, TypeError):
            raise ServiceError("invalid_price", "Choose a valid course price.") from None
        from apps.commerce.models import PriceTier

        tier = PriceTier.objects.filter(pk=data["cash_price"], is_active=True).first()
        if not tier or data.get("cash_price_minor") != tier.gbp_minor:
            raise ServiceError(
                "price_changed", "The selected price changed. Refresh prices and choose it again.", status=409
            )
    if data["presentation"]["delivery_kind"] not in LmsCourse.DeliveryKind.values:
        raise ServiceError("invalid_delivery", "Choose a valid delivery type.")
    ids = [c["component_id"] for c in data["components"]]
    if len(set(ids)) != len(ids) or set(ids) != known:
        raise ServiceError(
            "curriculum_changed", "The activity list changed. Reload and review the current list.", status=409
        )
    bundle_ids = []
    for bundle in data["bundles"]:
        if (
            type(bundle["token_price"]) is not int
            or not 0 <= bundle["token_price"] <= 1000000000
            or (bundle["enabled"] and bundle["token_price"] < 1)
        ):
            raise ServiceError(
                "stage_price_required", "Set a positive token price before enabling separate stage sales."
            )
        if not html.plain(bundle["title"], 160).strip():
            raise ServiceError("stage_title_required", "Give every stage a title.")
        if len(bundle["component_ids"]) < 2:
            raise ServiceError("stage_selection_required", "Choose at least two activities for a stage.")
        validate_ids(bundle["component_ids"], payload, allow_hidden=not bundle["enabled"])
        if bundle["enabled"] and any(
            c["id"] in bundle["component_ids"] and (c.get("local_hidden") or c.get("local_removed"))
            for c in payload["components"]
        ):
            raise ServiceError(
                "hidden_stage_activity", "Remove hidden activities from a stage before offering it."
            )
        if bundle.get("offer_id"):
            bundle_ids.append(bundle["offer_id"])
    if len(set(bundle_ids)) != len(bundle_ids):
        raise ServiceError("duplicate_offer", "Each saved stage can appear only once.")
    plan = data.get("stage_payment_plan")
    if plan and plan.get("enabled"):
        _, total_minor = cash_total(data)
        if not total_minor:
            raise ServiceError("instalment_price_required", "Set a paid whole-course cash price first.")
        if not data["bundles"] or len(data["bundles"]) > 120:
            raise ServiceError(
                "instalment_stages_required", "Create between 1 and 120 stages for instalments."
            )
        if total_minor < len(data["bundles"]):
            raise ServiceError(
                "instalment_amount_too_small",
                "The course price must cover at least one minor currency unit per stage.",
            )
        try:
            date.fromisoformat(plan.get("schedule_start", ""))
        except (TypeError, ValueError):
            raise ServiceError("instalment_start_required", "Choose the first payment date.") from None
        visible_ids = {
            c["id"] for c in payload["components"] if not c.get("local_hidden") and not c.get("local_removed")
        }
        assigned = [identity for bundle in data["bundles"] for identity in bundle["component_ids"]]
        if len(assigned) != len(visible_ids) or set(assigned) != visible_ids:
            raise ServiceError(
                "instalment_stage_mapping", "Assign every visible course activity to exactly one stage."
            )


def check_version(row, expected):
    saved = row.mapping_info.get("review_workspace") or {}
    if saved.get("version", 0) != expected:
        raise ServiceError(
            "draft_changed", "Another review saved this draft. Reload before saving.", status=409
        )
    return saved


@transaction.atomic
def save_draft(
    *, source_id, expected_version, base_signature, source_fingerprint, data, partial_prices=False
):
    from .lms_overrides import raw_outline

    row = listing(source_id, lock=True)
    previous = check_version(row, expected_version)
    payload = outline(row)
    if partial_prices:
        state = workspace(row)
        wanted = {item["component_id"]: item for item in data["components"]}
        known = {item["component_id"] for item in state["data"]["components"]}
        if len(wanted) != len(data["components"]) or set(wanted) - known:
            raise ServiceError("invalid_activity", "Choose current course activities.")
        data = {
            **data,
            "components": [wanted.get(item["component_id"], item) for item in state["data"]["components"]],
            "bundles": state["data"]["bundles"],
        }
    from .lms_tariffs import apply_review

    if data.get("token_policy") is None:
        data["token_policy"] = (previous.get("data") or {}).get("token_policy") or row.mapping_info.get(
            "token_policy"
        )
    apply_review(row, data, payload)
    validate_data(data, payload)
    if (
        not matches_signature(row, base_signature)
        or curriculum_fingerprint(raw_outline(row)) != source_fingerprint
    ):
        raise ServiceError(
            "review_changed", "The course or its content changed. Reload before saving.", status=409
        )
    saved = {
        **previous,
        "version": expected_version + 1,
        "base_signature": base_signature,
        "source_fingerprint": source_fingerprint,
        "data": data,
        "base_data": current_data(row, payload, offers(row)),
        "base_visibility": row.is_public,
        "saved_at": timezone.now().isoformat(),
    }
    row.mapping_info = {**row.mapping_info, "review_workspace": saved}
    row.save(update_fields=["mapping_info", "updated_at"])
    return workspace(row)


@transaction.atomic
def discard_draft(*, source_id, expected_version):
    row = listing(source_id, lock=True)
    check_version(row, expected_version)
    row.mapping_info = {**row.mapping_info, "review_workspace": {"version": expected_version + 1}}
    row.save(update_fields=["mapping_info", "updated_at"])
    return workspace(row)


def _apply_offers(row, data, payload):
    from .lms_offers import write_reviewed

    existing = offers(row)
    singles = {}
    for offer in existing:
        if len(offer.component_ids) == 1 and offer.component_ids[0] not in singles:
            if offer.is_active or str(offer.pk) in row.mapping_info.get("review_offer_ids", []):
                singles[offer.component_ids[0]] = offer
    by_id = {str(o.pk): o for o in existing}
    titles = {c["id"]: html.plain(c["title"], 160) for c in payload["components"]}
    managed = []

    def save(offer, title, ids, price, active):
        if offer and (
            offer.course_id,
            offer.title,
            sorted(offer.component_ids),
            offer.token_price,
            offer.is_active,
        ) == (row.course_id, title, sorted(ids), price, active):
            return offer
        return write_reviewed(
            material=row,
            offer_id=offer.pk if offer else None,
            expected_version=offer.version if offer else 0,
            title=title,
            ids=sorted(ids),
            token_price=price,
            is_active=active,
        )

    # New single-activity offers are created in one batch. A first publication can create
    # an offer for every activity (1,000+); one round trip each took several minutes and
    # held the course locked long enough to deadlock with the scheduled LMS refresh.
    from .lms_offer_models import LmsTokenOffer

    created = []
    for component in data["components"]:
        key, price = component["component_id"], component["token_price"]
        old = singles.get(key)
        if old is None and price is not None:
            created.append(
                LmsTokenOffer(
                    source_course=row,
                    course=row.course,
                    title=titles[key],
                    component_ids=[key],
                    token_price=price,
                    is_active=True,
                    version=1,
                )
            )
        elif old:
            offer = save(
                old, titles[key], [key], price if price is not None else old.token_price, price is not None
            )
            managed.append(str(offer.pk))
    if created:
        from .cache import bump

        managed.extend(str(offer.pk) for offer in LmsTokenOffer.objects.bulk_create(created, batch_size=500))
        bump()  # bulk_create sends no save signals, so clear the catalogue cache here
    for bundle in data["bundles"]:
        old = by_id.get(bundle.get("offer_id"))
        if bundle.get("offer_id") and (not old or old.version != bundle["version"]):
            raise ServiceError(
                "offer_changed", "A stage price changed. Reload before publishing.", status=409
            )
        if old and old in singles.values():
            raise ServiceError("duplicate_offer", "A component price cannot also be edited as a stage.")
        offer = save(
            old,
            html.plain(bundle["title"], 160),
            bundle["component_ids"],
            bundle["token_price"],
            bundle["enabled"],
        )
        managed.append(str(offer.pk))
    # Publish the reviewed activity prices/stages, retiring superseded offers.
    # Their purchased identities and historical rights remain unchanged.
    wanted = {bundle.get("offer_id") for bundle in data["bundles"]}
    for old in existing:
        if old.is_active and old not in singles.values() and str(old.pk) not in wanted:
            old.is_active, old.version = False, old.version + 1
            old.save(update_fields=["is_active", "version", "updated_at"])
    return managed


@transaction.atomic
def publish(*, source_id, expected_version, actor, reason, request=None, allow_unresolved_warnings=False):
    from apps.commerce import pricing_service
    from apps.commerce.models import CoursePrice, PriceTier

    from . import lms_management
    from .lms_overrides import raw_outline

    row = listing(source_id, lock=True)
    saved = check_version(row, expected_version)
    if not saved.get("data"):
        raise ServiceError("draft_required", "Save the reviewed course before publishing.", status=409)
    from .models import Course

    course_ids = {
        identity for identity in (row.course_id, saved["data"]["presentation"].get("course_id")) if identity
    }
    locked_courses = list(Course.objects.select_for_update().filter(pk__in=course_ids).order_by("id"))
    for course in locked_courses:
        if course.pk == row.course_id:
            row.course = course
    list(CoursePrice.objects.select_for_update().filter(course_id__in=course_ids).order_by("course_id"))
    list(LmsTokenOffer.objects.select_for_update().filter(source_course=row).order_by("id"))
    price_id = saved["data"]["cash_price"]
    if price_id not in {"", "free", "manual"}:
        list(PriceTier.objects.select_for_update().filter(pk=price_id))
    from .lms_cash_pricing import lock_configuration

    lock_configuration(row)
    if not matches_signature(row, saved["base_signature"]):
        raise ServiceError(
            "review_changed", "The published course or prices changed. Reload before publishing.", status=409
        )
    payload = outline(row, refresh=True)
    if curriculum_fingerprint(raw_outline(row, refresh=True)) != saved["source_fingerprint"]:
        raise ServiceError(
            "curriculum_changed", "The LMS content changed. Review it before publishing.", status=409
        )
    from .lms_tariffs import apply_review
    from .lms_token_campaigns import publish_terms

    data = deepcopy(saved["data"])
    apply_review(row, data, payload, publishing=True, allow_unreviewed=allow_unresolved_warnings)
    terms = publish_terms(row, data, payload)
    validate_data(data, payload)
    from .lms_course_setup import publication_issues

    issues = publication_issues(data["presentation"])
    if issues and not allow_unresolved_warnings:
        raise ServiceError(
            "home_setup_incomplete"
            if any(i.startswith("home_") for i in issues)
            else "teaching_team_incomplete",
            "Complete the course details and teaching team before publication.",
            status=409,
            details={"issues": issues},
        )
    if "pending_content" in saved:
        row.mapping_info = {**row.mapping_info, "content_overrides": saved["pending_content"]}
    before = presentation(row)
    from .lms_defaults import proposals

    suggested = proposals(row, current_data(row, payload, offers(row)), payload)
    original_manual = set(row.manual_fields)
    changes = {key: value for key, value in data["presentation"].items() if value != before[key]}
    changes["delivery_kind"] = data["presentation"]["delivery_kind"]
    tutor_id = changes.pop("tutor_id", data["presentation"].get("tutor_id"))
    setup = changes.pop("setup", data["presentation"].get("setup"))
    lms_management.update(row, changes)
    for field in suggested["fields"]:
        if (
            field in FIELDS
            and field not in original_manual
            and data["presentation"].get(field) == suggested["data"]["presentation"].get(field)
        ):
            row.manual_fields = [key for key in row.manual_fields if key != field]
    row.save(update_fields=["manual_fields"])
    from .lms_tutors import assign

    assign(row, tutor_id)
    if setup:
        from .lms_course_setup import apply

        apply(row, setup)
    if not row.course_id:
        raise ServiceError(
            "course_mapping_required", "Choose a catalogue course before publishing.", status=409
        )
    if row.course.owner_org_id:
        raise ServiceError(
            "personal_course_required", "Choose a personal catalogue course for these prices.", status=409
        )
    tier = None
    if data["cash_price"] in {"free", "manual"}:
        from .lms_cash_pricing import apply as apply_cash_pricing

        tier = apply_cash_pricing(row, data)
    else:
        tier = (
            get_object_or_404(PriceTier, pk=data["cash_price"], is_active=True)
            if data["cash_price"]
            else None
        )
        if tier is None:
            raise ServiceError("price_required", "Choose the full course price or mark it free.", status=409)
    CoursePrice.objects.update_or_create(course=row.course, defaults={"is_free": tier is None, "tier": tier})
    row.course.is_free = tier is None
    row.course.save(update_fields=["is_free", "updated_at"])
    # Source activity prices are independent of the whole-course price. Cash
    # checkout retains CoursePrice; the explicitly reviewed token price is audited.
    pricing_service.set_course_price(
        row.course,
        price_tier=pricing_service.UNSET if terms else None,
        full_course_token_price=data["full_course_tokens"],
        actor=actor,
        reason=reason,
        allow_override=True,
        reviewed_lms_policy=bool(terms),
        request=request,
    )
    if terms and terms["token_terms_version"] != row.mapping_info.get("token_terms_version"):
        from apps.platform.services import audit

        policy = terms["token_policy"]
        offer = policy.get("offer") or {}
        campaign = terms.get("token_campaign") or {}
        audit(
            "course.token_terms.published",
            "lms_token_terms",
            str(row.pk),
            actor_id=actor.pk,
            data={
                "reason": policy.get("review_reason") or reason,
                "version": terms["token_terms_version"],
                "regular": data["full_course_tokens"],
                "rules": policy["rules"],
                "prices": terms["token_activity_prices"],
                "offer": {k: v for k, v in offer.items() if k != "roster"},
                "audience_size": len(campaign.get("members", [])),
                "limit": campaign.get("cap"),
            },
        )
    lms_management.publish(
        row,
        visible=True,
        revision_id=row.latest_revision_id,
        actor=actor,
        allow_unresolved_warnings=allow_unresolved_warnings,
    )
    stage_plan = data.get("stage_payment_plan") or {}
    if stage_plan.get("enabled"):
        from apps.commerce.instalments import configure_plan

        cash_currency, installment_total = cash_total(data)
        configure_plan(
            course=row.course,
            currency=cash_currency,
            total_minor=installment_total,
            count=len(data["bundles"]),
            schedule_start=date.fromisoformat(stage_plan["schedule_start"]),
            early_release=stage_plan.get("early_release", "immediate"),
            retry_count=None,
            retry_interval_days=None,
            stages=[
                {
                    "title": stage["title"],
                    "release_month": index + 1,
                    "lecture_keys": stage["component_ids"],
                    "instalment_numbers": [index + 1],
                }
                for index, stage in enumerate(data["bundles"])
            ],
            source_material=row,
            source_outline=payload,
            # Collection is deliberately left off until the payment gateway is connected.
            enabled=False,
        )
    managed = _apply_offers(row, data, payload)
    row.mapping_info = {
        **row.mapping_info,
        **terms,
        "review_offer_ids": managed,
        "review_estimates": {
            c["component_id"]: c["estimated_minutes"]
            for c in data["components"]
            if c["estimated_minutes"] is not None
        },
    }
    # Rebuild from actual saved offer identities (a sold selection may have cloned).
    current = current_data(row, payload, offers(row))
    row.mapping_info["review_workspace"] = {
        "version": expected_version + 1,
        "base_signature": signature(row),
        "source_fingerprint": curriculum_fingerprint(raw_outline(row)),
        "data": current,
        "base_data": current,
        "base_visibility": row.is_public,
        "saved_at": timezone.now().isoformat(),
        "published_at": timezone.now().isoformat(),
    }
    row.save(update_fields=["mapping_info", "updated_at"])
    return workspace(row)


def compact(state):
    """Header response contains weeks and pricing choices, no activity arrays."""
    return {
        **state,
        "activities": [],
        "data": {**state["data"], "components": [], "bundles": []},
        "current": {**state["current"], "components": [], "bundles": []},
    }


def week(source_id, week_id, cursor=""):
    state = workspace(listing(source_id))
    selected = next((w for w in state["weeks"] if w["id"] == week_id), None)
    if not selected:
        raise ServiceError("week_missing", "This week is unavailable.", status=404)
    items = [c for c in state["activities"] if c["week_id"] == week_id]
    if cursor:
        position = next((i for i, c in enumerate(items) if c["id"] == cursor), None)
        if position is None:
            raise ServiceError("week_changed", "The week changed. Open it again.", status=409)
        items = items[position + 1 :]
    chosen = {c["id"] for c in items[:100]}
    return {
        "week": selected,
        "activities": items[:100],
        "version": state["version"],
        "prices": [p for p in state["data"]["components"] if p["component_id"] in chosen],
        "next_cursor": items[99]["id"] if len(items) > 100 else None,
    }
