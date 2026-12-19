"""Django ORM implementations of the application ports."""
from __future__ import annotations

from typing import Sequence
from uuid import UUID

from django.db import transaction

from ..application.dto import AuditEvent, LedgerRow
from ..application.ports import (
    AuditRepository,
    TransactionRepository,
    UnitOfWork,
    WalletRepository,
)
from ..domain.entities import EntryKind, TransactionRecord, TransactionStatus, Wallet
from ..domain.exceptions import TransactionNotFound, WalletNotFound
from ..domain.value_objects import LedgerEntry
from .orm_models import AuditLogModel, LedgerEntryModel, TransactionModel, WalletModel


class DjangoUnitOfWork(UnitOfWork):
    """Maps the UnitOfWork port to ``transaction.atomic`` (re-entrant)."""

    def __init__(self) -> None:
        self._stack: list = []

    def __enter__(self):
        atomic = transaction.atomic()
        atomic.__enter__()
        self._stack.append(atomic)
        return self

    def __exit__(self, exc_type, exc, tb):
        return self._stack.pop().__exit__(exc_type, exc, tb)


def _wallet_to_domain(row: WalletModel) -> Wallet:
    return Wallet(id=row.id, owner=row.owner, balance=row.balance)


def _tx_to_domain(row: TransactionModel) -> TransactionRecord:
    return TransactionRecord(
        id=row.id,
        type=row.type,
        payload=row.payload,
        actor=row.actor,
        status=TransactionStatus(row.status),
        created_at=row.created_at,
        reversed_at=row.reversed_at,
    )


def _entry_to_row(entry: LedgerEntryModel) -> LedgerRow:
    return LedgerRow(
        entry_id=entry.id,
        transaction_id=entry.transaction_id,
        transaction_type=entry.transaction.type,
        kind=EntryKind(entry.kind),
        wallet_id=entry.wallet_id,
        delta=entry.delta,
        created_at=entry.created_at,
    )


class DjangoWalletRepository(WalletRepository):
    def add(self, wallet: Wallet) -> None:
        WalletModel.objects.create(id=wallet.id, owner=wallet.owner, balance=wallet.balance)

    def get(self, wallet_id: UUID) -> Wallet:
        try:
            return _wallet_to_domain(WalletModel.objects.get(pk=wallet_id))
        except WalletModel.DoesNotExist:
            raise WalletNotFound(f"wallet {wallet_id} not found") from None

    def get_for_update(self, wallet_id: UUID) -> Wallet:
        try:
            row = WalletModel.objects.select_for_update().get(pk=wallet_id)
        except WalletModel.DoesNotExist:
            raise WalletNotFound(f"wallet {wallet_id} not found") from None
        return _wallet_to_domain(row)

    def save(self, wallet: Wallet) -> None:
        WalletModel.objects.filter(pk=wallet.id).update(balance=wallet.balance)

    def list_all(self) -> list[Wallet]:
        return [_wallet_to_domain(row) for row in WalletModel.objects.order_by("created_at")]


class DjangoTransactionRepository(TransactionRepository):
    def add(self, record: TransactionRecord) -> None:
        TransactionModel.objects.create(
            id=record.id,
            type=record.type,
            payload=record.payload,
            actor=record.actor,
            status=record.status.value,
            created_at=record.created_at,
            reversed_at=record.reversed_at,
        )

    def get(self, transaction_id: UUID) -> TransactionRecord:
        try:
            return _tx_to_domain(TransactionModel.objects.get(pk=transaction_id))
        except TransactionModel.DoesNotExist:
            raise TransactionNotFound(f"transaction {transaction_id} not found") from None

    def get_for_update(self, transaction_id: UUID) -> TransactionRecord:
        try:
            row = TransactionModel.objects.select_for_update().get(pk=transaction_id)
        except TransactionModel.DoesNotExist:
            raise TransactionNotFound(f"transaction {transaction_id} not found") from None
        return _tx_to_domain(row)

    def list_recent(self, limit: int) -> list[TransactionRecord]:
        rows = TransactionModel.objects.order_by("-created_at")[:limit]
        return [_tx_to_domain(row) for row in rows]

    def save(self, record: TransactionRecord) -> None:
        TransactionModel.objects.filter(pk=record.id).update(
            status=record.status.value, reversed_at=record.reversed_at
        )

    def add_entries(
        self, transaction_id: UUID, entries: Sequence[LedgerEntry], kind: EntryKind
    ) -> None:
        LedgerEntryModel.objects.bulk_create(
            [
                LedgerEntryModel(
                    transaction_id=transaction_id,
                    wallet_id=e.wallet_id,
                    delta=e.delta,
                    kind=kind.value,
                )
                for e in entries
            ]
        )

    def list_entries_for_wallet(self, wallet_id: UUID) -> list[LedgerRow]:
        qs = (
            LedgerEntryModel.objects.filter(wallet_id=wallet_id)
            .select_related("transaction")
            .order_by("id")
        )
        return [_entry_to_row(e) for e in qs]

    def list_entries_for_transaction(self, transaction_id: UUID) -> list[LedgerRow]:
        qs = (
            LedgerEntryModel.objects.filter(transaction_id=transaction_id)
            .select_related("transaction")
            .order_by("id")
        )
        return [_entry_to_row(e) for e in qs]


class DjangoAuditRepository(AuditRepository):
    def append(self, action, actor, transaction_id, details) -> None:
        AuditLogModel.objects.create(
            action=action, actor=actor, transaction_id=transaction_id, details=details
        )

    def list(self, transaction_id: UUID | None = None) -> list[AuditEvent]:
        qs = AuditLogModel.objects.all()
        if transaction_id is not None:
            qs = qs.filter(transaction_id=transaction_id)
        return [
            AuditEvent(
                id=row.id,
                timestamp=row.timestamp,
                action=row.action,
                actor=row.actor,
                transaction_id=row.transaction_id,
                details=row.details,
            )
            for row in qs.order_by("id")
        ]
