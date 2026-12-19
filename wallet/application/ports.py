"""Ports (interfaces) required by the application layer.

The infrastructure layer provides the implementations (Dependency Inversion).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Sequence
from uuid import UUID

from ..domain.entities import EntryKind, TransactionRecord, Wallet
from ..domain.value_objects import LedgerEntry
from .dto import AuditEvent, LedgerRow


class UnitOfWork(ABC):
    """Atomic block: everything inside commits together or not at all."""

    @abstractmethod
    def __enter__(self) -> "UnitOfWork":
        ...

    @abstractmethod
    def __exit__(self, exc_type, exc, tb):
        ...


class WalletRepository(ABC):
    @abstractmethod
    def add(self, wallet: Wallet) -> None: ...

    @abstractmethod
    def get(self, wallet_id: UUID) -> Wallet: ...

    @abstractmethod
    def get_for_update(self, wallet_id: UUID) -> Wallet:
        """Load and lock the wallet until the end of the unit of work."""

    @abstractmethod
    def list_all(self) -> list[Wallet]: ...

    @abstractmethod
    def save(self, wallet: Wallet) -> None: ...


class TransactionRepository(ABC):
    @abstractmethod
    def add(self, record: TransactionRecord) -> None: ...

    @abstractmethod
    def get(self, transaction_id: UUID) -> TransactionRecord: ...

    @abstractmethod
    def get_for_update(self, transaction_id: UUID) -> TransactionRecord: ...

    @abstractmethod
    def list_recent(self, limit: int) -> list[TransactionRecord]:
        """Newest first."""

    @abstractmethod
    def save(self, record: TransactionRecord) -> None:
        """Persist status changes only (the rest of a record is immutable)."""

    @abstractmethod
    def add_entries(
        self, transaction_id: UUID, entries: Sequence[LedgerEntry], kind: EntryKind
    ) -> None: ...

    @abstractmethod
    def list_entries_for_wallet(self, wallet_id: UUID) -> list[LedgerRow]: ...

    @abstractmethod
    def list_entries_for_transaction(self, transaction_id: UUID) -> list[LedgerRow]: ...


class AuditRepository(ABC):
    @abstractmethod
    def append(
        self, action: str, actor: str, transaction_id: UUID | None, details: dict
    ) -> None: ...

    @abstractmethod
    def list(self, transaction_id: UUID | None = None) -> list[AuditEvent]: ...
