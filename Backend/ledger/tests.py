from decimal import Decimal

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient


class LedgerEndpointTests(TestCase):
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

    def test_admin_ledger_endpoint_returns_balanced_entries_and_blocks_non_admins(self):
        payment_id = self.customer_client.post('/api/customer/payments/', {
            'category': 'FOOD',
            'amount': '75.00',
        }, format='json').data['payment']['id']
        self.admin_client.post(f'/api/operations/payments/{payment_id}/process/', {
            'outcome': 'SUCCESS',
        }, format='json')

        res = self.admin_client.get('/api/operations/ledger/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['summary']['entry_count'], 2)
        self.assertEqual(Decimal(res.data['summary']['total_debits']), Decimal('75.00'))
        self.assertEqual(Decimal(res.data['summary']['total_credits']), Decimal('75.00'))
        self.assertTrue(res.data['summary']['is_balanced'])

        self.assertEqual(self.customer_client.get('/api/operations/ledger/').status_code, 403)
        self.assertEqual(self.merchant_client.get('/api/operations/ledger/').status_code, 403)
        self.assertEqual(APIClient().get('/api/operations/ledger/').status_code, 401)
