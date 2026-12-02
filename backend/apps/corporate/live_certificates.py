"""Live course certificates.

A live course is paid in periods: the deposit covers the first months, then each
instalment covers some more. Each period is one "part". After every session of a part
has taken place, an employee who attended at least the course's attendance % of those
sessions (verified attendance only) gets a part certificate, provided that part is paid
for. Once every part is earned, the final certificate is issued. Earned certificates are
never taken back; an unpaid part simply waits until the company pays.

Runs daily (task) and on demand from the console. Idempotent: one row per part.
"""

from __future__ import annotations

from datetime import datetime

from django.db import IntegrityError, transaction
from django.utils import timezone

from .live_renewals import _months, _start, paid_until
from .models import (
    LiveAttendee,
    LiveBookingPerson,
    LiveCertificate,
    LiveCohort,
    LiveCourseTerms,
    Session,
    SessionAttendance,
)


def parts(terms: dict) -> list[tuple[int, int, int]]:
    """[(part_no, months_from, months_to)] from a booking's payment plan snapshot."""
    out, at = [], 0
    plan = [int(terms.get("deposit_months") or 0)] + [
        int(p["months"]) for p in terms.get("instalments") or []
    ]
    for n, months in enumerate(plan, start=1):
        if months > 0:
            out.append((n, at, at + months))
            at += months
    return out


def _window(start: datetime, a: int, b: int) -> tuple[datetime, datetime]:
    return _months(start, a), _months(start, b)


def _threshold(course_id) -> int:
    t = LiveCourseTerms.objects.filter(course_id=course_id).only("certificate_attendance_pct").first()
    return int(t.certificate_attendance_pct) if t else 80


def issue_for_cohort(cohort: LiveCohort, now: datetime | None = None) -> dict:
    """Issue every part and final certificate now due in this cohort. Returns counts."""
    now = now or timezone.now()
    start = _start(cohort)
    issued = {"parts": 0, "finals": 0}
    if start is None:
        return issued
    pct = _threshold(cohort.course_id)
    sessions = list(
        Session.objects.filter(cohort=cohort)
        .exclude(status__in=[Session.Status.CANCELLED, Session.Status.RESCHEDULED])
        .values_list("id", "scheduled_at", "duration_min")
    )
    attendees = list(
        LiveAttendee.objects.filter(cohort=cohort, status=LiveAttendee.Status.ACTIVE).select_related("user")
    )
    if not attendees:
        return issued
    bookings = {
        p.attendee_id: p.booking
        for p in LiveBookingPerson.objects.filter(attendee__in=attendees).select_related("booking")
    }
    attended = set(
        SessionAttendance.objects.filter(
            session_id__in=[s[0] for s in sessions],
            user_id__in=[a.user_id for a in attendees],
            match_status=SessionAttendance.MatchStatus.VERIFIED,
        ).values_list("session_id", "user_id")
    )
    from .late_join import watched_sessions

    # a missed session counts once every recorded lesson linked to it is finished
    attended |= watched_sessions(cohort.id, [s[0] for s in sessions], [a.user_id for a in attendees])
    have = set(LiveCertificate.objects.filter(cohort=cohort).values_list("attendee_id", "kind", "part_no"))
    for a in attendees:
        booking = bookings.get(a.id)
        if booking is None or not booking.terms:
            continue
        plan = parts(booking.terms)
        paid = paid_until(booking)  # None: everything paid
        name = a.user.full_name or a.user.email
        for n, m_from, m_to in plan:
            if (a.id, LiveCertificate.Kind.PART, n) in have:
                continue
            w_from, w_to = _window(start, m_from, m_to)
            mine = [s for s in sessions if w_from <= s[1] < w_to]
            if not mine:
                continue
            if any(s[1] > now for s in mine):  # the part is not over yet
                continue
            if paid is not None and paid < w_to:  # this part is not paid for (yet)
                continue
            came = sum(1 for s in mine if (s[0], a.user_id) in attended)
            if came * 100 < pct * len(mine):
                continue
            if _create(a, cohort, name, LiveCertificate.Kind.PART, n, m_from, m_to, len(mine), came, now):
                have.add((a.id, LiveCertificate.Kind.PART, n))
                issued["parts"] += 1
                _tell(a, cohort, f"Part {n}", now)
        earned = {n for n, *_ in plan if (a.id, LiveCertificate.Kind.PART, n) in have}
        if plan and earned >= {n for n, *_ in plan} and (a.id, LiveCertificate.Kind.FINAL, 0) not in have:
            total = sum(1 for s in sessions)
            came = sum(1 for s in sessions if (s[0], a.user_id) in attended)
            if _create(a, cohort, name, LiveCertificate.Kind.FINAL, 0, 0, plan[-1][2], total, came, now):
                have.add((a.id, LiveCertificate.Kind.FINAL, 0))
                issued["finals"] += 1
                _tell(a, cohort, "Certificate of completion", now)
    if issued["finals"]:
        _tell_company(cohort, attendees, have)
    return issued


def _create(a, cohort, name, kind, n, m_from, m_to, sessions, came, now) -> bool:
    try:
        with transaction.atomic():
            LiveCertificate.objects.create(
                org_id=a.org_id, attendee=a, cohort=cohort, course_id=cohort.course_id, user_id=a.user_id,
                kind=kind, part_no=n, months_from=m_from, months_to=m_to, sessions=sessions, attended=came,
                recipient_name=name[:200], course_title=cohort.course.title[:160], issued_at=now,
            )  # fmt: skip
        return True
    except IntegrityError:  # issued by a parallel run
        return False


def _tell(a, cohort, label: str, now) -> None:
    from apps.engagement import notify

    notify.notify(
        [a.user_id], "corporate_live_certificate", {"course": cohort.course.title, "part": label},
        url="/learn/live", dedupe=f"live-cert:{a.id}:{label}",
    )  # fmt: skip


def _tell_company(cohort, attendees, have) -> None:
    """One summary per company in the cohort: how many employees earned the final one."""
    from apps.engagement import notify
    from apps.org.models import OrgMember

    by_org: dict = {}
    for a in attendees:
        done = (a.id, LiveCertificate.Kind.FINAL, 0) in have
        total, earned = by_org.get(a.org_id, (0, 0))
        by_org[a.org_id] = (total + 1, earned + (1 if done else 0))
    for org_id, (total, earned) in by_org.items():
        admins = list(
            OrgMember.objects.filter(
                org_id=org_id, removed_at__isnull=True, role__in=(OrgMember.Role.OWNER, OrgMember.Role.ADMIN)
            ).values_list("user_id", flat=True)
        )
        notify.notify(
            admins, "corporate_live_certificates_summary",
            {"course": cohort.course.title, "earned": earned, "total": total},
            url="/business/live-bookings", dedupe=f"live-cert-summary:{cohort.id}:{org_id}:{earned}",
        )  # fmt: skip


def issue_all(now: datetime | None = None) -> dict:
    """Every intake that has started (daily job and the console button)."""
    now = now or timezone.now()
    totals = {"parts": 0, "finals": 0}
    for cohort in LiveCohort.objects.filter(scheduled_start__lte=now.date()).select_related("course"):
        got = issue_for_cohort(cohort, now)
        totals["parts"] += got["parts"]
        totals["finals"] += got["finals"]
    return totals
