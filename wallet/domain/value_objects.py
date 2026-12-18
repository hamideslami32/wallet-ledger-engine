"""Value objects and validation helpers of the domain layer."""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from .exceptions import InvalidAmount, InvalidPayload

_CENT = Decimal("0.01")
MAX_AMOUNT = Decimal("9999999999999.99")


def to_amount(value) -> Decimal:
    """Validate a monetary amount and return it as a Decimal with 2 places.

    Rules: a real number, strictly positive, at most 2 decimal places and not
    larger than ``MAX_AMOUNT``. Floats are accepted but converted through
    ``str`` so that ``0.1`` stays ``0.10``.
    """
    if value is None or isinstance(value, bool):
        raise InvalidAmount("amount is required")
    try:
        amount = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        raise InvalidAmount("amount is not a valid number") from None
    if not amount.is_finite():
        raise InvalidAmount("amount is not a valid number")
    if amount <= 0:
        raise InvalidAmount("amount must be greater than zero")
    try:
        rounded = amount.quantize(_CENT)
    except InvalidOperation:
        raise InvalidAmount("amount is too large") from None
    if rounded != amount:
        raise InvalidAmount("amount can have at most 2 decimal places")
    if rounded > MAX_AMOUNT:
        raise InvalidAmount("amount is too large")
    return rounded


def parse_uuid(value, name: str) -> uuid.UUID:
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except (ValueError, AttributeError):
        raise InvalidPayload(f"{name} must be a valid UUID") from None


@dataclass(frozen=True)
class LedgerEntry:
    """One signed movement of money on one wallet (+ credit / - debit)."""

    wallet_id: uuid.UUID
    delta: Decimal
