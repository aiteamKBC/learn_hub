"""Private, temporary access to the workspace picker. Role permissions stay unchanged."""

import hashlib
import hmac

from django.conf import settings
from django.contrib.auth import logout
from django.core import signing
from django.middleware.csrf import CsrfViewMiddleware

from core.errors import ServiceError

COOKIE = "learnhub_workspace_preview"
SESSION_ACTOR = "workspace_preview_actor"
MAX_AGE = 8 * 60 * 60
SALT = "learnhub.workspace-preview.v1"


def local_enabled() -> bool:
    return bool(settings.DEBUG and getattr(settings, "DEV_ACTOR_SWITCH", False))


def enabled() -> bool:
    return local_enabled() or bool(getattr(settings, "WORKSPACE_PREVIEW_ENABLED", False))


def direct_entry_enabled() -> bool:
    """An explicit test-site setting; ordinary/private installations stay gated."""
    return bool(
        getattr(settings, "WORKSPACE_PREVIEW_ENABLED", False)
        and getattr(settings, "WORKSPACE_PREVIEW_PUBLIC", False)
        and settings.MAIL_MODE == "console"
        and (not settings.STRIPE_SECRET_KEY or settings.STRIPE_SECRET_KEY.startswith("sk_test_"))
    )


def _grant() -> str:
    secret = getattr(settings, "WORKSPACE_PREVIEW_SECRET", "")
    return hmac.new(secret.encode(), SALT.encode(), hashlib.sha256).hexdigest()


def allowed(request) -> bool:
    if local_enabled() or direct_entry_enabled():
        return True
    if not enabled() or len(getattr(settings, "WORKSPACE_PREVIEW_SECRET", "")) < 50:
        return False
    try:
        grant = signing.loads(request.COOKIES.get(COOKIE, ""), salt=SALT, max_age=MAX_AGE)
        return isinstance(grant, str) and hmac.compare_digest(grant, _grant())
    except (signing.BadSignature, TypeError, ValueError):
        return False


def require_access(request) -> None:
    if not enabled():
        raise ServiceError("workspace_disabled", "Workspace preview is off.", status=404)
    if not allowed(request):
        raise ServiceError(
            "workspace_locked", "Open your private workspace link to enable preview.", status=403
        )


def require_csrf(request) -> None:
    # Anonymous Ninja operations need a CSRF check when they create real sessions.
    if CsrfViewMiddleware(lambda r: None).process_view(request, lambda r: None, (), {}) is not None:
        raise ServiceError("csrf_failed", "Refresh this page and try again.", status=403)


def activate(request, secret: str, response):
    if not enabled():
        raise ServiceError("workspace_disabled", "Workspace preview is off.", status=404)
    expected = getattr(settings, "WORKSPACE_PREVIEW_SECRET", "")
    if not local_enabled() and (
        len(expected) < 50 or not hmac.compare_digest(secret.encode(), expected.encode())
    ):
        raise ServiceError("workspace_locked", "This workspace link is invalid or has expired.", status=403)
    response.set_cookie(
        COOKIE,
        signing.dumps(_grant(), salt=SALT),
        max_age=MAX_AGE,
        secure=not settings.DEBUG,
        httponly=True,
        samesite="Strict",
        path="/",
    )
    response["Cache-Control"] = "private, no-store"
    return response


class WorkspacePreviewSessionMiddleware:
    """Disabling preview or expiring/rotating its grant also ends its actor sessions."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.session.get(SESSION_ACTOR) and not allowed(request):
            logout(request)
        return self.get_response(request)
