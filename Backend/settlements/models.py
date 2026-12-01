import uuid
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from accounts.models import Merchant
from payments.models import Payment


def generate_batch_reference():
    return f"SET-{uuid.uuid4().hex[:10].upper()}"


class SettlementBatch(models.Model):
    """Groups eligible LEDGER_POSTED payments into a simulated settlement batch."""

    STATUS_SIMULATED_ONLY = 'SETTLEMENT_SIMULATED_ONLY'
    STATUS_CHOICES = [
        (STATUS_SIMULATED_ONLY, 'Settlement Simulated Only'),
    ]

    batch_reference = models.CharField(
        max_length=64,
        unique=True,
        default=generate_batch_reference,
        editable=False,
    )
    merchant = models.ForeignKey(
        Merchant,
        on_delete=models.PROTECT,
        related_name='settlement_batches',
    )
    total_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0.00'),
    )
    transaction_count = models.PositiveIntegerField(default=0)
    status = models.CharField(
        max_length=40,
        choices=STATUS_CHOICES,
        default=STATUS_SIMULATED_ONLY,
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='created_settlement_batches',
    )
    notes = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(
                condition=Q(total_amount__gt=Decimal('0.00')),
                name='settlement_batch_amount_positive',
            ),
        ]

    def clean(self):
        if self.total_amount is None or self.total_amount <= Decimal('0.00'):
            raise ValidationError('Settlement batch total amount must be greater than zero.')

    def __str__(self):
        return f"{self.batch_reference} - {self.merchant.merchant_id} ({self.total_amount})"


class SettlementTransaction(models.Model):
    """Links one Payment to at most one SettlementBatch."""

    batch = models.ForeignKey(
        SettlementBatch,
        on_delete=models.CASCADE,
        related_name='transactions',
    )
    payment = models.OneToOneField(
        Payment,
        on_delete=models.PROTECT,
        related_name='settlement_transaction',
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['id']
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=Decimal('0.00')),
                name='settlement_transaction_amount_positive',
            ),
        ]

    def clean(self):
        if self.amount is None or self.amount <= Decimal('0.00'):
            raise ValidationError('Settlement transaction amount must be greater than zero.')

    def __str__(self):
        return f"{self.batch.batch_reference} -> {self.payment.reference} ({self.amount})"


class ReconciliationRecord(models.Model):
    """Stores an audit snapshot when Admin runs financial reconciliation."""

    STATUS_MATCHED = 'MATCHED'
    STATUS_MISMATCH = 'MISMATCH'
    STATUS_CHOICES = [
        (STATUS_MATCHED, 'Matched'),
        (STATUS_MISMATCH, 'Mismatch'),
    ]

    reference = models.CharField(max_length=64, unique=True, editable=False)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    ledger_status = models.CharField(max_length=20)
    settlement_status = models.CharField(max_length=40, default='SIMULATED_ONLY')
    total_posted_payments = models.DecimalField(max_digits=14, decimal_places=2)
    total_ledger_debits = models.DecimalField(max_digits=14, decimal_places=2)
    total_ledger_credits = models.DecimalField(max_digits=14, decimal_places=2)
    total_settled_simulated = models.DecimalField(max_digits=14, decimal_places=2)
    issue_details = models.TextField(blank=True)
    performed_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='reconciliation_records',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.reference:
            self.reference = f"REC-{uuid.uuid4().hex[:10].upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.reference} ({self.status} / {self.ledger_status})"
