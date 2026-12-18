"""Plain data objects returned by the application layer."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from ..domain.entities import EntryKind, TransactionRecord


@dataclass(frozen=True)
class LedgerRow:
    entry_id: int
    transaction_id: UUID
    transaction_type: str
    kind: EntryKind
    wallet_id: UUID
    delta: Decimal
    created_at: datetime


@dataclass(frozen=True)
class StatementLine:
    entry_id: int
    transaction_id: UUID
    transaction_type: str
    kind: EntryKind
    delta: Decimal
    balance_after: Decimal
    created_at: datetime


@dataclass(frozen=True)
class Statement:
    wallet_id: UUID
    owner: str
    balance: Decimal
    lines: list[StatementLine]


@dataclass(frozen=True)
class TransactionDetail:
    record: TransactionRecord
    entries: list[LedgerRow]


@dataclass(frozen=True)
class AuditEvent:
    id: int
    timestamp: datetime
    action: str
    actor: str
    transaction_id: UUID | None
    details: dict
