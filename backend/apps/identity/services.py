"""Business logic that WRITES (identity). Endpoints call these; keep Ninja out of here."""

from django.db import transaction
from django.utils import timezone

from core.errors import ServiceError

from .models import User


@transaction.atomic
def anonymize(*, user: User) -> None:
    """Right to erasure (decision 8): personal details are removed from the ONE place
    they live (identity); learning, purchases and compliance records stay as anonymous
    history. Certificates keep the printed name: the documented exception, because a
    certificate is a public record the person was issued."""
    if user.is_staff:
        raise ServiceError("staff", "Remove staff rights before anonymising this account.")
    if user.anonymized_at:
        return
    from allauth.account.models import EmailAddress
    from allauth.mfa.models import Authenticator
    from allauth.socialaccount.models import SocialAccount

    EmailAddress.objects.filter(user=user).delete()
    SocialAccount.objects.filter(user=user).delete()
    Authenticator.objects.filter(user=user).delete()
    user.email = f"deleted-{user.id.hex}@deleted.invalid"
    user.full_name = "Deleted user"
    user.avatar_url = ""
    user.linkedin_url = ""
    user.is_active = False
    user.anonymized_at = timezone.now()
    user.set_unusable_password()
    user.save()
    # is_active=False: Django treats every existing session of this user as signed out


def set_active(*, user: User, active: bool) -> None:
    if user.is_staff and not active:
        raise ServiceError("staff", "Remove staff rights before suspending this account.")
    User.objects.filter(pk=user.pk).update(is_active=active)


LINKEDIN_HOSTS = ("linkedin.com", "www.linkedin.com")


def clean_linkedin(raw: str | None) -> str:
    """A LinkedIn profile link, tidied to https://www.linkedin.com/in/<handle>.
    '' clears it. Anything that is not a personal profile link is refused."""
    import re
    from urllib.parse import urlsplit

    from core import html

    text = html.plain(raw or "", 300).strip()
    if not text:
        return ""
    if "://" not in text:
        text = "https://" + text
    parts = urlsplit(text)
    host = (parts.hostname or "").lower()
    if host.endswith(".linkedin.com") and host not in LINKEDIN_HOSTS:
        host = "www.linkedin.com"  # e.g. uk.linkedin.com
    match = re.fullmatch(r"/in/([A-Za-z0-9\-_%.]{3,100})/?", parts.path or "")
    if parts.scheme not in ("http", "https") or host not in LINKEDIN_HOSTS or not match:
        raise ServiceError("bad_linkedin", "Enter a LinkedIn profile link, like linkedin.com/in/your-name.")
    return f"https://www.linkedin.com/in/{match.group(1)}"
