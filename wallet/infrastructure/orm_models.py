"""Django ORM models (persistence details of the infrastructure layer)."""
import uuid

from django.db import models

from ..domain.entities import EntryKind, TransactionStatus
from ..domain.exceptions import ImmutableRecordError


class AppendOnlyQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ImmutableRecordError(f"{self.model.__name__} is append-only")

    def delete(self):
        raise ImmutableRecordError(f"{self.model.__name__} is append-only")


class AppendOnlyModel(models.Model):
    """Rows can be inserted but never updated or deleted through the ORM.

    (A production system would also enforce this in the database with
    permissions/triggers; see docs/design.md.)
    """

    objects = AppendOnlyQuerySet.as_manager()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ImmutableRecordError(f"{type(self).__name__} is append-only")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ImmutableRecordError(f"{type(self).__name__} is append-only")


class WalletModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.CharField(max_length=120)
    balance = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "wallet_wallet"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(balance__gte=0), name="wallet_balance_non_negative"
            )
        ]


class TransactionModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    type = models.CharField(max_length=32)
    payload = models.JSONField()
    actor = models.CharField(max_length=120)
    status = models.CharField(
        max_length=16, choices=[(s.value, s.value) for s in TransactionStatus]
    )
    created_at = models.DateTimeField()
    reversed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "wallet_transaction"


class LedgerEntryModel(AppendOnlyModel):
    transaction = models.ForeignKey(
        TransactionModel, on_delete=models.PROTECT, related_name="entries"
    )
    wallet = models.ForeignKey(
        WalletModel, on_delete=models.PROTECT, related_name="entries"
    )
    delta = models.DecimalField(max_digits=18, decimal_places=2)
    kind = models.CharField(max_length=16, choices=[(k.value, k.value) for k in EntryKind])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "wallet_ledger_entry"


class AuditLogModel(AppendOnlyModel):
    timestamp = models.DateTimeField(auto_now_add=True)
    action = models.CharField(max_length=32)
    actor = models.CharField(max_length=120)
    transaction_id = models.UUIDField(null=True, blank=True, db_index=True)
    details = models.JSONField(default=dict)

    class Meta:
        db_table = "wallet_audit_log"
