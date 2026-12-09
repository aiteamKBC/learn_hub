"""Which currency to charge in, for this request.

Manager's decision (2026-12-08): money is only ever taken in GBP or USD. GBP is the base
price; USD is derived from it by the daily rate. Every other currency is shown to the buyer
as an indicative estimate only (see apps/commerce/estimate.py) and is never charged.
"""

from apps.commerce.models import Currency

BASE = "GBP"
# The only currencies a real payment can be taken in, anywhere (B2C and B2B).
PAYABLE = ("GBP", "USD")


def is_payable(code: str | None) -> bool:
    """True only for a currency we actually charge in (GBP or USD)."""
    return bool(code) and code.upper()[:3] in PAYABLE


def request_currency(request, wanted: str | None = None) -> dict:
    """The currency to CHARGE in for this request: only GBP or USD. Honours ?currency= / the
    user's preference / Settings > default currency when that choice is payable, else GBP.
    A non-payable choice (e.g. a legacy EUR preference) falls back to the base currency."""
    from apps.platform.services import get_setting

    user = getattr(request, "user", None)
    candidates = [
        wanted,
        getattr(user, "preferred_currency", None) if user and user.is_authenticated else None,
        get_setting("general.default_currency"),
        BASE,
    ]
    for code in candidates:
        if not is_payable(code):
            continue
        row = (
            Currency.objects.filter(code=code.upper()[:3], is_active=True).values("code", "exponent").first()
        )
        if row:
            return row
    return {"code": BASE, "exponent": 2}
