"""Measured, opt-in activity pricing for LMS course review drafts."""

import hashlib
import re
from decimal import ROUND_CEILING, Decimal, InvalidOperation
from typing import Annotated, Literal

from ninja import Field, Schema
from pydantic import AwareDatetime, ConfigDict, StrictInt

from core.errors import ServiceError

from . import lms_review
from .lms_offer_models import LmsActivityMeasurement

LIMIT = 10**9
TIME = ("minute", "hour", "activity")
UNITS = {
    "video": TIME,
    "live": TIME,
    "podcast": TIME,
    "audio": TIME,
    "live_session": TIME,
    "recording_placeholder": TIME,
    "reading": ("word", "page", "activity"),
    "article": ("word", "page", "activity"),
    "pdf": ("page", "activity"),
    "document": ("page", "activity"),
    "download": ("page", "activity"),
    "presentation": ("slide", "activity"),
    "powerpoint": ("slide", "activity"),
    "quiz": ("question", "page", "activity"),
    "assignment": ("hour", "minute", "task", "activity"),
    "reflection": ("word", "activity"),
}


class TariffSchema(Schema):
    model_config = ConfigDict(extra="forbid")


class ActivityRate(TariffSchema):
    unit: Literal["minute", "hour", "page", "slide", "question", "word", "task", "activity"]
    block_size: StrictInt = Field(1, ge=1, le=100000)
    charging: Literal["blocks", "proportional"] = "blocks"
    rate: str = Field(pattern=r"^(?:0|[1-9][0-9]{0,8})(?:\.[0-9]{1,4})?$")


class TokenUnlockOffer(TariffSchema):
    mode: Literal["price", "percent"]
    value: StrictInt = Field(ge=1, le=LIMIT)
    starts_at: AwareDatetime | None = None
    ends_at: AwareDatetime | None = None
    days: StrictInt | None = Field(None, ge=1, le=3650)
    first_buyers: StrictInt | None = Field(None, ge=1, le=LIMIT)
    audience: Literal["cohort", "group"] | None = None
    audience_percent: StrictInt | None = Field(None, ge=1, le=100)
    # Staff-provided roster from the selected delivery, verified against local accounts.
    roster: list[Annotated[str, Field(max_length=320)]] = Field(default_factory=list, max_length=10000)


class CourseTokenPolicy(TariffSchema):
    rules: dict[str, ActivityRate] = Field(default_factory=dict, max_length=100)
    overrides: dict[str, StrictInt] = Field(default_factory=dict, max_length=10000)
    quantities: dict[str, Annotated[float, Field(strict=True, gt=0, le=LIMIT, allow_inf_nan=False)]] = Field(
        default_factory=dict, max_length=10000
    )
    review_reason: str = Field("", max_length=300)
    use_activity_total: bool = False
    review_hash: str = Field("", max_length=64)
    offer: TokenUnlockOffer | None = None


def validate_rules(rules):
    for kind, rule in rules.items():
        if not kind or len(kind) > 80 or rule["unit"] not in UNITS.get(kind, ("activity",)):
            raise ServiceError("invalid_unit", f"Choose a supported unit for {kind}.")
        rate = Decimal(rule["rate"])
        if rate <= 0:
            raise ServiceError("invalid_rate", "Use a positive rate, or mark individual activities free.")


def positive(value):
    return value if type(value) is int and 0 < value <= LIMIT else None


def file_revision(row, item):
    return lms_review.digest(
        [
            row.content_inventory_revision,
            row.inventory_revision,
            str(row.latest_revision_id),
            item.get("assets", []),
            item.get("settings", {}),
        ]
    )


