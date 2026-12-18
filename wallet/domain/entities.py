"""Domain entities. Pure Python: no Django, no I/O."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum

from .exceptions import InsufficientFunds, InvalidPayload, TransactionAlreadyReversed
from .value_objects import to_amount

ZERO = Decimal("0.00")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Wallet:
    """Aggregate root of the money model; also the *Receiver* of the commands.

    Invariant: ``balance`` is never negative.
    """

    id: uuid.UUID
    owner: str
    balance: Decimal = ZERO

    @classmethod
    def open(cls, owner) -> "Wallet":
        if not isinstance(owner, str) or not owner.strip():
            raise InvalidPayload("owner is required")
        if len(owner.strip()) > 120:
            raise InvalidPayload("owner is too long")
        return cls(id=uuid.uuid4(), owner=owner.strip())

    def deposit(self, amount) -> None:
        self.balance += to_amount(amount)

    def withdraw(self, amount) -> None:
        amount = to_amount(amount)
        if amount > self.balance:
            raise InsufficientFunds(
                f"wallet {self.id} has {self.balance}, cannot withdraw {amount}"
            )
        self.balance -= amount


class TransactionStatus(str, Enum):
    COMPLETED = "COMPLETED"
    REVERSED = "REVERSED"


class EntryKind(str, Enum):
    POSTING = "POSTING"    # created when a command is executed
    REVERSAL = "REVERSAL"  # compensating entry created when it is undone


@dataclass
class TransactionRecord:
    """Persistent trace of an executed command (the serialised Command)."""

    id: uuid.UUID
    type: str
    payload: dict
    actor: str
    status: TransactionStatus = TransactionStatus.COMPLETED
    created_at: datetime = field(default_factory=utcnow)
    reversed_at: datetime | None = None

    @classmethod
    def new(cls, type: str, payload: dict, actor: str) -> "TransactionRecord":
        return cls(id=uuid.uuid4(), type=type, payload=payload, actor=actor)

    def ensure_reversible(self) -> None:
        """Business rule: a transaction can be reversed only once."""
        if self.status is TransactionStatus.REVERSED:
            raise TransactionAlreadyReversed(f"transaction {self.id} is already reversed")

    def mark_reversed(self) -> None:
        self.ensure_reversible()
        self.status = TransactionStatus.REVERSED
        self.reversed_at = utcnow()
