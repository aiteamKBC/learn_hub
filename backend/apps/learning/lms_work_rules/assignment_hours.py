"""Pinned source pure rules. Ownership, storage and bookings are verified locally."""

from datetime import date
from decimal import Decimal, InvalidOperation


def saved_daily_totals(*args, **kwargs):
    raise RuntimeError("Supply the local learner's aggregated assignment hours")


DAILY_LIMIT = Decimal("8")


def daily_totals(entries):
    totals = {}
    for entry in entries if isinstance(entries, list) else []:
        if not isinstance(entry, dict):
            continue
        try:
            day = date.fromisoformat(entry.get("date", "")).isoformat()
            hours = Decimal(str(entry.get("hours", "")))
        except (TypeError, ValueError, InvalidOperation):
            continue
        if hours.is_finite() and hours > 0:
            totals[day] = totals.get(day, Decimal(0)) + hours
    return totals


def daily_limit_error(entries, existing=None):
    existing = existing or {}
    for day, hours in sorted(daily_totals(entries).items()):
        used = Decimal(str(existing.get(day, 0)))
        if used + hours > DAILY_LIMIT:
            remaining = max(Decimal(0), DAILY_LIMIT - used)
            return (
                f"{day}: maximum 8 hours per day across all your assignments, including saved drafts. "
                f"Other topics and assignments use {used.normalize():f} hours; "
                f"this topic can claim up to {remaining.normalize():f} hours on this date."
            )
    return ""
