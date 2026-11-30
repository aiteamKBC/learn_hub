"""Corporate background jobs."""

from celery import shared_task


@shared_task(name="corporate.live_renewal_reminders")
def live_renewal_reminders() -> int:
    """Daily: remind buyers a week before the months they paid for on a live course end."""
    from .live_renewals import send_due_reminders

    return send_due_reminders()


@shared_task(name="corporate.live_certificates")
def live_certificates() -> dict:
    """Daily: issue live part and final certificates that became due."""
    from core.tenancy import tenant_context

    from .live_certificates import issue_all

    with tenant_context(staff=True):
        return issue_all()
