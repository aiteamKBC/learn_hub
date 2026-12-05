"""Source facts seed private reviews, never published prices or teaching permissions."""

import ast
import json
import re
from copy import deepcopy
from decimal import Decimal, InvalidOperation

from core import html

from .lms_metadata import overview


def structured(value):
    for _ in range(2):
        if not isinstance(value, str) or not value.lstrip().startswith(("{", "[")):
            break
        try:
            value = json.loads(value[:20000])
        except (ValueError, TypeError):
            try:
                value = ast.literal_eval(value[:20000])
            except (ValueError, TypeError, SyntaxError, RecursionError):
                return {}
    return value if isinstance(value, dict) else {}


def outcome_texts(values):
    if isinstance(values, dict):
        values = values.get("outcomes") or values.get("learningOutcomes") or []
    if isinstance(values, str):
        values = values.splitlines()
    if not isinstance(values, list):
        return []
    result = []
    for item in values:
        if isinstance(item, dict):
            item = next(
                (
                    item.get(k)
                    for k in ("text", "outcome", "description", "title")
                    if isinstance(item.get(k), str)
                ),
                "",
            )
        if isinstance(item, str) and (text := html.plain(item, 200).strip()) and text not in result:
            result.append(text)
    return result[:20]


def person_key(name):
    name = re.sub(r"^(?:(?:professor|prof|doctor|dr|mr|mrs|ms)\.?\s+)+", "", str(name).strip(), flags=re.I)
    return " ".join(re.findall(r"[^\W_]+", name.casefold(), flags=re.UNICODE))


