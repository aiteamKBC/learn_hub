"""HCM scheduled jobs (M17). Each fans out one task per company, like `compliance.nightly`.

hcm.rollup_quarter       02:00 UTC daily  - recompute this quarter's row per member
hcm.refresh_cpd_cache    02:15 UTC daily  - CPD hours total on each profile
hcm.create_next_quarter  00:05 UTC on the first day of each quarter - empty rows
hcm.wellbeing_reminder   09:00 UTC Mondays - nudge members with no check-in this quarter
"""

from __future__ import annotations

from celery import shared_task
from django.utils import timezone

from core.tenancy import tenant_context


def _org_ids() -> list[str]:
    from apps.org.models import Organization

    with tenant_context(staff=True):
        return [str(pk) for pk in Organization.objects.values_list("id", flat=True)]


@shared_task(name="hcm.rollup_quarter")
def rollup_quarter_task() -> int:
    for org_id in _org_ids():
        rollup_org_quarter_task.delay(org_id)
    return 0


@shared_task(name="hcm.rollup_org_quarter", autoretry_for=(Exception,), retry_backoff=True, max_retries=5)
def rollup_org_quarter_task(org_id: str) -> int:
    from apps.org.models import OrgMember

    from . import services

    # staff: the rollup has to read every member's check-ins (raw rows are RLS-protected)
    with tenant_context(org_id=org_id, staff=True):
        services.ensure_profiles(org_id=org_id)
        ids = list(
            OrgMember.objects.filter(org_id=org_id, removed_at__isnull=True).values_list("id", flat=True)
        )
        for member_id in ids:
            services.rollup_member_quarter(org_id=org_id, member_id=member_id)
    return len(ids)


@shared_task(name="hcm.refresh_cpd_cache")
def refresh_cpd_cache_task() -> int:
    from . import services

    total = 0
    for org_id in _org_ids():
        with tenant_context(org_id=org_id, staff=True):
            total += services.refresh_cpd_cache(org_id=org_id)
    return total


@shared_task(name="hcm.create_next_quarter")
def create_next_quarter_task() -> int:
    """Runs at the start of a quarter: make sure that quarter's rows exist."""
    from . import services
    from .selectors import current_period

    year, quarter = current_period()
    total = 0
    for org_id in _org_ids():
        with tenant_context(org_id=org_id, staff=True):
            total += services.create_quarter_rows(org_id=org_id, year=year, quarter=quarter)
    return total


@shared_task(name="hcm.wellbeing_reminder")
def wellbeing_reminder_task() -> int:
    from apps.engagement.notify import notify
    from apps.org.models import OrgMember

    from .models import WellbeingSurvey
    from .selectors import current_period
    from .services import _quarter_bounds

    year, quarter = current_period()
    start, _ = _quarter_bounds(year, quarter)
    week = timezone.now().date().isocalendar().week
    sent = 0
    for org_id in _org_ids():
        with tenant_context(org_id=org_id, staff=True):
            done = WellbeingSurvey.objects.filter(org_id=org_id, submitted_at__date__gte=start).values(
                "member_id"
            )
            users = list(
                OrgMember.objects.filter(org_id=org_id, removed_at__isnull=True)
                .exclude(id__in=done)
                .values_list("user_id", flat=True)
            )
        sent += len(
            notify(
                users,
                "wellbeing_reminder",
                {"quarter": f"Q{quarter} {year}"},
                url="/learn/wellbeing",
                dedupe=f"wellbeing:{org_id}:{year}-W{week}",
            )
        )
    return sent
