"""Pure domain tests: no database, no Django."""
import json
import uuid
from decimal import Decimal
from unittest import TestCase

from wallet.domain.commands import ChargeCommand, TransferCommand
from wallet.domain.entities import Wallet
from wallet.domain.exceptions import (
    InsufficientFunds,
    InvalidAmount,
    InvalidPayload,
    SameWalletTransfer,
)
from wallet.domain.value_objects import LedgerEntry, to_amount


def make_wallet(balance="0.00", owner="user"):
    return Wallet(id=uuid.uuid4(), owner=owner, balance=Decimal(balance))


class TestAmountValidation(TestCase):
    def test_accepts_up_to_two_decimals(self):
        self.assertEqual(to_amount("10"), Decimal("10.00"))
        self.assertEqual(to_amount(0.1), Decimal("0.10"))
        self.assertEqual(to_amount("12.34"), Decimal("12.34"))

    def test_rejects_zero_negative_and_garbage(self):
        for bad in ["0", "-5", "abc", "", None, True, "NaN", "Infinity"]:
            with self.subTest(value=bad):
                with self.assertRaises(InvalidAmount):
                    to_amount(bad)

    def test_rejects_more_than_two_decimals(self):
        with self.assertRaises(InvalidAmount):
            to_amount("1.001")


class TestWallet(TestCase):
    def test_deposit_increases_balance(self):
        w = make_wallet()
        w.deposit("25.50")
        self.assertEqual(w.balance, Decimal("25.50"))

    def test_withdraw_decreases_balance(self):
        w = make_wallet("50.00")
        w.withdraw("20.00")
        self.assertEqual(w.balance, Decimal("30.00"))

    def test_withdraw_more_than_balance_fails_and_keeps_balance(self):
        w = make_wallet("10.00")
        with self.assertRaises(InsufficientFunds):
            w.withdraw("10.01")
        self.assertEqual(w.balance, Decimal("10.00"))


class TestChargeCommand(TestCase):
    def test_execute_then_undo_restores_balance(self):
        w = make_wallet("5.00")
        cmd = ChargeCommand(w, "100.00")
        self.assertEqual(cmd.execute(), [LedgerEntry(w.id, Decimal("100.00"))])
        self.assertEqual(w.balance, Decimal("105.00"))
        self.assertEqual(cmd.undo(), [LedgerEntry(w.id, Decimal("-100.00"))])
        self.assertEqual(w.balance, Decimal("5.00"))

    def test_undo_fails_when_funds_already_spent(self):
        w = make_wallet()
        cmd = ChargeCommand(w, "100.00")
        cmd.execute()
        w.withdraw("80.00")
        with self.assertRaises(InsufficientFunds):
            cmd.undo()
        self.assertEqual(w.balance, Decimal("20.00"))


class TestTransferCommand(TestCase):
    def setUp(self):
        self.a = make_wallet("100.00", "a")
        self.b = make_wallet("0.00", "b")

    def test_execute_moves_funds_and_returns_entries(self):
        entries = TransferCommand(self.a, self.b, "40.00").execute()
        self.assertEqual(self.a.balance, Decimal("60.00"))
        self.assertEqual(self.b.balance, Decimal("40.00"))
        self.assertEqual(
            entries,
            [
                LedgerEntry(self.a.id, Decimal("-40.00")),
                LedgerEntry(self.b.id, Decimal("40.00")),
            ],
        )

    def test_undo_restores_both_balances(self):
        cmd = TransferCommand(self.a, self.b, "40.00")
        cmd.execute()
        cmd.undo()
        self.assertEqual(self.a.balance, Decimal("100.00"))
        self.assertEqual(self.b.balance, Decimal("0.00"))

    def test_insufficient_funds_changes_nothing(self):
        with self.assertRaises(InsufficientFunds):
            TransferCommand(self.a, self.b, "100.01").execute()
        self.assertEqual(self.a.balance, Decimal("100.00"))
        self.assertEqual(self.b.balance, Decimal("0.00"))

    def test_same_wallet_is_rejected(self):
        with self.assertRaises(SameWalletTransfer):
            TransferCommand(self.a, self.a, "1.00")

    def test_undo_fails_when_target_spent_funds_and_changes_nothing(self):
        cmd = TransferCommand(self.a, self.b, "40.00")
        cmd.execute()
        self.b.withdraw("30.00")
        with self.assertRaises(InsufficientFunds):
            cmd.undo()
        self.assertEqual(self.a.balance, Decimal("60.00"))
        self.assertEqual(self.b.balance, Decimal("10.00"))


class TestPayloadRoundTrip(TestCase):
    def test_transfer_payload_rebuilds_equivalent_command(self):
        a, b = make_wallet("100.00"), make_wallet()
        payload = json.loads(json.dumps(TransferCommand(a, b, "10.00").to_payload()))
        ids = TransferCommand.wallet_ids_from_payload(payload)
        self.assertCountEqual(ids, [a.id, b.id])
        rebuilt = TransferCommand.from_payload(payload, {a.id: a, b.id: b})
        rebuilt.execute()
        self.assertEqual(a.balance, Decimal("90.00"))
        self.assertEqual(b.balance, Decimal("10.00"))

    def test_missing_field_is_invalid_payload(self):
        with self.assertRaises(InvalidPayload):
            ChargeCommand.wallet_ids_from_payload({"amount": "1.00"})
        with self.assertRaises(InvalidPayload):
            ChargeCommand.wallet_ids_from_payload({"wallet_id": "not-a-uuid"})
