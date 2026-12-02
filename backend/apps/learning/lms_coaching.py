"""Real local coach availability and owned bookings; no source/Graph calendar writes."""

from datetime import datetime, time, timedelta
from urllib.parse import urlsplit
from uuid import UUID
from zoneinfo import ZoneInfo

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone

from apps.identity.models import InstructorProfile, User
from core import cursor as keyset
from core.errors import ServiceError

from .lms_services import access_for
from .lms_work import lock_learner
from .lms_work_models import LmsCoachingBooking, LmsCoachingSlot, LmsSubmission
from .lms_work_rules.booking_calendar import booking_date_restriction
from .lms_work_rules.monthly_assignment import coaching_booking_windows

LONDON = ZoneInfo("Europe/London")


def available(*, user, access_id, month, cursor=None):
    access = access_for(user, access_id)
    windows = coaching_booking_windows(month)
    if not windows:
        raise ServiceError("invalid_month", "Choose a valid assignment month.")
    rows = (
        LmsCoachingSlot.objects.filter(
            source_course_id=access.source_course_id,
            cancelled_at__isnull=True,
            reserved_at__isnull=True,
            starts_at__gt=timezone.now(),
        )
        .select_related("coach")
        .order_by("starts_at", "id")
    )
    eligible = Q()
    for first, last in windows:
        eligible |= Q(
            starts_at__gte=datetime.combine(first, time.min, tzinfo=LONDON),
            starts_at__lt=datetime.combine(last + timedelta(days=1), time.min, tzinfo=LONDON),
        )
    rows = rows.filter(eligible, coach__is_active=True)
    position = keyset.decode(cursor, 2)
    if position:
        try:
            at = datetime.fromisoformat(position[0])
            identity = UUID(position[1])
            if timezone.is_naive(at):
                raise ValueError()
        except (ValueError, TypeError):
            raise ServiceError("bad_cursor", "Invalid coaching page.") from None
        rows = rows.filter(Q(starts_at__gt=at) | Q(starts_at=at, id__gt=identity))
    candidates = list(rows[:51])
    result = []
    for slot in candidates[:50]:
        day = slot.starts_at.astimezone(LONDON).date()
        if any(first <= day <= last for first, last in windows) and not booking_date_restriction(
            day, today=timezone.now().astimezone(LONDON).date()
        ):
            result.append(
                {
                    "id": slot.pk,
                    "coach_name": slot.coach.full_name,
                    "starts_at": slot.starts_at,
                    "ends_at": slot.ends_at,
                }
            )
    return {
        "items": result,
        "next_cursor": keyset.encode(candidates[49].starts_at, candidates[49].pk)
        if len(candidates) > 50
        else None,
    }


@transaction.atomic
def create_slot(*, by, source_course, coach_id, starts_at, ends_at, join_url=""):
    if not by.is_active or not by.is_staff:
        raise ServiceError(
            "forbidden", "Only an administrator can publish coaching availability.", status=403
        )
    coach = get_object_or_404(User, pk=coach_id, is_active=True)
    if not coach.is_staff and not InstructorProfile.objects.filter(user=coach, status="approved").exists():
        raise ServiceError("invalid_coach", "Choose an active staff member or instructor.")
    if (
        timezone.is_naive(starts_at)
        or timezone.is_naive(ends_at)
        or starts_at <= timezone.now()
        or ends_at <= starts_at
        or ends_at - starts_at > timedelta(days=1)
    ):
        raise ServiceError("invalid_slot", "Choose a future start and end, with an explicit timezone.")
    day = starts_at.astimezone(LONDON).date()
    restriction = booking_date_restriction(day, today=timezone.now().astimezone(LONDON).date())
    if restriction:
        raise ServiceError(restriction.code, restriction.message)
    if join_url:
        try:
            url = urlsplit(join_url)
            valid = (
                url.scheme == "https"
                and url.hostname
                and not url.username
                and not url.password
                and url.port in (None, 443)
            )
        except ValueError:
            valid = False
        if not valid:
            raise ServiceError("invalid_meeting_link", "Use a valid HTTPS meeting link.")
    lock_learner("coach:" + str(coach.pk))
    if LmsCoachingSlot.objects.filter(
        coach=coach, cancelled_at__isnull=True, starts_at__lt=ends_at, ends_at__gt=starts_at
    ).exists():
        raise ServiceError("coach_busy", "This coach already has overlapping availability.", status=409)
    return LmsCoachingSlot.objects.create(
        source_course=source_course, coach=coach, starts_at=starts_at, ends_at=ends_at, join_url=join_url
    )