def measure_file(row, component_id):
    from io import BytesIO
    from xml.etree.ElementTree import ParseError
    from zipfile import ZipFile

    from defusedxml import ElementTree
    from defusedxml.common import DefusedXmlException
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError

    from . import lms_documents, lms_review_preview

    item = next(
        (
            c
            for c in lms_review.outline(row)["components"]
            if c["id"] == component_id and not c.get("local_removed") and not c.get("local_hidden")
        ),
        None,
    )
    if not item:
        raise ServiceError("activity_missing", "Choose a visible course activity.", status=404)
    revision = file_revision(row, item)
    cached = LmsActivityMeasurement.objects.filter(
        source_course=row, component_id=component_id, revision=revision
    ).first()
    if cached:
        return cached.metrics.get("counts", cached.metrics)
    assets = [a for a in item.get("assets", []) if lms_documents.document_asset(a)]
    if not 1 <= len(assets) <= 20:
        raise ServiceError("measurement_missing", "Review a page or slide count for this activity.")
    totals, files = {}, []
    for asset in assets:
        grant = lms_review_preview.media(row.pk, component_id, asset["id"])
        data, mime = lms_documents.read_file(grant["url"])
        suffix = lms_documents.extension(data, mime, asset["kind"])
        try:
            if suffix in {".pptx", ".ppt"}:
                deck = lms_documents.convert(data, suffix, presentation=True) if suffix == ".ppt" else data
                with ZipFile(BytesIO(deck)) as archive:
                    root = ElementTree.fromstring(archive.read("ppt/presentation.xml"), forbid_dtd=True)
                    count = len(root.findall("./{*}sldIdLst/{*}sldId"))
                unit = "slide"
            elif suffix == ".pdf":
                count, unit = len(PdfReader(BytesIO(data)).pages), "page"
            else:
                raise ServiceError(
                    "measurement_missing", "Verify this original file and enter a reviewed price."
                )
        except (PyPdfError, ValueError, KeyError, ParseError, DefusedXmlException, RecursionError):
            raise ServiceError(
                "measurement_missing", "The file could not be measured. Review its price."
            ) from None
        if not positive(count):
            raise ServiceError("measurement_missing", "The source has no usable pages or slides.")
        totals[unit] = totals.get(unit, 0) + count
        files.append(
            {"asset": asset["id"], "sha256": hashlib.sha256(data).hexdigest(), "unit": unit, "count": count}
        )
    LmsActivityMeasurement.objects.update_or_create(
        source_course=row,
        component_id=component_id,
        defaults={"revision": revision, "metrics": {"counts": totals, "files": files}},
    )
    return totals


def pricing_kind(item):
    from urllib.parse import urlsplit

    if item["type"] == "reading" and any(
        asset.get("kind") in {"reading", "document"}
        and urlsplit(asset.get("uri", "")).path.lower().endswith(".pdf")
        for asset in item.get("assets", [])
    ):
        return "pdf"
    return item["type"]


def positive_number(value):
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return number if number.is_finite() and 0 < number <= LIMIT else None


def study_seconds(item):
    settings = item.get("settings") or {}
    if item["type"] == "assignment":
        policy = item.get("work_requirements") or {}
        for value in (policy.get("expected_otjh"), item.get("expected_otjh")):
            hours = positive_number(value)
            if hours is not None:
                return hours * 3600, "LMS expected assignment study hours"
    for key, multiplier in (("durationSeconds", 1), ("durationMinutes", 60)):
        value = positive_number(settings.get(key))
        if value is not None and value * multiplier <= 7 * 86400:
            return value * multiplier, "LMS activity duration"
    return None, None


