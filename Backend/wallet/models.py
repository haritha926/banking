import uuid
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


def generate_recharge_reference():
    return f"RCH-{uuid.uuid4().hex[:12].upper()}"


class Wallet(models.Model):
    """Stores a customer's digital wallet balance."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='wallet',
    )
    balance = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0.00'),
    )
    currency = models.CharField(max_length=10, default='LRD')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(balance__gte=Decimal('0.00')),
                name='wallet_balance_non_negative',
            ),
        ]

    def clean(self):
        if self.balance < Decimal('0.00'):
            raise ValidationError('Wallet balance cannot be negative.')

    def __str__(self):
        return f"{self.user.username} Wallet ({self.currency} {self.balance})"


class WalletRecharge(models.Model):
    """Tracks payment gateway orders and verified wallet recharge transactions."""

    GATEWAY_RAZORPAY = 'RAZORPAY'
    GATEWAY_SANDBOX = 'SANDBOX'
    GATEWAY_CHOICES = [
        (GATEWAY_RAZORPAY, 'Razorpay'),
        (GATEWAY_SANDBOX, 'Signed Sandbox Gateway'),
    ]

    STATUS_CREATED = 'CREATED'
    STATUS_COMPLETED = 'COMPLETED'
    STATUS_FAILED = 'FAILED'
    STATUS_CHOICES = [
        (STATUS_CREATED, 'Created'),
        (STATUS_COMPLETED, 'Completed'),
        (STATUS_FAILED, 'Failed'),
    ]

    reference = models.CharField(
        max_length=64,
        unique=True,
        default=generate_recharge_reference,
        editable=False,
    )
    user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name='wallet_recharges',
    )
    wallet = models.ForeignKey(
        Wallet,
        on_delete=models.PROTECT,
        related_name='recharges',
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=10, default='LRD')
    gateway = models.CharField(
        max_length=20,
        choices=GATEWAY_CHOICES,
        default=GATEWAY_SANDBOX,
    )
    gateway_order_id = models.CharField(max_length=100, unique=True)
    gateway_payment_id = models.CharField(max_length=100, unique=True, null=True, blank=True)
    gateway_signature = models.CharField(max_length=255, blank=True)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_CREATED,
    )
    failure_reason = models.CharField(max_length=255, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=Decimal('0.00')),
                name='wallet_recharge_amount_positive',
            ),
        ]
        indexes = [
            models.Index(fields=['status']),
            models.Index(fields=['created_at']),
        ]

    def clean(self):
        if self.amount is None or self.amount <= Decimal('0.00'):
            raise ValidationError('Recharge amount must be greater than zero.')

    def __str__(self):
        return f"{self.reference} - {self.user.username} ({self.amount} {self.currency}, {self.status})"
