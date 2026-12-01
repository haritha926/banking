from decimal import Decimal

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient


class WalletEndpointTests(TestCase):
    def setUp(self):
        cache.clear()
        call_command('seed_demo_data')
        self.customer_client = APIClient()
        self.merchant_client = APIClient()
        self.admin_client = APIClient()

        cust_token = self.customer_client.post('/api/auth/login/', {
            'portal': 'CUSTOMER',
            'identifier': '+231770000001',
            'password': '1234',
        }, format='json').data['token']
        self.customer_client.credentials(HTTP_AUTHORIZATION=f'Token {cust_token}')

        merch_token = self.merchant_client.post('/api/auth/login/', {
            'portal': 'MERCHANT',
            'identifier': 'mer_demo_001',
            'password': '1234',
        }, format='json').data['token']
        self.merchant_client.credentials(HTTP_AUTHORIZATION=f'Token {merch_token}')

        admin_token = self.admin_client.post('/api/auth/login/', {
            'portal': 'ADMIN',
            'identifier': 'admin',
            'password': 'admin123',
        }, format='json').data['token']
        self.admin_client.credentials(HTTP_AUTHORIZATION=f'Token {admin_token}')

    def test_customer_wallet_balance_and_role_restriction(self):
        res = self.customer_client.get('/api/wallet/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(Decimal(res.data['balance']), Decimal('500.00'))
        self.assertEqual(res.data['currency'], 'LRD')
        self.assertEqual(res.data['phone'], '+231770000001')
        self.assertGreaterEqual(len(res.data['merchants']), 1)

        self.assertEqual(self.merchant_client.get('/api/wallet/').status_code, 403)
        self.assertEqual(self.admin_client.get('/api/wallet/').status_code, 403)
        self.assertEqual(APIClient().get('/api/wallet/').status_code, 401)