def measurement(item, unit, metrics):
    settings = item.get("settings") or {}
    if unit == "activity":
        return Decimal(1), "Fixed price for this activity"
    if unit == "word":
        from core import html

        body = item.get("local_body", settings.get("readingContent") or settings.get("lessonContent") or "")
        words = re.sub(
            r"</?(?:p|div|li|br|h[1-6]|tr|td|section)\b[^>]*>", " ", body or "", flags=re.IGNORECASE
        )
        return positive(len(html.plain(words, limit=len(words)).split())), "Words in saved activity text"
    if unit in ("minute", "hour"):
        seconds, source = study_seconds(item)
        return (seconds / (60 if unit == "minute" else 3600) if seconds is not None else None), source
    if unit == "task":
        from apps.learning.lms_work_rules.assignment_topics import topic_has_content

        topics = (item.get("work_requirements") or {}).get("topics") or []
        identities = {
            str(topic["id"])
            for topic in topics
            if isinstance(topic, dict) and topic.get("id") is not None and topic_has_content(topic)
        }
        return positive(len(identities)), "Authored assignment tasks"
    quiz = item.get("quiz_summary") or {}
    if unit == "question":
        return positive(quiz.get("question_count")), "Authored quiz questions"
    if unit == "page" and item["type"] == "quiz":
        # The LearnHub quiz player delivers one question per page.
        return (
            positive(quiz.get("page_count"))
            or positive(settings.get("pageCount"))
            or positive(quiz.get("question_count"))
        ), "Authored quiz pages"
    key = "slideCount" if unit == "slide" else "pageCount"
    declared = positive(settings.get(key))
    if declared is not None:
        return declared, "LMS declared " + unit + " count"
    return positive(metrics.get(unit)), "Saved original-file " + unit + " count"


def quantity(item, unit, metrics):
    return measurement(item, unit, metrics)[0]


def missing_measurement(item, unit, can_measure):
    if unit in ("hour", "minute"):
        if item["type"] == "assignment":
            return "Expected assignment hours are unavailable in this saved activity. Enter reviewed study time or choose task or activity pricing."
        return "The activity has no recorded duration. Enter a reviewed duration or choose activity pricing."
    if unit == "task":
        return "Assignment task definitions are unavailable or empty in this saved activity. Enter a reviewed task count or choose activity pricing."
    if unit == "word":
        return "Activity text is unavailable in this saved data. Enter a reviewed word count or choose activity pricing."
    if unit == "question":
        return (
            "The saved quiz has no usable question count. Enter a reviewed count or choose activity pricing."
        )
    if can_measure:
        return (
            "This original file has no saved "
            + unit
            + " count. Read its file count or enter a reviewed quantity."
        )
    return (
        "No usable "
        + unit
        + " count or measurable original file is available. Enter a reviewed quantity or price."
    )


