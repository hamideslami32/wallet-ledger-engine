"""Builds Command objects from (type, payload).

This is the *client* of the Command pattern: it knows the concrete command
classes, loads (and locks) the receivers and wires them together. Using the same
path for "new request" and "rebuild from history" guarantees that an undo works
on exactly the same data that the original execution recorded.
"""
from __future__ import annotations

from typing import Mapping

from ..domain.commands import ChargeCommand, Command, TransferCommand
from ..domain.exceptions import InvalidPayload, UnknownCommandType
from .ports import WalletRepository


class CommandFactory:
    # Open/Closed: a new command type = one new class + one line here.
    REGISTRY: dict[str, type[Command]] = {
        ChargeCommand.TYPE: ChargeCommand,
        TransferCommand.TYPE: TransferCommand,
    }

    def __init__(self, wallets: WalletRepository) -> None:
        self._wallets = wallets

    def create(self, command_type: str, payload: Mapping) -> Command:
        try:
            command_cls = self.REGISTRY[command_type]
        except (KeyError, TypeError):
            raise UnknownCommandType(f"unknown command type: {command_type!r}") from None
        if not isinstance(payload, Mapping):
            raise InvalidPayload("payload must be an object")
        wallet_ids = command_cls.wallet_ids_from_payload(payload)
        # Always lock in a fixed order so two opposite transfers cannot deadlock.
        wallets = {
            wid: self._wallets.get_for_update(wid)
            for wid in sorted(set(wallet_ids), key=str)
        }
        return command_cls.from_payload(payload, wallets)