def proposals(row, current, payload):
    from apps.identity.models import InstructorProfile

    source = row.source_metadata
    details = source.get("presentation_details") or {}
    if not isinstance(details, dict):
        details = {}
    structured_overview = structured(source.get("module_overview"))
    data = deepcopy(current)
    p = data["presentation"]
    fields, facts = [], []

    def offer(field, value, origin):
        if value is None or value == "" or value == []:
            return
        p[field] = value
        fields.append(field)
        facts.append({"field": field, "origin": origin})

    offer("title", html.plain(source.get("title") or row.source_title, 160), "LMS course title")
    description = overview(source)
    background = next(
        (v for v in (details.get("background"), details.get("intent")) if isinstance(v, str) and v.strip()),
        "",
    )
    offer("overview", html.clean(background) if background else description, "LMS course description")
    caption = next(
        (
            v
            for v in (
                details.get("learner_benefit"),
                structured_overview.get("summary"),
                source.get("caption"),
                source.get("description"),
            )
            if isinstance(v, str) and v.strip()
        ),
        "",
    )
    offer("caption", html.plain(caption or "", 240).strip(), "LMS learner benefit / description")
    offer("image_url", source.get("cover_image_url"), "LMS course cover")
    offer("lecturer_name", html.plain(source.get("tutor_name") or "", 160), "LMS tutor assignment")
    offer(
        "group_label",
        html.plain(source.get("group_name") or source.get("cohort_name") or "", 160),
        "LMS delivery group",
    )
    values = (
        details.get("learning_outcomes")
        or structured_overview.get("learningOutcomes")
        or structured_overview.get("learning_outcomes")
        or source.get("learning_outcomes")
    )
    outcomes = outcome_texts(values)
    if not outcomes:
        for week in payload.get("weeks", []):
            outcomes += [v for v in outcome_texts(week.get("learning_outcomes")) if v not in outcomes]
        outcomes = outcomes[:20]
    setup = p["setup"]
    if outcomes:
        setup["outcomes"] = outcomes
        fields.append("setup.outcomes")
        facts.append({"field": "setup.outcomes", "origin": "LMS authored course / section outcomes"})
    for key in ("language", "level", "access_days"):
        value = source.get(key)
        if (
            (
                key == "language"
                and isinstance(value, str)
                and value in {"en", "ar", "fr", "de", "es", "it", "pt", "nl", "pl", "tr", "ur", "hi", "zh"}
            )
            or (
                key == "level"
                and isinstance(value, str)
                and value in {"all", "beginner", "intermediate", "advanced"}
            )
            or (key == "access_days" and type(value) is int and 1 <= value <= 3650)
        ):
            setup[key] = value
            fields.append("setup." + key)
    people = list(
        InstructorProfile.objects.filter(
            status="approved", user__is_active=True, user__anonymized_at__isnull=True
        ).select_related("user")[:1000]
    )
    staff = []
    for role, key in (("instructor", "tutor_name"), ("coach", "coach_name")):
        name = str(source.get(key) or "").strip()
        email = (
            str(source.get("tutor_email" if role == "instructor" else "coach_email") or "").strip().casefold()
        )
        email_matches = [
            profile for profile in people if email and profile.user.email.strip().casefold() == email
        ]
        matches = (
            [profile for profile in people if person_key(profile.user.full_name) == person_key(name)]
            if name
            else []
        )
        if email_matches:
            matches = email_matches
        match = matches[0] if len(matches) == 1 else None
        if name:
            staff.append(
                {"role": role, "name": name, "matched_user_id": str(match.user_id) if match else None}
            )
            if role == "coach":
                setup["coach_included"], setup["coach_required"] = True, True
                fields += ["setup.coach_included", "setup.coach_required"]
        if match and role == "instructor":
            offer("tutor_id", str(match.user_id), "Unique approved profile matching the LMS tutor")
            offer("lecturer_image_url", match.user.avatar_url, "Linked instructor portrait")
        if match and role == "coach" and str(match.user_id) != str(p.get("tutor_id")):
            setup["team"] = [
                m for m in setup["team"] if m["role"] != "coach" and str(m["user_id"]) != str(match.user_id)
            ] + [
                {
                    "user_id": str(match.user_id),
                    "role": "coach",
                    "can_edit": False,
                    "show_to_learners": True,
                    **(
                        {"booking_url": source["coach_booking_url"]}
                        if source.get("coach_booking_url")
                        else {}
                    ),
                    **({"source_email": source["coach_email"]} if source.get("coach_email") else {}),
                }
            ]
            setup["coach_included"], setup["coach_required"] = True, True
            fields += ["setup.team", "setup.coach_included", "setup.coach_required"]
    # Only explicit, valid source sale prices become review suggestions.
    if source.get("is_for_sale") is True and source.get("price") is not None:
        from apps.commerce.models import Currency

        currency = Currency.objects.filter(code=source.get("currency"), is_active=True).first()
        if currency:
            try:
                amount = Decimal(str(source["price"])) * (10**currency.exponent)
                if amount.is_finite() and amount == amount.to_integral_value() and 0 <= amount <= 10**9:
                    data["cash_price"] = "free" if amount == 0 else "manual"
                    data["cash_price_minor"] = int(amount) if currency.code == "GBP" else None
                    data["pricing"] = (
                        {
                            "currency": currency.code,
                            "amount_minor": int(amount),
                            "currency_prices": [],
                            "regional_prices": [],
                            "offer": None,
                            "coaching_extra_minor": None,
                        }
                        if amount
                        else None
                    )
                    fields.append("cash_price")
            except (InvalidOperation, TypeError, ValueError):
                pass
    return {
        "data": data,
        "fields": list(dict.fromkeys(fields)),
        "facts": facts,
        "staff": staff,
        "programme_level": str(source.get("programme_level") or ""),
        "missing": [k for k in ("caption", "overview", "tutor_id", "setup.outcomes") if k not in fields],
    }


def initial_draft(row, current, payload):
    proposal = proposals(row, current, payload)
    result = deepcopy(current)
    for field in proposal["fields"]:
        if field.startswith("setup."):
            if "course_setup" not in row.mapping_info:
                key = field.split(".", 1)[1]
                result["presentation"]["setup"][key] = proposal["data"]["presentation"]["setup"][key]
        elif field == "cash_price":
            if not current["cash_price"]:
                for key in ("cash_price", "cash_price_minor", "pricing"):
                    result[key] = deepcopy(proposal["data"][key])
        elif field not in row.manual_fields and not (
            field == "tutor_id" and row.mapping_info.get("tutor_id")
        ):
            result["presentation"][field] = deepcopy(proposal["data"]["presentation"][field])
    return result
