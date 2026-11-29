"""Staff invite someone to teach (console > Instructors > Add instructor).

The emailed link is a signed, time-limited token (Django's signing with the SECRET_KEY)
naming an InstructorInvite row, so nothing secret is stored and a changed or expired link
is refused. The row lets staff see pending invitations, resend them (a fresh 7 days) and
cancel them (every link for it stops working). Accepting needs the signed-in account to
own the invited email address; it then becomes an approved marketplace instructor with
the platform's default rate.
"""

import hashlib
from datetime import timedelta

from django.conf import settings
from django.core import signing
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import connection, transaction
from django.utils import timezone

from core.errors import ServiceError
from core.tenancy import tenant_context

from .models import InstructorInvite, InstructorProfile, User

SALT = "lms.instructor-invite"
MAX_AGE = 7 * 24 * 3600  # 7 days, like company invites


def make_token(*, email: str, invited_by, invite_id=None, revision=None) -> str:
    data = {"email": email.strip().lower(), "by": str(invited_by.id)}
    if invite_id:
        data["id"] = str(invite_id)
    if revision is not None:
        data["revision"] = revision
    return signing.dumps(data, salt=SALT, compress=True)


def read_token(token: str) -> dict:
    try:
        data = signing.loads(token, salt=SALT, max_age=MAX_AGE)
    except signing.SignatureExpired as e:
        raise ServiceError(
            "invite_expired", "This invitation has expired. Ask for a new one.", status=404
        ) from e
    except signing.BadSignature as e:
        raise ServiceError("invite_invalid", "This invitation is not valid.", status=404) from e
    if not isinstance(data, dict) or not data.get("id"):
        raise ServiceError("invite_invalid", "Ask staff to resend this invitation.", status=404)
    with tenant_context(staff=True):
        invite = InstructorInvite.objects.filter(pk=data["id"]).first()
        _validate_invite(invite, data)
    return data


def _validate_invite(invite, data):
    if invite is None or invite.email.casefold() != data.get("email", "").casefold():
        raise ServiceError("invite_invalid", "This invitation is not valid.", status=404)
    if invite.cancelled_at or invite.accepted_at:
        raise ServiceError("invite_closed", "This invitation was already accepted or cancelled.", status=409)
    if invite.expires_at <= timezone.now():
        raise ServiceError("invite_expired", "This invitation expired. Ask for a new one.", status=404)
    legacy_first_send = "revision" not in data and invite.send_count == 1
    if data.get("revision") != invite.send_count and not legacy_first_send:
        raise ServiceError("invite_replaced", "Use the newest invitation email or ask staff to resend it.", status=409)


def _lock_email(email):
    # Also serializes the first invite, when there is no row to lock. No schema change.
    key = int.from_bytes(hashlib.sha256(("instructor-invite:" + email.casefold()).encode()).digest()[:8], signed=True)
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [key])


def _check_invitable(email: str) -> None:
    if User.objects.filter(email__iexact=email).filter(is_active=False).exists():
        raise ServiceError("account_inactive", "This account is inactive. Resolve its account status first.")
    profile = InstructorProfile.objects.filter(user__email__iexact=email).first()
    if profile and profile.status == InstructorProfile.Status.APPROVED:
        raise ServiceError("already_instructor", "This person is already an instructor.")
    if profile and profile.status == InstructorProfile.Status.SUSPENDED:
        raise ServiceError("suspended", "This instructor is suspended. Reactivate them instead.")


@transaction.atomic
def send_invite(*, email: str, name: str, invited_by) -> str:
    """Records the invitation (one pending row per email) and emails the link after the
    transaction commits. Returns the token (tests)."""
    email = email.strip().lower()
    try:
        validate_email(email)
    except ValidationError as exc:
        raise ServiceError("bad_email", "Enter a valid email address.") from exc
    _lock_email(email)
    _check_invitable(email)
    now = timezone.now()
    invite = InstructorInvite.objects.filter(
        email__iexact=email, accepted_at__isnull=True, cancelled_at__isnull=True
    ).first()
    if invite:
        raise ServiceError("invite_exists", "An invitation already exists. Resend or cancel it from Invitations.", status=409)
    else:
        invite = InstructorInvite.objects.create(email=email, name=name.strip(), invited_by=invited_by, sent_at=now,
                                                 expires_at=now + timedelta(seconds=MAX_AGE))  # fmt: skip
    return _email(invite, invited_by)


