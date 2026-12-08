"""Money helpers. Every amount is a Decimal with 3 decimal places (OMR baisa precision)."""
from decimal import ROUND_HALF_UP, Decimal

Q = Decimal("0.001")
ZERO = Decimal("0.000")


def d(value: object) -> Decimal:
    if isinstance(value, Decimal):
        return value.quantize(Q, rounding=ROUND_HALF_UP)
    return Decimal(str(value or 0)).quantize(Q, rounding=ROUND_HALF_UP)


def vat(amount: Decimal, rate: Decimal) -> Decimal:
    return d(amount * rate / Decimal(100))


def fmt(amount: Decimal, currency: str = "OMR") -> str:
    return f"{currency} {d(amount):,.3f}"
