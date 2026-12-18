"""Command invoker: runs commands atomically, keeps history and audit trail."""
from __future__ import annotations

import json
from typing import Mapping
from uuid import UUID

from ..domain.entities import EntryKind, TransactionRecord
from ..domain.exceptions import DomainError
from ..domain.value_objects import parse_uuid
from .audit import AuditAction
from .command_factory import CommandFactory
from .ports import AuditRepository, TransactionRepository, UnitOfWork, WalletRepository


def _jsonable(data: dict) -> dict:
    return json.loads(json.dumps(data, default=str))


class CommandInvoker:
    """Invoker of the Command pattern.

    * ``execute`` – run a new command and record it (history + ledger + audit)
    * ``undo``    – rebuild a recorded command and run its ``undo``

    Undo never deletes anything: it appends *reversal* ledger entries, flips the
    transaction status to REVERSED and writes an audit event. History is append
    only.

    A rejected request (business rule violated) rolls back all money movement,
    but is still written to the audit log in a separate, committed unit of work.
    """

    def __init__(
        self,
        uow: UnitOfWork,
        wallets: WalletRepository,
        transactions: TransactionRepository,
        audit: AuditRepository,
        factory: CommandFactory,
    ) -> None:
        self._uow = uow
        self._wallets = wallets
        self._transactions = transactions
        self._audit = audit
        self._factory = factory

    # ------------------------------------------------------------------ execute
    def execute(self, command_type: str, payload: Mapping, actor: str) -> TransactionRecord:
        try:
            with self._uow:
                command = self._factory.create(command_type, payload)
                entries = command.execute()
                for wallet in command.wallets:
                    self._wallets.save(wallet)
                record = TransactionRecord.new(command_type, command.to_payload(), actor)
                self._transactions.add(record)
                self._transactions.add_entries(record.id, entries, EntryKind.POSTING)
                self._audit.append(
                    AuditAction.COMMAND_EXECUTED,
                    actor,
                    record.id,
                    _jsonable({"type": record.type, "payload": record.payload}),
                )
                return record
        except DomainError as exc:
            self._audit_failure(
                AuditAction.COMMAND_REJECTED,
                actor,
                None,
                {"type": command_type, "payload": payload},
                exc,
            )
            raise

    # --------------------------------------------------------------------- undo
    def undo(self, transaction_id, actor: str) -> TransactionRecord:
        tx_id: UUID | None = None
        try:
            tx_id = parse_uuid(transaction_id, "transaction_id")
            with self._uow:
                record = self._transactions.get_for_update(tx_id)
                record.ensure_reversible()  # fail before any wallet is touched
                command = self._factory.create(record.type, record.payload)
                entries = command.undo()
                for wallet in command.wallets:
                    self._wallets.save(wallet)
                self._transactions.add_entries(record.id, entries, EntryKind.REVERSAL)
                record.mark_reversed()
                self._transactions.save(record)
                self._audit.append(
                    AuditAction.TRANSACTION_REVERSED,
                    actor,
                    record.id,
                    _jsonable({"type": record.type, "payload": record.payload}),
                )
                return record
        except DomainError as exc:
            self._audit_failure(
                AuditAction.REVERSAL_REJECTED,
                actor,
                tx_id,
                {"requested_transaction_id": str(transaction_id)},
                exc,
            )
            raise

    # ------------------------------------------------------------------ helpers
    def _audit_failure(
        self,
        action: str,
        actor: str,
        transaction_id: UUID | None,
        details: dict,
        exc: DomainError,
    ) -> None:
        details = {**details, "error": exc.code, "message": str(exc)}
        with self._uow:  # separate committed unit of work
            self._audit.append(action, actor, transaction_id, _jsonable(details))
