from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import Merchant, UserProfile
from wallet.models import Wallet


class Command(BaseCommand):
    help = 'Creates demo Customer, Merchant, and Admin accounts with initial balances.'

    @transaction.atomic
    def handle(self, *args, **options):
        # 1. Demo Customer (+231770000001 / PIN 1234)
        customer_user, created = User.objects.get_or_create(
            username='+231770000001',
            defaults={
                'first_name': 'Demo',
                'last_name': 'Customer',
                'email': 'customer@demo.local',
            },
        )
        customer_user.set_password('1234')
        customer_user.save()

        UserProfile.objects.update_or_create(
            user=customer_user,
            defaults={
                'role': 'CUSTOMER',
                'phone': '+231770000001',
            },
        )
        wallet, wallet_created = Wallet.objects.get_or_create(
            user=customer_user,
            defaults={
                'balance': Decimal('500.00'),
                'currency': 'LRD',
            },
        )
        if wallet.currency != 'LRD':
            wallet.currency = 'LRD'
            wallet.save(update_fields=['currency', 'updated_at'])

        # 2. Demo Merchant (mer_demo_001 / PIN 1234)
        merchant_user, _ = User.objects.get_or_create(
            username='mer_demo_001',
            defaults={
                'first_name': 'Demo',
                'last_name': 'Merchant',
                'email': 'merchant@demo.local',
            },
        )
        merchant_user.set_password('1234')
        merchant_user.save()

        UserProfile.objects.update_or_create(
            user=merchant_user,
            defaults={
                'role': 'MERCHANT',
                'phone': None,
            },
        )
        merchant, _ = Merchant.objects.get_or_create(
            merchant_id='mer_demo_001',
            defaults={
                'user': merchant_user,
                'business_name': 'City Food & Water Utility',
                'payable_balance': Decimal('0.00'),
            },
        )

        # 3. Demo Admin (admin / admin123)
        admin_user, _ = User.objects.get_or_create(
            username='admin',
            defaults={
                'first_name': 'Operations',
                'last_name': 'Admin',
                'email': 'admin@demo.local',
                'is_staff': True,
                'is_superuser': True,
            },
        )
        admin_user.is_staff = True
        admin_user.is_superuser = True
        admin_user.set_password('admin123')
        admin_user.save()

        UserProfile.objects.update_or_create(
            user=admin_user,
            defaults={
                'role': 'ADMIN',
                'phone': None,
            },
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Demo data ready: Customer={customer_user.username} (Wallet={wallet.balance}), "
                f"Merchant={merchant.merchant_id} (Payable={merchant.payable_balance}), "
                f"Admin={admin_user.username}"
            )
        )
