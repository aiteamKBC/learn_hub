"""Optimised READ queries for HCM. All run under RLS."""

from __future__ import annotations

from uuid import UUID

from apps.org.models import OrgMember

from .models import CpdEntry, MemberProfile, MemberQualification, Qualification, WellbeingSurvey


def profile_for(*, org_id: UUID, member_id: UUID) -> MemberProfile | None:
    return (
        MemberProfile.objects.filter(org_id=org_id, member_id=member_id)
        .select_related("member__user", "line_manager__user")
        .first()
    )


def profile_payload(profile: MemberProfile) -> dict:
    """Shape a `MemberProfile` + related rows into a `ProfileOut` dict."""
    member = profile.member
    user = member.user
    lm = profile.line_manager
    return {
        "member_id": member.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": member.role,
        "track": profile.track,
        "level": profile.level,
        "aspiration": profile.aspiration,
        "location": profile.location,
        "start_date": profile.start_date,
        "termination_date": profile.termination_date,
        "line_manager_id": lm.id if lm else None,
        "line_manager_name": lm.user.full_name if lm else None,
        "stay_intent": profile.stay_intent,
        "satisfaction": profile.satisfaction,
        "adjustments": profile.adjustments,
        "cpd_hours_cached": profile.cpd_hours_cached,
    }


def member_in_org(*, org_id: UUID, member_id: UUID) -> OrgMember | None:
    return OrgMember.objects.filter(org_id=org_id, id=member_id, removed_at__isnull=True).first()


# ---------------------------------------------------------------- qualifications
def qualification_catalogue(*, org_id: UUID, include_archived: bool = False):
    qs = Qualification.objects.filter(org_id=org_id)
    if not include_archived:
        qs = qs.filter(archived_at__isnull=True)
    return qs.order_by("name")


def member_qualifications(*, org_id: UUID, member_id: UUID):
    return (
        MemberQualification.objects.filter(org_id=org_id, member_id=member_id)
        .select_related("qualification", "evidence_asset")
        .order_by("-awarded_on", "qualification__name")
    )


# ---------------------------------------------------------------- CPD
def cpd_entries(*, org_id: UUID, member_id: UUID, limit: int = 50):
    return CpdEntry.objects.filter(org_id=org_id, member_id=member_id).order_by("-completed_on", "-id")[
        :limit
    ]


# ---------------------------------------------------------------- wellbeing
def recent_wellbeing(*, org_id: UUID, member_id: UUID, limit: int = 20):
    return WellbeingSurvey.objects.filter(org_id=org_id, member_id=member_id).order_by("-submitted_at")[
        :limit
    ]


# ---------------------------------------------------------------- wellbeing summaries
# Fewer respondents than this and a summary could identify a person, so it is withheld
# (product owner decision, 2026-12-02).
WELLBEING_MIN_RESPONDENTS = 5
# Same bands as the employee result screen (frontend `wbBand`).
WELLBEING_BANDS = (("flourishing", 75), ("steady", 55), ("under_strain", 40), ("needs_support", 0))


def current_period(today=None) -> tuple[int, int]:
    from django.utils import timezone

    today = today or timezone.now().date()
    return today.year, (today.month - 1) // 3 + 1


def members_in_scope(*, org_id: UUID, unit_paths: tuple[str, ...] | None):
    """Active members of the company, or only those whose units sit under `unit_paths`."""
    qs = OrgMember.objects.filter(org_id=org_id, removed_at__isnull=True)
    if unit_paths is None:
        return qs
    from django.db.models import Q

    from apps.org.models import MemberUnit

    under = Q()
    for path in unit_paths:
        under |= Q(unit__path__descendant_of=path)
    return qs.filter(id__in=MemberUnit.objects.filter(org_id=org_id).filter(under).values("member_id"))


def wellbeing_summary(*, org_id: UUID, member_ids, year: int, quarter: int) -> dict:
    """Mean and band counts of each member's quarter wellbeing score.

    Reads the quarter rollups (`MemberQuarter`), never the raw survey rows, so it is
    safe for HR and managers. Below the minimum group size nothing but the count is
    returned."""
    from django.db.models import Avg

    from .models import MemberQuarter

    rows = MemberQuarter.objects.filter(
        org_id=org_id, member_id__in=member_ids, year=year, quarter=quarter, wellbeing_score__isnull=False
    )
    scores = list(rows.values_list("wellbeing_score", flat=True))
    out = {
        "year": year,
        "quarter": quarter,
        "respondents": len(scores),
        "min_respondents": WELLBEING_MIN_RESPONDENTS,
        "enough_responses": len(scores) >= WELLBEING_MIN_RESPONDENTS,
        "mean": None,
        "bands": [],
    }
    if not out["enough_responses"]:
        return out
    out["mean"] = round(rows.aggregate(m=Avg("wellbeing_score"))["m"], 1)
    counts = dict.fromkeys((b for b, _ in WELLBEING_BANDS), 0)
    for score in scores:
        counts[next(b for b, floor in WELLBEING_BANDS if score >= floor)] += 1
    out["bands"] = [{"band": b, "count": counts[b]} for b, _ in WELLBEING_BANDS]
    return out


# ---------------------------------------------------------------- quarters + activity
def member_quarters(*, org_id: UUID, member_id: UUID, before: tuple[int, int] | None, limit: int):
    from django.db.models import Q

    from .models import MemberQuarter

    qs = MemberQuarter.objects.filter(org_id=org_id, member_id=member_id)
    if before:
        y, q = before
        qs = qs.filter(Q(year__lt=y) | Q(year=y, quarter__lt=q))
    return list(qs.order_by("-year", "-quarter")[: limit + 1])


def member_activity(*, org_id: UUID, member_id: UUID, start, end, cursor, limit: int):
    """Keyset page (newest first) on (started_at, id)."""
    from django.db.models import Q

    from .models import MemberActivity

    qs = MemberActivity.objects.filter(org_id=org_id, member_id=member_id)
    if start:
        qs = qs.filter(started_at__date__gte=start)
    if end:
        qs = qs.filter(started_at__date__lte=end)
    if cursor:
        at, pk = cursor
        qs = qs.filter(Q(started_at__lt=at) | Q(started_at=at, id__lt=pk))
    return list(qs.select_related("course", "lecture").order_by("-started_at", "-id")[: limit + 1])


def cpd_for_review(*, org_id: UUID, member_id: UUID, limit: int = 100):
    return (
        CpdEntry.objects.filter(org_id=org_id, member_id=member_id)
        .select_related("verified_by")
        .order_by("-completed_on", "-id")[:limit]
    )
