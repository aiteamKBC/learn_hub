"""B2B-07: certificates for company learning.

Recorded courses: learning.issue_certificate() on completion, as for personal learning.

Live courses: decided 2026-11-29 (client question 30). One certificate per paid period
attended enough, then a final one: see live_certificates.py. This entry point issues
whatever is due in one intake.
"""

from __future__ import annotations

from core.errors import ServiceError


class ConfigurationBlocked(ServiceError):
    """Raised when a feature requires a policy gate decision that hasn't been made."""

    def __init__(self, gate: str, message: str):
        super().__init__(code="configuration_blocked", message=f"[{gate}] {message}", status=501)


def issue_live_certificate(enrollment_id, cohort_id) -> dict:
    from .live_certificates import issue_for_cohort
    from .models import LiveCohort

    cohort = LiveCohort.objects.filter(pk=cohort_id).select_related("course").first()
    if cohort is None:
        raise ServiceError("not_found", "Intake not found.", status=404)
    return issue_for_cohort(cohort)
