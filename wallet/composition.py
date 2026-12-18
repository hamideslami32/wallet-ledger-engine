"""Composition root: the only place that knows which implementations are used."""
from .application.command_factory import CommandFactory
from .application.invoker import CommandInvoker
from .application.services import WalletService
from .infrastructure.repositories import (
    DjangoAuditRepository,
    DjangoTransactionRepository,
    DjangoUnitOfWork,
    DjangoWalletRepository,
)


def build_service() -> WalletService:
    uow = DjangoUnitOfWork()
    wallets = DjangoWalletRepository()
    transactions = DjangoTransactionRepository()
    audit = DjangoAuditRepository()
    invoker = CommandInvoker(uow, wallets, transactions, audit, CommandFactory(wallets))
    return WalletService(uow, wallets, transactions, audit, invoker)
