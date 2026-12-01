import uuid
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from accounts.models import Merchant


def generate_payment_reference():
    return f"PAY-{uuid.uuid4().hex[:12].upper()}"


class Payment(models.Model):
    """Tracks a customer Food or Water payment from pending to posted/failed."""

    CATEGORY_FOOD = 'FOOD'
    CATEGORY_WATER = 'WATER'
    CATEGORY_CHOICES = [
        (CATEGORY_FOOD, 'Food'),
        (CATEGORY_WATER, 'Water'),
    ]

    STATUS_PROVIDER_PENDING = 'PROVIDER_PENDING'
    STATUS_LEDGER_POSTED = 'LEDGER_POSTED'
    STATUS_FAILED = 'FAILED'
    STATUS_CHOICES = [
        (STATUS_PROVIDER_PENDING, 'Provider Pending'),
        (STATUS_LEDGER_POSTED, 'Ledger Posted'),
        (STATUS_FAILED, 'Failed'),
    ]

    reference = models.CharField(
        max_length=64,
        unique=True,
        default=generate_payment_reference,
        editable=False,
    )
    customer = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='payments',
    )
    merchant = models.ForeignKey(
        Merchant,
        on_delete=models.PROTECT,
        related_name='payments',
    )
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default=STATUS_PROVIDER_PENDING,
    )
    description = models.CharField(max_length=255, blank=True)
    failure_reason = models.CharField(max_length=255, blank=True)
    processed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='processed_payments',
    )
    processed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=Decimal('0.00')),
                name='payment_amount_positive',
            ),
        ]
        indexes = [
            models.Index(fields=['status']),
            models.Index(fields=['created_at']),
        ]

    def clean(self):
        if self.amount is None or self.amount <= Decimal('0.00'):
            raise ValidationError('Payment amount must be greater than zero.')

    def __str__(self):
        return f"{self.reference} - {self.category} {self.amount} ({self.status})"
