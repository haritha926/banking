from decimal import Decimal

from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from settlements.models import SettlementBatch


class SettlementAndReconciliationTests(TestCase):
    def setUp(self):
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

    def test_settlement_eligibility_duplicate_prevention_and_reconciliation(self):
        p1 = self.customer_client.post('/api/customer/payments/', {
            'category': 'FOOD', 'amount': '30.00',
        }, format='json').data['payment']['id']
        p2 = self.customer_client.post('/api/customer/payments/', {
            'category': 'WATER', 'amount': '15.00',
        }, format='json').data['payment']['id']
        p3 = self.customer_client.post('/api/customer/payments/', {
            'category': 'FOOD', 'amount': '10.00',
        }, format='json').data['payment']['id']

        # p1 -> LEDGER_POSTED, p2 -> FAILED, p3 -> stays PROVIDER_PENDING
        self.admin_client.post(f'/api/operations/payments/{p1}/process/', {'outcome': 'SUCCESS'}, format='json')
        self.admin_client.post(f'/api/operations/payments/{p2}/process/', {'outcome': 'FAILED'}, format='json')

        # Only p1 should be eligible
        eligible = self.admin_client.get('/api/operations/settlements/eligible/')
        self.assertEqual(eligible.status_code, 200)
        eligible_ids = [item['id'] for item in eligible.data['eligible_payments']]
        self.assertEqual(eligible_ids, [p1])

        # Trying to settle p2 (FAILED) or p3 (PENDING) must fail
        bad_batch = self.admin_client.post('/api/operations/settlements/', {
            'merchant_id': 'mer_demo_001',
            'payment_ids': [p2],
        }, format='json')
        self.assertEqual(bad_batch.status_code, 400)

        # Create valid settlement batch for p1
        batch_res = self.admin_client.post('/api/operations/settlements/', {
            'merchant_id': 'mer_demo_001',
            'payment_ids': [p1],
        }, format='json')
        self.assertEqual(batch_res.status_code, 201)
        self.assertEqual(batch_res.data['batch']['status'], 'SETTLEMENT_SIMULATED_ONLY')
        self.assertEqual(Decimal(batch_res.data['batch']['total_amount']), Decimal('30.00'))
        self.assertEqual(batch_res.data['batch']['transaction_count'], 1)

        # Attempting to settle p1 again must fail
        dup_batch = self.admin_client.post('/api/operations/settlements/', {
            'merchant_id': 'mer_demo_001',
            'payment_ids': [p1],
        }, format='json')
        self.assertEqual(dup_batch.status_code, 400)
        self.assertEqual(SettlementBatch.objects.count(), 1)

        # Merchant overview reflects payable_balance and settlement history
        merch_res = self.merchant_client.get('/api/merchant/overview/')
        self.assertEqual(merch_res.status_code, 200)
        self.assertEqual(merch_res.data['merchant']['payable_balance'], '30.00')
        self.assertEqual(len(merch_res.data['settlement_history']), 1)

        # Reconciliation passes all checks and can record an audit snapshot
        recon_res = self.admin_client.get('/api/operations/reconciliation/')
        self.assertEqual(recon_res.status_code, 200)
        self.assertTrue(recon_res.data['reconciliation']['all_checks_passed'])
        self.assertEqual(recon_res.data['reconciliation']['overall_status'], 'MATCHED')
        self.assertEqual(recon_res.data['reconciliation']['ledger_status'], 'BALANCED')
        self.assertEqual(recon_res.data['reconciliation']['settlement_status'], 'SIMULATED_ONLY')

        save_recon = self.admin_client.post('/api/operations/reconciliation/', {}, format='json')
        self.assertEqual(save_recon.status_code, 201)
        self.assertEqual(len(save_recon.data['reconciliation']['history']), 1)
