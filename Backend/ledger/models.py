from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from payments.models import Payment
from wallet.models import WalletRecharge


class LedgerEntry(models.Model):
    """Immutable double-entry accounting record for posted payments and wallet recharges."""

    ENTRY_DEBIT = 'DEBIT'
    ENTRY_CREDIT = 'CREDIT'
    ENTRY_TYPE_CHOICES = [
        (ENTRY_DEBIT, 'Debit'),
        (ENTRY_CREDIT, 'Credit'),
    ]

    ACCOUNT_CUSTOMER_WALLET = 'CUSTOMER_WALLET'
    ACCOUNT_MERCHANT_PAYABLE = 'MERCHANT_PAYABLE'
    ACCOUNT_GATEWAY_CLEARING = 'GATEWAY_CLEARING'
    ACCOUNT_TYPE_CHOICES = [
        (ACCOUNT_CUSTOMER_WALLET, 'Customer Wallet'),
        (ACCOUNT_MERCHANT_PAYABLE, 'Merchant Payable'),
        (ACCOUNT_GATEWAY_CLEARING, 'Gateway Clearing'),
    ]

    payment = models.ForeignKey(
        Payment,
        on_delete=models.PROTECT,
        related_name='ledger_entries',
        null=True,
        blank=True,
    )
    recharge = models.ForeignKey(
        WalletRecharge,
        on_delete=models.PROTECT,
        related_name='ledger_entries',
        null=True,
        blank=True,
    )
    account_type = models.CharField(max_length=30, choices=ACCOUNT_TYPE_CHOICES)
    account_reference = models.CharField(max_length=100)
    entry_type = models.CharField(max_length=10, choices=ENTRY_TYPE_CHOICES)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    description = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at', 'id']
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=Decimal('0.00')),
                name='ledger_entry_amount_positive',
            ),
            models.CheckConstraint(
                condition=(
                    Q(payment__isnull=False, recharge__isnull=True)
                    | Q(payment__isnull=True, recharge__isnull=False)
                ),
                name='ledger_entry_single_source',
            ),
            models.UniqueConstraint(
                fields=['payment', 'entry_type'],
                condition=Q(payment__isnull=False),
                name='unique_payment_ledger_entry_type',
            ),
            models.UniqueConstraint(
                fields=['recharge', 'entry_type'],
                condition=Q(recharge__isnull=False),
                name='unique_recharge_ledger_entry_type',
            ),
        ]

    def clean(self):
        if self.amount is None or self.amount <= Decimal('0.00'):
            raise ValidationError('Ledger entry amount must be greater than zero.')
        if bool(self.payment_id) == bool(self.recharge_id):
            raise ValidationError('Ledger entry must link to exactly one payment or recharge.')

    def __str__(self):
        ref = self.payment.reference if self.payment_id else self.recharge.reference
        return f"{ref} | {self.entry_type} | {self.account_type} | {self.amount}"
