"""Runs the transaction-cancellation scenario from docs/undo-scenario.md."""
from django.core.management.base import BaseCommand

from wallet.composition import build_service
from wallet.domain.exceptions import DomainError


class Command(BaseCommand):
    help = "Demo: charge, transfer, undo, rejected undo, statement and audit trail."

    def handle(self, *args, **options):
        svc = build_service()
        out = self.stdout.write

        def balances(title):
            a, b = svc.get_wallet(alice.id).balance, svc.get_wallet(bob.id).balance
            out(f"{title:<46} alice={a:>8}  bob={b:>8}")

        alice = svc.open_wallet("alice")
        bob = svc.open_wallet("bob")
        balances("1. wallets opened")

        charge = svc.charge(alice.id, "100.00", actor="alice")
        balances("2. alice charged 100.00")

        transfer = svc.transfer(alice.id, bob.id, "40.00", actor="alice")
        balances("3. alice -> bob 40.00")

        svc.undo(transfer.id, actor="admin")
        balances("4. transfer undone (reversal entries)")

        try:
            svc.undo(transfer.id, actor="admin")
        except DomainError as exc:
            out(f"5. second undo rejected: {exc.code}")

        svc.transfer(alice.id, bob.id, "80.00", actor="alice")
        balances("6. alice -> bob 80.00")
        try:
            svc.undo(charge.id, actor="admin")
        except DomainError as exc:
            out(f"7. undo of the charge rejected: {exc.code} (credit already spent)")
        balances("   balances unchanged")

        out("\nAlice statement:")
        for line in svc.get_statement(alice.id).lines:
            out(
                f"  {line.transaction_type:<9}{line.kind.value:<9}"
                f"{line.delta:>9}  balance={line.balance_after:>8}"
            )

        out("\nAudit trail of the undone transfer:")
        for ev in svc.get_audit_trail(transfer.id):
            out(f"  {ev.action:<22} by {ev.actor:<6} {ev.details.get('error', '')}")
