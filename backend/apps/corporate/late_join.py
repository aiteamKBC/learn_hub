"""Joining a live intake after it has started.

* Open until half of the course has gone (``joins_close_on``); after that people are
  placed in the next intake instead.
* Same price. Instalments whose dates have passed are due at once (live_renewals).
* Sessions held before someone joined are "missed". The platform admin links each
  session to the recorded lessons that cover it (SessionLesson). A late joiner gets a
  company enrolment that opens only those lessons (``locked_lecture_keys``).
* Finishing every lesson linked to a session counts as attending it (certificates).
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from django.utils import timezone

from .models import LiveAttendee, LiveCohort, LiveCourseTerms, Session, SessionLesson

JOINABLE = (
    LiveCohort.Status.FORMING,
    LiveCohort.Status.CONFIRMED,
    LiveCohort.Status.PENDING_PAY,
    LiveCohort.Status.IN_PROGRESS,
)
HELD = (Session.Status.CANCELLED, Session.Status.RESCHEDULED)  # never held: nothing to catch up


def _end(cohort: LiveCohort) -> date | None:
    if cohort.scheduled_end:
        return cohort.scheduled_end
    if cohort.scheduled_start is None:
        return None
    months = (
        LiveCourseTerms.objects.filter(course_id=cohort.course_id)
        .values_list("programme_months", flat=True)
        .first()
    )
    if not months:
        return None
    from .programme import add_months

    start = datetime.combine(cohort.scheduled_start, time.min)
    return add_months(start, int(months)).date()


def joins_close_on(cohort: LiveCohort) -> date | None:
    """The last day someone can still join: the middle of the course."""
    start, end = cohort.scheduled_start, _end(cohort)
    if start is None:
        return None
    if end is None or end <= start:
        return start  # unknown length: only until it starts
    return start + timedelta(days=(end - start).days // 2)


def is_joinable(cohort: LiveCohort, today: date | None = None) -> bool:
    today = today or timezone.localdate()
    if cohort.status not in JOINABLE:
        return False
    if cohort.scheduled_start is None or cohort.scheduled_start > today:
        return True
    closes = joins_close_on(cohort)
    return closes is not None and today <= closes


def has_started(cohort: LiveCohort, today: date | None = None) -> bool:
    today = today or timezone.localdate()
    return cohort.scheduled_start is not None and cohort.scheduled_start <= today


def next_joinable(course_id, today: date | None = None) -> LiveCohort | None:
    """The soonest public intake someone can still join: a running one before its middle,
    otherwise the next one to start."""
    today = today or timezone.localdate()
    qs = LiveCohort.objects.filter(
        course_id=course_id, status__in=JOINABLE, scheduled_start__isnull=False, private_org__isnull=True
    ).order_by("scheduled_start", "created_at")
    for c in qs:
        if is_joinable(c, today):
            return c
    return None


# ------------------------------------------------------------------ catch-up


def joined_at(attendee):
    """When they joined: a company attendee when named, an individual when they paid."""
    return getattr(attendee, "paid_at", None) or attendee.created_at


def missed_sessions(attendee):
    """Sessions held before this person joined the intake. Works for a company attendee
    (LiveAttendee) and an individual (PersonalLiveSeat)."""
    return (
        Session.objects.filter(cohort_id=attendee.cohort_id, scheduled_at__lt=joined_at(attendee))
        .exclude(status__in=HELD)
        .order_by("scheduled_at")
    )


def catch_up_keys(attendee) -> list:
    return list(
        SessionLesson.objects.filter(session__in=missed_sessions(attendee))
        .order_by("session__scheduled_at", "position")
        .values_list("lecture_key", flat=True)
    )


def ensure_catch_up(attendee):
    """Give a late joiner an enrolment for the recorded course (only the linked, missed
    lessons open): a company one for an employee, a personal one for an individual. Does
    nothing when they joined on time or already have one."""
    from apps.catalog.models import Course
    from apps.learning.models import Enrollment
    from apps.learning.services import enrol

    if attendee.status != "active" or not missed_sessions(attendee).exists():
        return None
    course = Course.objects.filter(pk=attendee.cohort.course_id).first()
    if course is None or course.live_version_id is None:
        return None
    existing = (
        Enrollment.objects.filter(
            user_id=attendee.user_id, course=course, org_id=getattr(attendee, "org_id", None)
        )
        .exclude(status=Enrollment.Status.SUPERSEDED)
        .first()
    )
    if existing is not None:
        return existing  # they already have the course
    org_id = getattr(attendee, "org_id", None)
    return enrol(
        user=attendee.user,
        course=course,
        source=Enrollment.Source.ORGANIZATION if org_id else Enrollment.Source.PURCHASE,
        org_id=org_id,
        source_ref=attendee.id,
    )


def _catch_up_attendee(enrollment):
    if enrollment.source_ref is None:
        return None
    if enrollment.org_id is None:
        from .models import PersonalLiveSeat

        return PersonalLiveSeat.objects.filter(pk=enrollment.source_ref, user_id=enrollment.user_id).first()
    return LiveAttendee.objects.filter(
        pk=enrollment.source_ref, user_id=enrollment.user_id, org_id=enrollment.org_id
    ).first()


def locked_lecture_keys(enrollment, lecture_keys) -> set:
    """A catch-up enrolment opens only the lessons linked to the sessions missed."""
    from core.tenancy import tenant_context

    with tenant_context(org_id=enrollment.org_id, user_id=enrollment.user_id):
        attendee = _catch_up_attendee(enrollment)
        if attendee is None:
            return set()
        if attendee.status != "active":
            return set(lecture_keys)
    # the seat is theirs (read under their own access above); sessions are platform rows
    with tenant_context(staff=True):
        allowed = set(catch_up_keys(attendee))
    return {k for k in lecture_keys if k not in allowed}


def lecture_allowed(enrollment, lecture_key) -> bool:
    return lecture_key not in locked_lecture_keys(enrollment, [lecture_key])


def watched_sessions(cohort_id, session_ids, user_ids) -> set:
    """(session_id, user_id) pairs where the person finished every lesson linked to the
    session: that counts as attending it."""
    from apps.learning.models import Enrollment, LectureProgress

    links: dict = {}
    for sid, key in SessionLesson.objects.filter(session_id__in=session_ids).values_list(
        "session_id", "lecture_key"
    ):
        links.setdefault(sid, set()).add(key)
    if not links:
        return set()
    course_id = LiveCohort.objects.filter(pk=cohort_id).values_list("course_id", flat=True).first()
    done: dict = {}
    for uid, key in (
        LectureProgress.objects.filter(
            enrollment__course_id=course_id,
            enrollment__user_id__in=user_ids,
            completed_at__isnull=False,
        )
        .exclude(enrollment__status=Enrollment.Status.REVOKED)
        .values_list("enrollment__user_id", "lecture_key")
    ):
        done.setdefault(uid, set()).add(key)
    return {(sid, uid) for sid, keys in links.items() for uid in user_ids if keys <= done.get(uid, set())}


# ------------------------------------------------------------------ console


def course_lessons(cohort_id) -> list[dict]:
    """The recorded lessons of the intake's course (live version), in course order."""
    from apps.catalog.models import Course, Lecture

    course_id = LiveCohort.objects.filter(pk=cohort_id).values_list("course_id", flat=True).first()
    version = Course.objects.filter(pk=course_id).values_list("live_version_id", flat=True).first()
    if version is None:
        return []
    rows = (
        Lecture.objects.filter(version_id=version)
        .order_by("section__position", "position")
        .values_list("lecture_key", "title", "section__title", "kind", "duration_sec")
    )
    return [
        {"key": k, "title": t, "section": s, "kind": kind, "duration_sec": d or 0}
        for k, t, s, kind, d in rows
    ]