def book(*, user, access_id, slot_id, month):
    windows = coaching_booking_windows(month)
    if not windows:
        raise ServiceError("invalid_month", "Choose a valid assignment month.")
    try:
        with transaction.atomic():
            lock_learner(user.pk)
            access = access_for(user, access_id, lock=True)
            slot = get_object_or_404(
                LmsCoachingSlot.objects.select_for_update(),
                pk=slot_id,
                source_course_id=access.source_course_id,
                cancelled_at__isnull=True,
                coach__is_active=True,
            )
            own = LmsCoachingBooking.objects.filter(
                slot=slot, access=access, status__in=["confirmed", "completed"]
            ).first()
            if own:
                return own
            now = timezone.now()
            day = slot.starts_at.astimezone(LONDON).date()
            if (
                slot.reserved_at
                or slot.starts_at <= now
                or not any(first <= day <= last for first, last in windows)
                or booking_date_restriction(day, today=now.astimezone(LONDON).date())
            ):
                raise ServiceError(
                    "slot_unavailable",
                    "This coaching slot is unavailable for your assignment month.",
                    status=409,
                )
            if LmsCoachingBooking.objects.filter(
                user=user,
                status__in=["confirmed", "completed"],
                slot__cancelled_at__isnull=True,
                slot__starts_at__lt=slot.ends_at,
                slot__ends_at__gt=slot.starts_at,
            ).exists():
                raise ServiceError(
                    "learner_busy", "You already have a coaching meeting at this time.", status=409
                )
            row = LmsCoachingBooking.objects.create(access=access, user=user, org_id=access.org_id, slot=slot)
            slot.reserved_at = now
            slot.save(update_fields=["reserved_at", "updated_at"])
            return row
    except IntegrityError:
        raise ServiceError(
            "slot_unavailable", "This coaching slot was just booked. Choose another.", status=409
        ) from None


@transaction.atomic
def cancel(*, user, access_id, booking_id):
    lock_learner(user.pk)
    access = access_for(user, access_id, lock=True)
    row = get_object_or_404(LmsCoachingBooking.objects.select_for_update(), pk=booking_id, access=access)
    slot = LmsCoachingSlot.objects.select_for_update().get(pk=row.slot_id)
    if row.status == "cancelled":
        return row
    if row.status == "completed" or slot.starts_at <= timezone.now():
        raise ServiceError("booking_started", "This coaching meeting has already started.", status=409)
    if LmsSubmission.objects.filter(
        user=user,
        status__in=["submitted", "accepted", "partial"],
        payload__monthlyAssignment__meetingKey=str(row.pk),
    ).exists():
        raise ServiceError(
            "booking_in_use",
            "This meeting is part of submitted work. Ask your reviewer before changing it.",
            status=409,
        )
    row.status = "cancelled"
    row.cancelled_at = timezone.now()
    row.save(update_fields=["status", "cancelled_at", "updated_at"])
    slot.reserved_at = None
    slot.save(update_fields=["reserved_at", "updated_at"])
    return row


@transaction.atomic
def cancel_slot(*, by, source_course_id, slot_id):
    if not by.is_active or not by.is_staff:
        raise ServiceError("forbidden", "Only an administrator can change coaching availability.", status=403)
    slot = get_object_or_404(
        LmsCoachingSlot.objects.select_for_update(), pk=slot_id, source_course_id=source_course_id
    )
    if slot.reserved_at:
        raise ServiceError(
            "slot_booked",
            "A learner has booked this time. Review the booking before changing it.",
            status=409,
        )
    slot.cancelled_at = slot.cancelled_at or timezone.now()
    slot.save(update_fields=["cancelled_at", "updated_at"])
    return slot
