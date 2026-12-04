"""Source teaching dates classify deliveries independently of publication readiness."""

from datetime import date
from zoneinfo import ZoneInfo

from django.utils import timezone


def teaching_status(data, *, has_videos, today=None):
    today = today or timezone.localdate(timezone=ZoneInfo("Europe/London"))

    def day(value):
        try:
            return date.fromisoformat(str(value or "")[:10])
        except ValueError:
            return None

    start = day(data.get("teaching_start_date")) or day(data.get("start_date"))
    end = day(data.get("end_date"))
    last = day(data.get("last_live_date"))
    active_until = end or last
    active = bool(start and start <= today and active_until and today <= active_until)
    status = "review"
    if start and start > today:
        # A planned module need not have sessions, materials or a Bunny collection yet.
        status = "future"
    elif end and end <= today and has_videos:
        status = "recorded"
        active = False
    elif active:
        status = "mix" if has_videos else "live"
    return {
        "start_date": start.isoformat() if start else "",
        "end_date": end.isoformat() if end else "",
        "last_live_date": last.isoformat() if last else "",
        "teaching_active": active,
        "activity_status": status,
    }
