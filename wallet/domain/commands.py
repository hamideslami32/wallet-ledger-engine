"""Command pattern (domain part).

Roles
-----
* ``Command``          – abstract command (execute / undo)
* ``ChargeCommand``,
  ``TransferCommand``  – concrete commands
* ``Wallet``           – receiver (does the real work: deposit / withdraw)

The invoker lives in the application layer (``CommandInvoker``).

Design notes
------------
* ``execute`` / ``undo`` are *atomic in memory*: every check that can fail is
  performed by the first ``withdraw`` call, before any balance is touched. If a
  command raises, no wallet has been modified.
* Both methods return the list of ``LedgerEntry`` they produced, so the
  application layer can append them to the ledger without knowing anything
  about the specific command.
* Commands are *serialisable* (``to_payload`` / ``from_payload``). That is what
  makes undo possible later, in a different request or after a restart.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from decimal import Decimal
from typing import ClassVar, Mapping
from uuid import UUID

from .entities import Wallet
from .exceptions import InvalidPayload, SameWalletTransfer
from .value_objects import LedgerEntry, parse_uuid, to_amount


def _require(payload: Mapping, key: str):
    try:
        return payload[key]
    except (KeyError, TypeError):
        raise InvalidPayload(f"missing field: {key}") from None


class Command(ABC):
    TYPE: ClassVar[str]

    @property
    @abstractmethod
    def wallets(self) -> tuple[Wallet, ...]:
        """Receivers touched by this command (the caller persists them)."""

    @abstractmethod
    def execute(self) -> list[LedgerEntry]:
        ...

    @abstractmethod
    def undo(self) -> list[LedgerEntry]:
        """Compensate ``execute``; returns the compensating ledger entries."""

    @abstractmethod
    def to_payload(self) -> dict:
        """JSON-serialisable description sufficient to rebuild the command."""

    @classmethod
    @abstractmethod
    def wallet_ids_from_payload(cls, payload: Mapping) -> list[UUID]:
        ...

    @classmethod
    @abstractmethod
    def from_payload(cls, payload: Mapping, wallets: Mapping[UUID, Wallet]) -> "Command":
        ...


class ChargeCommand(Command):
    """Top-up: add credit to one wallet."""

    TYPE = "CHARGE"

    def __init__(self, wallet: Wallet, amount) -> None:
        self._wallet = wallet
        self._amount: Decimal = to_amount(amount)

    @property
    def wallets(self) -> tuple[Wallet, ...]:
        return (self._wallet,)

    def execute(self) -> list[LedgerEntry]:
        self._wallet.deposit(self._amount)
        return [LedgerEntry(self._wallet.id, self._amount)]

    def undo(self) -> list[LedgerEntry]:
        # Fails with InsufficientFunds if the charged credit was already spent.
        self._wallet.withdraw(self._amount)
        return [LedgerEntry(self._wallet.id, -self._amount)]

    def to_payload(self) -> dict:
        return {"wallet_id": str(self._wallet.id), "amount": str(self._amount)}

    @classmethod
    def wallet_ids_from_payload(cls, payload):
        return [parse_uuid(_require(payload, "wallet_id"), "wallet_id")]

    @classmethod
    def from_payload(cls, payload, wallets):
        wallet_id = parse_uuid(_require(payload, "wallet_id"), "wallet_id")
        return cls(wallets[wallet_id], _require(payload, "amount"))


class TransferCommand(Command):
    """Internal transfer between two different wallets."""

    TYPE = "TRANSFER"

    def __init__(self, source: Wallet, target: Wallet, amount) -> None:
        if source.id == target.id:
            raise SameWalletTransfer("source and target wallets must be different")
        self._source = source
        self._target = target
        self._amount: Decimal = to_amount(amount)

    @property
    def wallets(self) -> tuple[Wallet, ...]:
        return (self._source, self._target)

    def execute(self) -> list[LedgerEntry]:
        self._source.withdraw(self._amount)  # may fail -> nothing changed yet
        self._target.deposit(self._amount)
        return [
            LedgerEntry(self._source.id, -self._amount),
            LedgerEntry(self._target.id, self._amount),
        ]

    def undo(self) -> list[LedgerEntry]:
        # Fails with InsufficientFunds if the target already spent the money.
        self._target.withdraw(self._amount)
        self._source.deposit(self._amount)
        return [
            LedgerEntry(self._target.id, -self._amount),
            LedgerEntry(self._source.id, self._amount),
        ]

    def to_payload(self) -> dict:
        return {
            "source_id": str(self._source.id),
            "target_id": str(self._target.id),
            "amount": str(self._amount),
        }

    @classmethod
    def wallet_ids_from_payload(cls, payload):
        return [
            parse_uuid(_require(payload, "source_id"), "source_id"),
            parse_uuid(_require(payload, "target_id"), "target_id"),
        ]

    @classmethod
    def from_payload(cls, payload, wallets):
        source_id = parse_uuid(_require(payload, "source_id"), "source_id")
        target_id = parse_uuid(_require(payload, "target_id"), "target_id")
        return cls(wallets[source_id], wallets[target_id], _require(payload, "amount"))