@transaction.atomic
def resend(*, invite: InstructorInvite, by) -> InstructorInvite:
    _lock_email(invite.email)
    invite = InstructorInvite.objects.select_for_update().get(pk=invite.pk)
    if invite.accepted_at or invite.cancelled_at:
        raise ServiceError("invite_closed", "This invitation is no longer pending.", status=409)
    _check_invitable(invite.email)
    now = timezone.now()
    invite.sent_at, invite.expires_at, invite.send_count = (
        now,
        now + timedelta(seconds=MAX_AGE),
        invite.send_count + 1,
    )
    invite.save(update_fields=["sent_at", "expires_at", "send_count", "updated_at"])
    _email(invite, by)
    return invite


@transaction.atomic
def cancel(*, invite: InstructorInvite) -> InstructorInvite:
    _lock_email(invite.email)
    invite = InstructorInvite.objects.select_for_update().get(pk=invite.pk)
    if invite.accepted_at:
        raise ServiceError("invite_closed", "This invitation was already accepted.", status=409)
    if not invite.cancelled_at:
        invite.cancelled_at = timezone.now()
        invite.save(update_fields=["cancelled_at", "updated_at"])
    return invite


def _email(invite: InstructorInvite, sender) -> str:
    from apps.platform.services import get_setting

    email, name, invited_by = invite.email, invite.name, sender
    token = make_token(email=email, invited_by=invited_by, invite_id=invite.id, revision=invite.send_count)
    platform = get_setting("general.platform_name")
    inviter = invited_by.full_name or "The team"
    link = f"{settings.FRONTEND_URL}/teach/invite/{token}"
    hello = f"Hello {name.strip()}," if name.strip() else "Hello,"
    transaction.on_commit(lambda: send_mail(
        f"{inviter} invited you to teach on {platform}",
        f"{hello}\n\n{inviter} has invited you to teach on {platform}.\n\n"
        f"Accept the invitation (valid for 7 days):\n{link}\n\n"
        "Sign in or create an account with this email address. If you were not expecting this, ignore this email.",
        None, [email], fail_silently=False,
    ))  # fmt: skip
    return token


def preview(token: str) -> dict:
    data = read_token(token)
    return {"email": data["email"]}


@transaction.atomic
def accept(*, token: str, user) -> InstructorProfile:
    from apps.engagement.notify import notify
    from apps.payouts import services as payouts

    data = read_token(token)
    if not user.is_active or user.anonymized_at:
        raise ServiceError("account_inactive", "This account cannot accept invitations.", status=403)
    if data["email"].casefold() != user.email.casefold():
        raise ServiceError("wrong_account", f"This invitation is for {data['email']}. Sign in with that address.",
                           status=403)  # fmt: skip
    with tenant_context(user_id=user.id, staff=True):  # a narrow, validated write on the user's own profile
        _lock_email(data["email"])
        invite = InstructorInvite.objects.select_for_update().filter(pk=data["id"]).first()
        _validate_invite(invite, data)
        current_user = User.objects.select_for_update().get(pk=user.pk)
        if not current_user.is_active or current_user.anonymized_at or current_user.email.casefold() != data["email"].casefold():
            raise ServiceError("account_changed", "Your account changed. Sign in again before accepting.", status=409)
        profile, _ = InstructorProfile.objects.select_for_update().get_or_create(user=user)
        if profile.status == InstructorProfile.Status.SUSPENDED:
            raise ServiceError(
                "suspended", "Your teaching account is suspended. Contact support.", status=403
            )
        if profile.status != InstructorProfile.Status.APPROVED:
            profile.status, profile.approved_at = InstructorProfile.Status.APPROVED, timezone.now()
            profile.public_slug = profile.public_slug or f"i-{user.id.hex[-12:]}"
            if profile.platform_fee_bps is None:
                profile.platform_fee_bps = payouts.default_fee_bps()
            profile.save()
            notify(
                [user.id], "instructor_approved", {}, url="/studio", dedupe=f"instructor-approved:{user.id}"
            )
        invite.accepted_at = timezone.now()
        invite.save(update_fields=["accepted_at", "updated_at"])
    return profile
