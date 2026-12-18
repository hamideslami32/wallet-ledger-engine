"""Integration tests: application layer + Django ORM repositories."""
import uuid
from decimal import Decimal

from django.db.models import Sum
from django.test import TestCase

from wallet.composition import build_service
from wallet.application.audit import AuditAction
from wallet.domain.entities import EntryKind, TransactionStatus
from wallet.domain.exceptions import (
    ImmutableRecordError,
    InsufficientFunds,
    InvalidAmount,
    TransactionAlreadyReversed,
    TransactionNotFound,
    WalletNotFound,
)
from wallet.infrastructure.orm_models import (
    AuditLogModel,
    LedgerEntryModel,
    TransactionModel,
    WalletModel,
)

D = Decimal


class ServiceTestCase(TestCase):
    def setUp(self):
        self.service = build_service()
        self.alice = self.service.open_wallet("alice")
        self.bob = self.service.open_wallet("bob")

    def balance(self, wallet):
        return self.service.get_wallet(wallet.id).balance

    def actions(self, transaction_id=None):
        return [e.action for e in self.service.get_audit_trail(transaction_id)]


class TestExecute(ServiceTestCase):
    def test_charge_updates_balance_and_writes_ledger_and_audit(self):
        tx = self.service.charge(self.alice.id, "100.00", actor="alice")
        self.assertEqual(self.balance(self.alice), D("100.00"))
        self.assertEqual(tx.status, TransactionStatus.COMPLETED)
        detail = self.service.get_transaction(tx.id)
        self.assertEqual(
            [(e.wallet_id, e.delta, e.kind) for e in detail.entries],
            [(self.alice.id, D("100.00"), EntryKind.POSTING)],
        )
        events = self.service.get_audit_trail(tx.id)
        self.assertEqual([e.action for e in events], [AuditAction.COMMAND_EXECUTED])
        self.assertEqual(events[0].actor, "alice")

    def test_transfer_moves_funds_with_two_ledger_entries(self):
        self.service.charge(self.alice.id, "100.00")
        tx = self.service.transfer(self.alice.id, self.bob.id, "40.00")
        self.assertEqual(self.balance(self.alice), D("60.00"))
        self.assertEqual(self.balance(self.bob), D("40.00"))
        deltas = {e.wallet_id: e.delta for e in self.service.get_transaction(tx.id).entries}
        self.assertEqual(deltas, {self.alice.id: D("-40.00"), self.bob.id: D("40.00")})

    def test_rejected_command_is_audited_and_leaves_no_transaction(self):
        with self.assertRaises(InsufficientFunds):
            self.service.transfer(self.alice.id, self.bob.id, "50.00", actor="alice")
        self.assertEqual(TransactionModel.objects.count(), 0)
        self.assertEqual(LedgerEntryModel.objects.count(), 0)
        rejected = [
            e for e in self.service.get_audit_trail()
            if e.action == AuditAction.COMMAND_REJECTED
        ]
        self.assertEqual(len(rejected), 1)
        self.assertEqual(rejected[0].details["error"], "insufficient_funds")
        self.assertEqual(rejected[0].actor, "alice")

    def test_invalid_amount_is_rejected(self):
        with self.assertRaises(InvalidAmount):
            self.service.charge(self.alice.id, "-5")
        self.assertEqual(self.balance(self.alice), D("0.00"))

    def test_unknown_wallet_is_rejected(self):
        with self.assertRaises(WalletNotFound):
            self.service.charge(uuid.uuid4(), "10.00")
        with self.assertRaises(WalletNotFound):
            self.service.transfer(self.alice.id, uuid.uuid4(), "10.00")


