"""Application service (facade) used by the interface layer."""
from __future__ import annotations

from uuid import UUID

from ..domain.commands import ChargeCommand, TransferCommand
from ..domain.entities import ZERO, TransactionRecord, Wallet
from ..domain.value_objects import parse_uuid
from .audit import AuditAction
from .dto import AuditEvent, Statement, StatementLine, TransactionDetail
from .invoker import CommandInvoker
from .ports import AuditRepository, TransactionRepository, UnitOfWork, WalletRepository


class WalletService:
    def __init__(
        self,
        uow: UnitOfWork,
        wallets: WalletRepository,
        transactions: TransactionRepository,
        audit: AuditRepository,
        invoker: CommandInvoker,
    ) -> None:
        self._uow = uow
        self._wallets = wallets
        self._transactions = transactions
        self._audit = audit
        self._invoker = invoker

    # ----------------------------------------------------------------- commands
    def open_wallet(self, owner, actor: str = "system") -> Wallet:
        with self._uow:
            wallet = Wallet.open(owner)
            self._wallets.add(wallet)
            self._audit.append(
                AuditAction.WALLET_OPENED,
                actor,
                None,
                {"wallet_id": str(wallet.id), "owner": wallet.owner},
            )
        return wallet

    def charge(self, wallet_id, amount, actor: str = "anonymous") -> TransactionRecord:
        payload = {"wallet_id": str(wallet_id), "amount": str(amount)}
        return self._invoker.execute(ChargeCommand.TYPE, payload, actor)

    def transfer(self, source_id, target_id, amount, actor: str = "anonymous") -> TransactionRecord:
        payload = {
            "source_id": str(source_id),
            "target_id": str(target_id),
            "amount": str(amount),
        }
        return self._invoker.execute(TransferCommand.TYPE, payload, actor)

    def undo(self, transaction_id, actor: str = "anonymous") -> TransactionRecord:
        return self._invoker.undo(transaction_id, actor)

    # ------------------------------------------------------------------ queries
    def get_wallet(self, wallet_id) -> Wallet:
        return self._wallets.get(parse_uuid(wallet_id, "wallet_id"))

    def get_statement(self, wallet_id) -> Statement:
        wallet_uuid = parse_uuid(wallet_id, "wallet_id")
        with self._uow:
            wallet = self._wallets.get(wallet_uuid)
            rows = self._transactions.list_entries_for_wallet(wallet_uuid)
        running = ZERO
        lines: list[StatementLine] = []
        for row in rows:
            running += row.delta
            lines.append(
                StatementLine(
                    entry_id=row.entry_id,
                    transaction_id=row.transaction_id,
                    transaction_type=row.transaction_type,
                    kind=row.kind,
                    delta=row.delta,
                    balance_after=running,
                    created_at=row.created_at,
                )
            )
        return Statement(wallet.id, wallet.owner, wallet.balance, lines)

    def get_transaction(self, transaction_id) -> TransactionDetail:
        tx_id = parse_uuid(transaction_id, "transaction_id")
        record = self._transactions.get(tx_id)
        return TransactionDetail(record, self._transactions.list_entries_for_transaction(tx_id))

    def list_wallets(self) -> list[Wallet]:
        return self._wallets.list_all()

    def list_transactions(self, limit: int = 20) -> list[TransactionRecord]:
        return self._transactions.list_recent(limit)

    def get_audit_trail(self, transaction_id=None) -> list[AuditEvent]:
        tx_id: UUID | None = (
            parse_uuid(transaction_id, "transaction") if transaction_id else None
        )
        return self._audit.list(tx_id)