def set_session_lessons(request, session_id, lecture_keys: list) -> list:
    from apps.platform.services import audit_request
    from core.errors import ServiceError

    session = Session.objects.select_related("cohort").filter(pk=session_id).first()
    if session is None:
        raise ServiceError("not_found", "Session not found.", status=404)
    keys = list(dict.fromkeys(lecture_keys))
    if len(keys) > 50:
        raise ServiceError("too_many", "Link up to 50 lessons to one session.", status=400)
    known = {str(r["key"]) for r in course_lessons(session.cohort_id)}
    if any(str(k) not in known for k in keys):
        raise ServiceError("not_in_course", "Pick lessons from this course.", status=400)
    SessionLesson.objects.filter(session=session).delete()
    SessionLesson.objects.bulk_create(
        SessionLesson(session=session, lecture_key=k, position=i) for i, k in enumerate(keys)
    )
    audit_request(
        request, "live_session_lessons_set", "session", session.id, data={"lessons": [str(k) for k in keys]}
    )
    return keys


# ------------------------------------------------------------------ employee view


def catch_up_for(attendee) -> list[dict]:
    """Sessions held before this person joined, each with its recorded lessons and whether
    they have finished them. Empty for someone who joined on time."""
    from apps.catalog.models import Course, Lecture
    from apps.learning.models import Enrollment, LectureProgress

    missed = list(missed_sessions(attendee).prefetch_related("lessons"))
    if not missed:
        return []
    version = (
        Course.objects.filter(pk=attendee.cohort.course_id).values_list("live_version_id", flat=True).first()
    )
    keys = {x.lecture_key for s in missed for x in s.lessons.all()}
    titles = dict(
        Lecture.objects.filter(version_id=version, lecture_key__in=keys).values_list("lecture_key", "title")
    )
    done = set(
        LectureProgress.objects.filter(
            enrollment__user_id=attendee.user_id,
            enrollment__course_id=attendee.cohort.course_id,
            completed_at__isnull=False,
            lecture_key__in=keys,
        )
        .exclude(enrollment__status=Enrollment.Status.REVOKED)
        .values_list("lecture_key", flat=True)
    )
    out = []
    for s in missed:
        lessons = [
            {"key": str(x.lecture_key), "title": titles[x.lecture_key], "completed": x.lecture_key in done}
            for x in sorted(s.lessons.all(), key=lambda x: x.position)
            if x.lecture_key in titles  # dropped from the course since: nothing to open
        ]
        out.append({
            "sequence": s.sequence,
            "title": s.title or f"Session {s.sequence}",
            "scheduled_at": s.scheduled_at,
            "lessons": lessons,
            "caught_up": bool(lessons) and all(x["completed"] for x in lessons),
        })  # fmt: skip
    return out
