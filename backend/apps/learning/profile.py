"""The learner's own profile: every course they can learn, how it is delivered (live or
recorded) and how they got it (money, tokens, their company...), plus the headline numbers.
Read only. Reaches "down" into corporate, commerce and platform with late imports."""

from django.db.models import Sum

from .models import Certificate, Enrollment

LIVE_STATUSES = ("active", "completed")
MAX_COURSES = 200  # one person's own courses: a short, bounded list

# Enrollment.source -> how the learner got the course
PAID_WITH = {
    "purchase": "money",
    "instalment": "money",
    "lms_partial": "money",
    "organization": "company",
    "subscription": "subscription",
    "free": "free",
    "admin_grant": "gift",
}


def _live_course_ids(user) -> set:
    from apps.corporate.models import LiveAttendee, PersonalLiveSeat

    own = PersonalLiveSeat.objects.filter(user=user, status="active").values_list("course_id", flat=True)
    via_company = LiveAttendee.objects.filter(user=user, status="active").values_list(
        "cohort__course_id", flat=True
    )
    return set(own) | set(via_company)


def _token_course_ids(user) -> set:
    from apps.platform.models import ContentEntitlement

    return set(
        ContentEntitlement.objects.filter(
            user=user, scope="course", source="full_course_token_unlock", revoked_at__isnull=True
        ).values_list("target_id", flat=True)
    )


def classify(user, enrolments) -> dict:
    """{enrollment id: (delivery, paid_with)} for one person's enrolments.
    delivery: live | recorded. paid_with: money | tokens | company | subscription | free | gift | other."""
    live_ids = _live_course_ids(user)
    token_ids = _token_course_ids(user)
    out = {}
    for e in enrolments:
        delivery = "live" if e.course_id in live_ids else "recorded"
        if e.course_id in token_ids:
            paid_with = "tokens"
        elif delivery == "live" and e.source != "organization":
            paid_with = "money"  # personal live places are always paid by card
        else:
            paid_with = PAID_WITH.get(e.source, "other")
        out[e.id] = (delivery, paid_with)
    return out


def token_totals(user) -> dict:
    from apps.commerce.models import TokenLedgerEntry
    from apps.commerce.wallet import get_balance

    spent = (
        TokenLedgerEntry.objects.filter(user=user, kind="spend").aggregate(total=Sum("amount"))["total"] or 0
    )
    return {"balance": get_balance(user), "spent": abs(spent)}


def my_profile(user) -> dict:
    enrolments = list(
        Enrollment.objects.filter(user=user, status__in=LIVE_STATUSES)
        .select_related("course", "org")
        .order_by("-enrolled_at", "-id")[:MAX_COURSES]
    )
    certs = dict(Certificate.objects.filter(enrollment__in=enrolments).values_list("enrollment_id", "id"))
    kinds = classify(user, enrolments)
    attendance = live_attendance(user)

    courses = []
    for e in enrolments:
        delivery, paid_with = kinds[e.id]
        courses.append({
            "enrollment_id": e.id, "course_id": e.course_id, "slug": e.course.slug, "title": e.course.title,
            "thumbnail_url": e.course.thumbnail_url, "delivery": delivery, "paid_with": paid_with,
            "org_name": e.org.name if e.org_id and e.org else None, "status": e.status,
            "progress_pct": float(e.progress_pct), "enrolled_at": e.enrolled_at,
            "access_expires_at": e.access_expires_at, "certificate_id": certs.get(e.id),
            "sessions_attended": attendance.get(e.course_id, (0, 0))[0],
            "sessions_held": attendance.get(e.course_id, (0, 0))[1],
        })  # fmt: skip

    tokens = token_totals(user)
    count = lambda key, value: sum(1 for c in courses if c[key] == value)  # noqa: E731
    return {
        "full_name": user.full_name, "email": user.email, "avatar_url": user.avatar_url,
        "linkedin_url": user.linkedin_url, "joined_at": user.created_at,
        "stats": {
            "courses": len(courses), "live": count("delivery", "live"), "recorded": count("delivery", "recorded"),
            "completed": count("status", "completed"), "certificates": len(certs),
            "paid_money": count("paid_with", "money"), "paid_tokens": count("paid_with", "tokens"),
            "from_company": count("paid_with", "company"),
            "tokens_balance": tokens["balance"], "tokens_spent": tokens["spent"],
        },
        "courses": courses,
    }  # fmt: skip


def live_attendance(user, org_id=None) -> dict:
    """{course id: (sessions attended, sessions held)} for the person's live places.
    org_id limits it to places a company paid for (the company admin's view)."""
    from django.db.models import Count

    from apps.corporate.models import LiveAttendee, PersonalLiveSeat, Session, SessionAttendance

    places = LiveAttendee.objects.filter(user=user, status="active")
    if org_id:
        places = places.filter(cohort_company__org_id=org_id)
    cohorts = {
        cohort_id: course_id for cohort_id, course_id in places.values_list("cohort_id", "cohort__course_id")
    }
    if not org_id:
        own = PersonalLiveSeat.objects.filter(user=user, status="active").values_list(
            "cohort_id", "course_id"
        )
        cohorts.update(dict(own))
    if not cohorts:
        return {}
    held = dict(
        Session.objects.filter(cohort_id__in=cohorts, status="completed")
        .values("cohort_id")
        .annotate(n=Count("id"))
        .values_list("cohort_id", "n")
    )
    attended = dict(
        SessionAttendance.objects.filter(
            user=user, session__cohort_id__in=cohorts, session__status="completed"
        )
        .values("session__cohort_id")
        .annotate(n=Count("session_id", distinct=True))
        .values_list("session__cohort_id", "n")
    )
    out = {}
    for cohort_id, course_id in cohorts.items():
        a, h = out.get(course_id, (0, 0))
        out[course_id] = (a + attended.get(cohort_id, 0), h + held.get(cohort_id, 0))
    return out
