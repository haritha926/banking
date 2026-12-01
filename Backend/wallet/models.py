from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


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