def preview(row, payload, policy):
    rules, overrides = policy["rules"], policy["overrides"]
    validate_rules(rules)
    measured = {m.component_id: m for m in LmsActivityMeasurement.objects.filter(source_course=row)}
    from .lms_documents import document_asset

    quizzes = {str(q["id"]): len(q["questions"]) for q in payload.get("quizzes", []) if "questions" in q}
    rows, sections, evidence = [], {}, []
    for item in payload["components"]:
        key, kind = item["id"], item["type"]
        classified = pricing_kind(item)
        if classified in rules:
            kind = classified
        if kind not in rules or item.get("local_removed") or item.get("local_hidden"):
            continue
        if kind == "quiz" and not (item.get("quiz_summary") or {}).get("question_count"):
            questions = (item.get("quiz") or {}).get("questions")
            count = (
                len(questions)
                if questions is not None
                else quizzes.get(str((item.get("settings") or {}).get("linkedQuizId")))
            )
            item = {**item, "quiz_summary": {**(item.get("quiz_summary") or {}), "question_count": count}}
        rule = rules[kind]
        cached = measured.get(key)
        metrics = cached.metrics if cached and cached.revision == file_revision(row, item) else {}
        entered = policy.get("quantities", {}).get(key)
        amount, source = measurement(item, rule["unit"], metrics.get("counts", metrics))
        if entered is not None:
            amount = positive_number(entered)
            if amount is None:
                raise ServiceError("invalid_quantity", "Enter a positive reviewed quantity.")
            if rule["unit"] not in ("minute", "hour") and amount != amount.to_integral_value():
                raise ServiceError(
                    "invalid_quantity", "Use a whole-number count for pages, slides, questions and tasks."
                )
            source = "Manually reviewed quantity"
        if rule["unit"] in ("page", "slide") or key in overrides or entered is not None:
            evidence.append((key, file_revision(row, item), metrics.get("files", [])))
        price = overrides.get(key)
        if price is not None:
            if type(price) is not int or not 0 <= price <= LIMIT:
                raise ServiceError(
                    "invalid_override", "Enter a whole-number activity price from zero to one billion."
                )
            basis = "reviewed"
        elif amount:
            rate = Decimal(rule["rate"])
            denominator = rule.get("block_size", 1)
            numerator = Decimal(amount)
            if entered is None and rule["unit"] in ("minute", "hour"):
                numerator = study_seconds(item)[0]
                denominator *= 60 if rule["unit"] == "minute" else 3600
            if rule.get("charging", "blocks") == "blocks":
                blocks = (numerator / denominator).to_integral_value(rounding=ROUND_CEILING)
                price = int((blocks * rate).to_integral_value(rounding=ROUND_CEILING))
            else:
                price = int((numerator * rate / denominator).to_integral_value(rounding=ROUND_CEILING))
            basis = "reviewed_quantity" if entered is not None else "measured"
        else:
            basis = "missing"
        if price is not None and price > LIMIT:
            raise ServiceError("price_too_large", "Reduce the rate for this activity.")
        can_measure = rule["unit"] in ("page", "slide") and any(
            document_asset(asset) for asset in item.get("assets", [])
        )
        section = sections.setdefault(item["week_id"], {"total": 0, "missing": 0})
        section["total"] += price or 0
        section["missing"] += int(price is None)
        rows.append(
            {
                "id": key,
                "week_id": item["week_id"],
                "title": item["title"],
                "kind": kind,
                "unit": rule["unit"],
                "quantity": float(amount) if amount else None,
                "token_price": price,
                "basis": basis,
                "can_measure": can_measure,
                "measurement_source": "Manually reviewed price"
                if basis == "reviewed"
                else source
                if amount is not None
                else None,
                "missing_reason": missing_measurement(item, rule["unit"], can_measure)
                if price is None
                else None,
            }
        )
    fingerprint = lms_review.digest(
        [
            rules,
            evidence,
            [
                (r["id"], r["unit"], r["quantity"], r["token_price"], r["basis"], r["measurement_source"])
                for r in rows
            ],
        ]
    )
    return {
        "items": rows,
        "sections": sections,
        "review_hash": fingerprint,
        "total": sum(s["total"] for s in sections.values()),
        "missing": sum(s["missing"] for s in sections.values()),
    }


def apply_review(row, data, payload, *, publishing=False, allow_unreviewed=False):
    policy = data.get("token_policy")
    if policy is None:
        return
    from .lms_token_campaigns import validate_offer

    result = preview(row, payload, policy)
    stale_review = policy.get("review_hash") != result["review_hash"]
    if policy["rules"] and stale_review and not allow_unreviewed:
        if publishing:
            raise ServiceError(
                "token_review_required",
                "Review measured prices before publication.",
                status=409,
            )
        policy["review_hash"] = ""
    if policy["rules"] and result["missing"] and publishing and not allow_unreviewed:
        raise ServiceError(
            "token_review_required",
            "Review measured prices and resolve missing quantities, or explicitly confirm publication with unpriced activities.",
            status=409,
        )
    if (
        publishing
        and (policy.get("overrides") or policy.get("quantities"))
        and len(policy.get("review_reason", "").strip()) < 3
    ):
        raise ServiceError("reason_required", "Enter a reason for reviewed quantities and price overrides.")
    prices = {r["id"]: r["token_price"] for r in result["items"]}
    visible = {
        i["id"] for i in payload["components"] if not i.get("local_hidden") and not i.get("local_removed")
    }
    for item in data["components"]:
        if item["component_id"] not in visible:
            item["token_price"] = None
        elif item["component_id"] in prices:
            item["token_price"] = prices[item["component_id"]]
    if policy["use_activity_total"] and not result["missing"]:
        total = sum(item["token_price"] or 0 for item in data["components"])
        if not 1 <= total <= LIMIT:
            raise ServiceError(
                "token_total_invalid", "The combined course price must be between 1 and one billion tokens."
            )
        data["full_course_tokens"] = total
    if policy.get("offer"):
        validate_offer(row, policy["offer"], data.get("full_course_tokens"))
