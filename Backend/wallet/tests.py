import hashlib
import hmac
import json
from decimal import Decimal

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import Merchant
from ledger.models import LedgerEntry
from payments.models import Payment
from wallet.models import Wallet, WalletRecharge
from wallet.services import compute_gateway_signature, get_gateway_secret


class WalletEndpointAndRechargeTests(TestCase):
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

    def test_recharge_success_and_duplicate_callback_protection(self):
        # 1. Create backend recharge order for 100.00
        order_res = self.customer_client.post('/api/wallet/recharge/orders/', {
            'amount': '100.00',
        }, format='json')
        self.assertEqual(order_res.status_code, 201)
        order_id = order_res.data['recharge']['gateway_order_id']
        self.assertEqual(order_res.data['recharge']['status'], 'CREATED')

        # 2. Verify with genuine server HMAC-SHA256 signature
        payment_id = 'pay_test_valid_001'
        signature = compute_gateway_signature(
            order_id, payment_id, get_gateway_secret(WalletRecharge.GATEWAY_SANDBOX)
        )
        verify_res = self.customer_client.post('/api/wallet/recharge/verify/', {
            'order_id': order_id,
            'payment_id': payment_id,
            'signature': signature,
        }, format='json')
        self.assertEqual(verify_res.status_code, 200)
        self.assertEqual(verify_res.data['wallet_balance'], '600.00')

        wallet = Wallet.objects.get(user__username='+231770000001')
        self.assertEqual(wallet.balance, Decimal('600.00'))
        self.assertEqual(LedgerEntry.objects.filter(recharge__gateway_order_id=order_id).count(), 2)

        # 3. Duplicate callback via verify endpoint must NOT credit again
        dup_verify = self.customer_client.post('/api/wallet/recharge/verify/', {
            'order_id': order_id,
            'payment_id': payment_id,
            'signature': signature,
        }, format='json')
        self.assertEqual(dup_verify.status_code, 400)
        self.assertTrue(dup_verify.data['already_credited'])

        # Duplicate webhook must be idempotent without double-crediting
        webhook_body = json.dumps({
            'event': 'payment.captured',
            'payload': {'payment': {'entity': {'order_id': order_id, 'id': payment_id}}},
        }).encode('utf-8')
        webhook_sig = hmac.new(
            get_gateway_secret(WalletRecharge.GATEWAY_SANDBOX).encode('utf-8'),
            webhook_body,
            hashlib.sha256,
        ).hexdigest()
        wh_res = APIClient().post(
            '/api/wallet/recharge/webhook/',
            data=webhook_body,
            content_type='application/json',
            HTTP_X_GATEWAY_SIGNATURE=webhook_sig,
        )
        self.assertEqual(wh_res.status_code, 200)
        self.assertTrue(wh_res.data['already_processed'])

        wallet.refresh_from_db()
        self.assertEqual(wallet.balance, Decimal('600.00'))

        # Admin can view recharge log, non-admins blocked
        admin_recharges = self.admin_client.get('/api/operations/recharges/')
        self.assertEqual(admin_recharges.status_code, 200)
        self.assertEqual(admin_recharges.data['summary']['completed_count'], 1)
        self.assertEqual(self.customer_client.get('/api/operations/recharges/').status_code, 403)

    def test_recharge_failure_and_invalid_signature_leave_wallet_unchanged(self):
        # Case A: Invalid signature rejected, status marked FAILED, wallet unchanged
        order_1 = self.customer_client.post('/api/wallet/recharge/orders/', {
            'amount': '100.00',
        }, format='json').data['recharge']['gateway_order_id']

        bad_verify = self.customer_client.post('/api/wallet/recharge/verify/', {
            'order_id': order_1,
            'payment_id': 'pay_forged_001',
            'signature': 'forged_invalid_signature',
        }, format='json')
        self.assertEqual(bad_verify.status_code, 400)
        self.assertEqual(WalletRecharge.objects.get(gateway_order_id=order_1).status, WalletRecharge.STATUS_FAILED)

        # Case B: Gateway reports failure via sandbox callback -> wallet unchanged
        order_2 = self.customer_client.post('/api/wallet/recharge/orders/', {
            'amount': '500.00',
        }, format='json').data['recharge']['gateway_order_id']

        fail_res = self.customer_client.post('/api/wallet/recharge/sandbox-callback/', {
            'order_id': order_2,
            'outcome': 'FAILED',
        }, format='json')
        self.assertEqual(fail_res.status_code, 400)
        self.assertEqual(WalletRecharge.objects.get(gateway_order_id=order_2).status, WalletRecharge.STATUS_FAILED)

        wallet = Wallet.objects.get(user__username='+231770000001')
        self.assertEqual(wallet.balance, Decimal('500.00'))
        self.assertEqual(LedgerEntry.objects.count(), 0)

    def test_insufficient_balance_then_recharge_100_then_retry_600_payment(self):
        # Step 1: Wallet is 500.00 -> paying 600.00 fails with shortfall 100.00
        fail_pay = self.customer_client.post('/api/customer/payments/', {
            'category': 'FOOD',
            'amount': '600.00',
        }, format='json')
        self.assertEqual(fail_pay.status_code, 400)
        self.assertEqual(fail_pay.data['code'], 'INSUFFICIENT_BALANCE')
        self.assertEqual(fail_pay.data['shortfall_amount'], '100.00')

        # Step 2: Customer adds 100.00 via gateway order + verified callback -> wallet becomes 600.00
        order_id = self.customer_client.post('/api/wallet/recharge/orders/', {
            'amount': '100.00',
        }, format='json').data['recharge']['gateway_order_id']

        ok_recharge = self.customer_client.post('/api/wallet/recharge/sandbox-callback/', {
            'order_id': order_id,
            'outcome': 'SUCCESS',
        }, format='json')
        self.assertEqual(ok_recharge.status_code, 200)
        self.assertEqual(ok_recharge.data['wallet_balance'], '600.00')

        # Step 3: Customer retries 600.00 payment -> succeeds (PROVIDER_PENDING), Admin posts -> wallet 0.00
        retry_pay = self.customer_client.post('/api/customer/payments/', {
            'category': 'FOOD',
            'amount': '600.00',
        }, format='json')
        self.assertEqual(retry_pay.status_code, 201)
        payment_id = retry_pay.data['payment']['id']

        proc_res = self.admin_client.post(f'/api/operations/payments/{payment_id}/process/', {
            'outcome': 'SUCCESS',
        }, format='json')
        self.assertEqual(proc_res.status_code, 200)

        wallet = Wallet.objects.get(user__username='+231770000001')
        merchant = Merchant.objects.get(merchant_id='mer_demo_001')
        self.assertEqual(wallet.balance, Decimal('0.00'))
        self.assertEqual(merchant.payable_balance, Decimal('600.00'))
        self.assertEqual(Payment.objects.get(pk=payment_id).status, Payment.STATUS_LEDGER_POSTED)

        # Reconciliation remains MATCHED & BALANCED with both recharge and payment ledger entries
        recon = self.admin_client.get('/api/operations/reconciliation/')
        self.assertEqual(recon.status_code, 200)
        self.assertTrue(recon.data['reconciliation']['all_checks_passed'])
        self.assertEqual(recon.data['reconciliation']['overall_status'], 'MATCHED')
        self.assertEqual(recon.data['reconciliation']['ledger_status'], 'BALANCED')
