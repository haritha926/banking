from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class UserProfile(models.Model):
    """Stores application role and phone number for each Django User."""

    ROLE_CHOICES = [
        ('CUSTOMER', 'Customer'),
        ('MERCHANT', 'Merchant'),
        ('ADMIN', 'Admin'),
    ]

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile',
    )
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='CUSTOMER',
    )
    phone = models.CharField(
        max_length=20,
        unique=True,
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if self.phone is not None:
            cleaned = self.phone.strip()
            self.phone = cleaned or None
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user.username} ({self.role})"


class Merchant(models.Model):
    """Represents a merchant account that receives customer payments."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='merchant_account',
    )
    merchant_id = models.CharField(max_length=50, unique=True)
    business_name = models.CharField(max_length=150)
    payable_balance = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal('0.00'),
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(payable_balance__gte=Decimal('0.00')),
                name='merchant_payable_balance_non_negative',
            ),
        ]

    def clean(self):
        if self.payable_balance < Decimal('0.00'):
            raise ValidationError('Merchant payable balance cannot be negative.')

    def __str__(self):
        return f"{self.business_name} ({self.merchant_id})"
