from decimal import Decimal

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import Merchant
from ledger.models import LedgerEntry
from payments.models import Payment
from wallet.models import Wallet


class PaymentWorkflowTests(TestCase):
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

    def test_role_isolation(self):
        self.assertEqual(self.customer_client.get('/api/merchant/overview/').status_code, 403)
        self.assertEqual(self.customer_client.get('/api/operations/dashboard/').status_code, 403)
        self.assertEqual(self.merchant_client.get('/api/wallet/').status_code, 403)
        self.assertEqual(self.merchant_client.get('/api/operations/dashboard/').status_code, 403)
        self.assertEqual(self.admin_client.get('/api/wallet/').status_code, 403)

    def test_successful_and_failed_payment_workflow_and_duplicate_block(self):
        # 1. Customer submits Food payment ($45.50) and Water payment ($20.00)
        res_food = self.customer_client.post('/api/customer/payments/', {
            'category': 'FOOD',
            'amount': '45.50',
            'description': 'Rice and groceries',
        }, format='json')
        self.assertEqual(res_food.status_code, 201)
        self.assertEqual(res_food.data['payment']['status'], 'PROVIDER_PENDING')
        food_id = res_food.data['payment']['id']

        res_water = self.customer_client.post('/api/customer/payments/', {
            'category': 'WATER',
            'amount': '20.00',
            'description': 'Monthly water bill',
        }, format='json')
        self.assertEqual(res_water.status_code, 201)
        water_id = res_water.data['payment']['id']

        # Wallet and merchant balances must NOT change while PROVIDER_PENDING
        wallet = Wallet.objects.get(user__username='+231770000001')
        merchant = Merchant.objects.get(merchant_id='mer_demo_001')
        self.assertEqual(wallet.balance, Decimal('500.00'))
        self.assertEqual(merchant.payable_balance, Decimal('0.00'))
        self.assertEqual(LedgerEntry.objects.count(), 0)

        # 2. Admin approves Food payment -> LEDGER_POSTED
        proc_food = self.admin_client.post(f'/api/operations/payments/{food_id}/process/', {
            'outcome': 'SUCCESS',
        }, format='json')
        self.assertEqual(proc_food.status_code, 200)
        self.assertEqual(proc_food.data['payment']['status'], 'LEDGER_POSTED')

        wallet.refresh_from_db()
        merchant.refresh_from_db()
        self.assertEqual(wallet.balance, Decimal('454.50'))
        self.assertEqual(merchant.payable_balance, Decimal('45.50'))
        self.assertEqual(LedgerEntry.objects.filter(payment_id=food_id).count(), 2)

        # Duplicate processing on LEDGER_POSTED must fail
        dup_food = self.admin_client.post(f'/api/operations/payments/{food_id}/process/', {
            'outcome': 'SUCCESS',
        }, format='json')
        self.assertEqual(dup_food.status_code, 400)
        wallet.refresh_from_db()
        self.assertEqual(wallet.balance, Decimal('454.50'))

        # 3. Admin marks Water payment FAILED
        proc_water = self.admin_client.post(f'/api/operations/payments/{water_id}/process/', {
            'outcome': 'FAILED',
            'failure_reason': 'Provider timeout',
        }, format='json')
        self.assertEqual(proc_water.status_code, 200)
        self.assertEqual(proc_water.data['payment']['status'], 'FAILED')

        wallet.refresh_from_db()
        merchant.refresh_from_db()
        self.assertEqual(wallet.balance, Decimal('454.50'))
        self.assertEqual(merchant.payable_balance, Decimal('45.50'))
        self.assertEqual(LedgerEntry.objects.filter(payment_id=water_id).count(), 0)

        # Duplicate processing on FAILED must fail
        dup_water = self.admin_client.post(f'/api/operations/payments/{water_id}/process/', {
            'outcome': 'SUCCESS',
        }, format='json')
        self.assertEqual(dup_water.status_code, 400)

    def test_insufficient_balance_rejected(self):
        # Case 1: Wallet 500.00, payment 600.00 -> rejected with 400 and structured shortfall
        res = self.customer_client.post('/api/customer/payments/', {
            'category': 'FOOD',
            'amount': '600.00',
        }, format='json')
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data['code'], 'INSUFFICIENT_BALANCE')
        self.assertEqual(res.data['title'], 'Insufficient Wallet Balance')
        self.assertEqual(res.data['available_balance'], '500.00')
        self.assertEqual(res.data['required_amount'], '600.00')
        self.assertEqual(res.data['shortfall_amount'], '100.00')
        self.assertIn('Please add', res.data['detail'])

        wallet = Wallet.objects.get(user__username='+231770000001')
        self.assertEqual(wallet.balance, Decimal('500.00'))
        self.assertEqual(Payment.objects.count(), 0)
        self.assertEqual(LedgerEntry.objects.count(), 0)

    def test_valid_payment_within_balance_debits_to_expected_remaining(self):
        # Case 2: Wallet 500.00, payment 300.00 -> accepted, posted, remaining balance 200.00
        create_res = self.customer_client.post('/api/customer/payments/', {
            'category': 'WATER',
            'amount': '300.00',
        }, format='json')
        self.assertEqual(create_res.status_code, 201)
        payment_id = create_res.data['payment']['id']

        proc_res = self.admin_client.post(f'/api/operations/payments/{payment_id}/process/', {
            'outcome': 'SUCCESS',
        }, format='json')
        self.assertEqual(proc_res.status_code, 200)
        self.assertEqual(proc_res.data['payment']['status'], 'LEDGER_POSTED')

        wallet = Wallet.objects.get(user__username='+231770000001')
        merchant = Merchant.objects.get(merchant_id='mer_demo_001')
        self.assertEqual(wallet.balance, Decimal('200.00'))
        self.assertEqual(merchant.payable_balance, Decimal('300.00'))
        self.assertEqual(LedgerEntry.objects.filter(payment_id=payment_id).count(), 2)

    def test_two_pending_payments_exceeding_wallet_balance(self):
        # Wallet starts at 500.00 LRD; two pending 300.00 payments pass initiation
        p1_res = self.customer_client.post('/api/customer/payments/', {
            'category': 'FOOD',
            'amount': '300.00',
        }, format='json')
        p2_res = self.customer_client.post('/api/customer/payments/', {
            'category': 'WATER',
            'amount': '300.00',
        }, format='json')
        self.assertEqual(p1_res.status_code, 201)
        self.assertEqual(p2_res.status_code, 201)

        p1_id = p1_res.data['payment']['id']
        p2_id = p2_res.data['payment']['id']

        # Approving first reduces wallet to 200.00 LRD
        ok1 = self.admin_client.post(f'/api/operations/payments/{p1_id}/process/', {
            'outcome': 'SUCCESS',
        }, format='json')
        self.assertEqual(ok1.status_code, 200)

        # Approving second (300.00 > 200.00) must fail cleanly without overdraft
        overdraft = self.admin_client.post(f'/api/operations/payments/{p2_id}/process/', {
            'outcome': 'SUCCESS',
        }, format='json')
        self.assertEqual(overdraft.status_code, 400)

        wallet = Wallet.objects.get(user__username='+231770000001')
        merchant = Merchant.objects.get(merchant_id='mer_demo_001')
        self.assertEqual(wallet.balance, Decimal('200.00'))
        self.assertEqual(merchant.payable_balance, Decimal('300.00'))
        self.assertEqual(Payment.objects.get(pk=p2_id).status, Payment.STATUS_PROVIDER_PENDING)

    def test_recharge_500_pay_600_leaves_400_and_exact_counts_across_portals(self):
        # 1. Initial wallet is 500.00 -> recharge 500.00 -> updated balance 1000.00
        order_id = self.customer_client.post('/api/wallet/recharge/orders/', {
            'amount': '500.00',
        }, format='json').data['recharge']['gateway_order_id']
        rch_ok = self.customer_client.post('/api/wallet/recharge/sandbox-callback/', {
            'order_id': order_id,
            'outcome': 'SUCCESS',
        }, format='json')
        self.assertEqual(rch_ok.status_code, 200)
        self.assertEqual(rch_ok.data['wallet_balance'], '1000.00')

        # 2. Customer creates Food payment 600.00 -> still PROVIDER_PENDING (balance unchanged, successful count 0)
        p_ok = self.customer_client.post('/api/customer/payments/', {
            'category': 'FOOD',
            'amount': '600.00',
        }, format='json')
        self.assertEqual(p_ok.status_code, 201)
        p_ok_id = p_ok.data['payment']['id']

        cust_wallet_pending = self.customer_client.get('/api/wallet/')
        self.assertEqual(cust_wallet_pending.data['balance'], '1000.00')
        self.assertEqual(cust_wallet_pending.data['summary']['successful_payment_count'], 0)

        # 3. Admin approves 600.00 payment -> wallet becomes 400.00, 1 debit ledger entry, count=1 across all 3 portals
        proc_ok = self.admin_client.post(f'/api/operations/payments/{p_ok_id}/process/', {
            'outcome': 'SUCCESS',
        }, format='json')
        self.assertEqual(proc_ok.status_code, 200)
        self.assertEqual(proc_ok.data['wallet_balance'], '400.00')
        self.assertEqual(proc_ok.data['merchant_payable_balance'], '600.00')

        self.assertEqual(
            LedgerEntry.objects.filter(
                payment_id=p_ok_id,
                entry_type=LedgerEntry.ENTRY_DEBIT,
                account_type=LedgerEntry.ACCOUNT_CUSTOMER_WALLET,
            ).count(),
            1,
        )

        # 4. Try a failed payment (100.00) -> wallet stays 400.00 and successful count stays 1
        p_fail_id = self.customer_client.post('/api/customer/payments/', {
            'category': 'FOOD',
            'amount': '100.00',
        }, format='json').data['payment']['id']
        proc_fail = self.admin_client.post(f'/api/operations/payments/{p_fail_id}/process/', {
            'outcome': 'FAILED',
        }, format='json')
        self.assertEqual(proc_fail.status_code, 200)

        # 5. Duplicate callback on the 600.00 payment -> rejected (400), no extra deduction or count
        dup_proc = self.admin_client.post(f'/api/operations/payments/{p_ok_id}/process/', {
            'outcome': 'SUCCESS',
        }, format='json')
        self.assertEqual(dup_proc.status_code, 400)

        self.assertEqual(
            LedgerEntry.objects.filter(
                payment_id=p_ok_id,
                entry_type=LedgerEntry.ENTRY_DEBIT,
            ).count(),
            1,
        )

        # Verify Customer, Merchant, and Admin endpoints all report exact balance and successful count = 1
        cust_after = self.customer_client.get('/api/wallet/')
        self.assertEqual(cust_after.data['balance'], '400.00')
        self.assertEqual(cust_after.data['summary']['successful_payment_count'], 1)
        self.assertEqual(cust_after.data['summary']['posted_count'], 1)

        merch_after = self.merchant_client.get('/api/merchant/overview/')
        self.assertEqual(merch_after.data['merchant']['payable_balance'], '600.00')
        self.assertEqual(merch_after.data['merchant']['successful_payment_count'], 1)

        admin_dash = self.admin_client.get('/api/operations/dashboard/')
        self.assertEqual(admin_dash.data['stats']['total_wallet_balance'], '400.00')
        self.assertEqual(admin_dash.data['stats']['successful_payment_count'], 1)

        admin_accounts = self.admin_client.get('/api/operations/accounts/')
        self.assertEqual(admin_accounts.data['customers'][0]['wallet_balance'], '400.00')
