"""Console: the platform staff back office. Mounted at /api/v1/console/.

Only staff accounts, and only on this path, get the staff RLS key (TenantMiddleware),
so staff powers never apply to ordinary pages. Every endpoint calls `common.staff` first,
and every change is written to the audit log. One module per console area (the nav).
Schema names start with `Console` (unique across the API).
"""

from . import (  # noqa: F401 - each module adds its routes to the shared router
    approvals,
    audit,
    certificates,
    commissions,
    communications,
    companies,
    corporate_agreements,
    corporate_bundles,
    corporate_cancellations,
    corporate_delivery,
    corporate_live,
    corporate_live_terms,
    corporate_packages,
    corporate_private_intakes,
    corporate_reports,
    corporate_seat_requests,
    course_instalments,
    courses,
    dashboard,
    enrolments,
    instructor_profiles,
    lms_attendance,  # noqa: F401
    lms_catalogue,  # noqa: F401
    lms_offers,  # noqa: F401
    lms_review,  # noqa: F401
    lms_sources,  # noqa: F401
    lms_work,  # noqa: F401
    moderation,
    packages,
    payouts,
    people,
    platform_settings,
    pricing,
    programmes,
    promotions,
    recording_sources,
    reports,
    sales,
    search,
    subscriptions,
    token_pricing,
    wallet,
)
from .common import router

__all__ = ["router"]