class TestUndo(ServiceTestCase):
    def test_undo_transfer_restores_balances_and_appends_reversal(self):
        self.service.charge(self.alice.id, "100.00")
        tx = self.service.transfer(self.alice.id, self.bob.id, "40.00")
        reversed_tx = self.service.undo(tx.id, actor="admin")

        self.assertEqual(self.balance(self.alice), D("100.00"))
        self.assertEqual(self.balance(self.bob), D("0.00"))
        self.assertEqual(reversed_tx.status, TransactionStatus.REVERSED)
        self.assertIsNotNone(reversed_tx.reversed_at)

        detail = self.service.get_transaction(tx.id)
        self.assertEqual(detail.record.status, TransactionStatus.REVERSED)
        self.assertEqual(
            [e.kind for e in detail.entries],
            [EntryKind.POSTING, EntryKind.POSTING, EntryKind.REVERSAL, EntryKind.REVERSAL],
        )
        self.assertEqual(
            self.actions(tx.id),
            [AuditAction.COMMAND_EXECUTED, AuditAction.TRANSACTION_REVERSED],
        )

    def test_undo_twice_is_rejected(self):
        self.service.charge(self.alice.id, "100.00")
        tx = self.service.transfer(self.alice.id, self.bob.id, "40.00")
        self.service.undo(tx.id)
        with self.assertRaises(TransactionAlreadyReversed):
            self.service.undo(tx.id)
        self.assertEqual(self.balance(self.alice), D("100.00"))
        self.assertEqual(self.balance(self.bob), D("0.00"))
        self.assertEqual(self.actions(tx.id)[-1], AuditAction.REVERSAL_REJECTED)

    def test_undo_charge_after_funds_spent_is_rejected_and_state_unchanged(self):
        charge = self.service.charge(self.alice.id, "100.00")
        self.service.transfer(self.alice.id, self.bob.id, "80.00")
        with self.assertRaises(InsufficientFunds):
            self.service.undo(charge.id, actor="admin")
        self.assertEqual(self.balance(self.alice), D("20.00"))
        self.assertEqual(
            self.service.get_transaction(charge.id).record.status,
            TransactionStatus.COMPLETED,
        )
        self.assertEqual(
            self.actions(charge.id),
            [AuditAction.COMMAND_EXECUTED, AuditAction.REVERSAL_REJECTED],
        )

    def test_unknown_transaction_undo_is_rejected(self):
        missing = uuid.uuid4()
        with self.assertRaises(TransactionNotFound):
            self.service.undo(missing, actor="admin")
        last = self.service.get_audit_trail(missing)[-1]
        self.assertEqual(last.action, AuditAction.REVERSAL_REJECTED)
        self.assertEqual(last.details["error"], "transaction_not_found")


class TestLedgerAndReports(ServiceTestCase):
    def test_ledger_sum_equals_balance_after_mixed_operations(self):
        self.service.charge(self.alice.id, "100.00")
        self.service.charge(self.bob.id, "50.50")
        t = self.service.transfer(self.alice.id, self.bob.id, "30.25")
        self.service.undo(t.id)
        self.service.charge(self.alice.id, "10.00")
        self.service.transfer(self.bob.id, self.alice.id, "5.50")
        with self.assertRaises(InsufficientFunds):
            self.service.transfer(self.bob.id, self.alice.id, "999.00")

        for wallet in WalletModel.objects.all():
            total = (
                LedgerEntryModel.objects.filter(wallet_id=wallet.id)
                .aggregate(total=Sum("delta"))["total"]
                or D("0")
            )
            self.assertEqual(D(total).quantize(D("0.01")), wallet.balance)

    def test_statement_has_running_balance(self):
        self.service.charge(self.alice.id, "100.00")
        t = self.service.transfer(self.alice.id, self.bob.id, "40.00")
        self.service.undo(t.id)
        st = self.service.get_statement(self.alice.id)
        self.assertEqual(st.balance, D("100.00"))
        self.assertEqual([l.transaction_type for l in st.lines], ["CHARGE", "TRANSFER", "TRANSFER"])
        self.assertEqual(
            [l.kind for l in st.lines],
            [EntryKind.POSTING, EntryKind.POSTING, EntryKind.REVERSAL],
        )
        self.assertEqual(
            [l.balance_after for l in st.lines], [D("100.00"), D("60.00"), D("100.00")]
        )

    def test_audit_trail_filter_by_transaction(self):
        self.service.charge(self.alice.id, "100.00")
        t = self.service.transfer(self.alice.id, self.bob.id, "10.00")
        self.service.undo(t.id)
        self.assertEqual(len(self.service.get_audit_trail(t.id)), 2)
        self.assertGreater(len(self.service.get_audit_trail()), 4)

    def test_audit_log_is_append_only(self):
        row = AuditLogModel.objects.first()
        row.action = "TAMPERED"
        with self.assertRaises(ImmutableRecordError):
            row.save()
        with self.assertRaises(ImmutableRecordError):
            row.delete()
        with self.assertRaises(ImmutableRecordError):
            AuditLogModel.objects.all().delete()
        with self.assertRaises(ImmutableRecordError):
            AuditLogModel.objects.update(actor="x")
        self.assertEqual(AuditLogModel.objects.first().action, AuditAction.WALLET_OPENED)

    def test_ledger_entries_are_append_only(self):
        self.service.charge(self.alice.id, "1.00")
        entry = LedgerEntryModel.objects.first()
        entry.delta = D("999.00")
        with self.assertRaises(ImmutableRecordError):
            entry.save()
        with self.assertRaises(ImmutableRecordError):
            LedgerEntryModel.objects.all().delete()
