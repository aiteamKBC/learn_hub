"""Corporate charges are taken in GBP or USD only (manager's decision, 2026-12-08).

Company prices are set in GBP; the USD amount is derived from the daily exchange rate and
rounded up to a natural price — the same conversion the B2C catalogue uses. Every other
currency is shown to the buyer as an indicative estimate and is never charged.

Multi-payment plans (live deposit + instalments, staged instalment agreements) lock the
exchange rate at the first successful payment. The deposit is charged at today's rate and
that rate is persisted on the SeatPurchase (`fx_rate`); every scheduled instalment is then
derived from it with `charge_amount_at_rate`, so the admin pays the same per-GBP price for
every part even if ECB drifts in the months that follow.
"""

from __future__ import annotations

from decimal import Decimal

from apps.commerce import pricing
from core.errors import ServiceError
from core.money import is_payable


def require_payable(currency: str) -> str:
    """Normalise and check a chosen payment currency; raise if it is not GBP or USD."""
    code = (currency or "").upper()[:3]
    if not is_payable(code):
        raise ServiceError("bad_currency", "Payments are only taken in GBP or USD.", status=400)
    return code


def charge_amount(gbp_minor: int, currency: str, *, exponent: int = 2) -> int:
    """A GBP price -> the minor amount to charge in the chosen payable currency. GBP is
    returned unchanged; USD is converted at the day's rate and rounded to a natural price."""
    code = require_payable(currency)
    if code == "GBP":
        return gbp_minor
    rate = pricing.latest_rate(code)
    return pricing.natural_minor(pricing.to_major(gbp_minor, 2) * rate, exponent)


def charge_amount_at_rate(gbp_minor: int, currency: str, rate: Decimal, *, exponent: int = 2) -> int:
    """Convert a GBP amount using a rate locked earlier (e.g. the one saved on the
    deposit SeatPurchase). GBP ignores the rate; USD uses it instead of today's rate."""
    code = require_payable(currency)
    if code == "GBP":
        return gbp_minor
    if rate is None or rate <= 0:
        rate = pricing.latest_rate(code)
    return pricing.natural_minor(pricing.to_major(gbp_minor, 2) * Decimal(rate), exponent)


def rate_for(currency: str) -> Decimal:
    """Today's rate for a payable currency; 1 for GBP."""
    code = require_payable(currency)
    return Decimal(1) if code == "GBP" else pricing.latest_rate(code)
