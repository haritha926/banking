from decimal import Decimal

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from wallet.models import Wallet


class AuthTests(TestCase):
    def setUp(self):
        cache.clear()
        call_command('seed_demo_data')
        self.client = APIClient()

    def test_customer_signup_creates_wallet_and_blocks_duplicates(self):
        res = self.client.post('/api/auth/register/', {
            'account_type': 'CUSTOMER',
            'full_name': 'Alice Doe',
            'phone': '+231770000099',
            'password': '5678',
        }, format='json')
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data['user']['role'], 'CUSTOMER')
        self.assertEqual(res.data['user']['phone'], '+231770000099')

        wallet = Wallet.objects.get(user__username='+231770000099')
        self.assertEqual(wallet.balance, Decimal('500.00'))

        dup = self.client.post('/api/auth/register/', {
            'account_type': 'CUSTOMER',
            'full_name': 'Alice Duplicate',
            'phone': '+231770000099',
            'password': '5678',
        }, format='json')
        self.assertEqual(dup.status_code, 400)

    def test_merchant_signup_and_admin_signup_blocked(self):
        res = self.client.post('/api/auth/register/', {
            'account_type': 'MERCHANT',
            'business_name': 'Fresh Water Co',
            'merchant_id': 'mer_fresh_01',
            'password': '4321',
        }, format='json')
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data['user']['role'], 'MERCHANT')
        self.assertEqual(res.data['user']['merchant_id'], 'mer_fresh_01')

        admin_reg = self.client.post('/api/auth/register/', {
            'account_type': 'ADMIN',
            'password': 'password123',
        }, format='json')
        self.assertEqual(admin_reg.status_code, 400)

    def test_customer_login_and_me_and_logout(self):
        res = self.client.post('/api/auth/login/', {
            'portal': 'CUSTOMER',
            'identifier': '+231770000001',
            'password': '1234',
        }, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['user']['role'], 'CUSTOMER')
        token = res.data['token']

        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token}')
        me_res = self.client.get('/api/auth/me/')
        self.assertEqual(me_res.status_code, 200)
        self.assertEqual(me_res.data['user']['phone'], '+231770000001')

        logout_res = self.client.post('/api/auth/logout/')
        self.assertEqual(logout_res.status_code, 200)

        me_after = self.client.get('/api/auth/me/')
        self.assertEqual(me_after.status_code, 401)

    def test_merchant_login_and_wrong_portal_rejected(self):
        res = self.client.post('/api/auth/login/', {
            'portal': 'MERCHANT',
            'identifier': 'mer_demo_001',
            'password': '1234',
        }, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['user']['role'], 'MERCHANT')
        self.assertEqual(res.data['user']['merchant_id'], 'mer_demo_001')

        wrong_portal = self.client.post('/api/auth/login/', {
            'portal': 'ADMIN',
            'identifier': 'mer_demo_001',
            'password': '1234',
        }, format='json')
        self.assertEqual(wrong_portal.status_code, 400)

    def test_admin_login(self):
        res = self.client.post('/api/auth/login/', {
            'portal': 'ADMIN',
            'identifier': 'admin',
            'password': 'admin123',
        }, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['user']['role'], 'ADMIN')

    def test_create_admin_command_and_login(self):
        call_command('create_admin', username='ops_lead', password='StrongPass99')
        res = self.client.post('/api/auth/login/', {
            'portal': 'ADMIN',
            'identifier': 'ops_lead',
            'password': 'StrongPass99',
        }, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['user']['role'], 'ADMIN')

    def test_phone_normalization_and_validation(self):
        bad_phone = self.client.post('/api/auth/register/', {
            'account_type': 'CUSTOMER',
            'full_name': 'Bad Phone',
            'phone': 'not-a-phone',
            'password': '1234',
        }, format='json')
        self.assertEqual(bad_phone.status_code, 400)

        spaced_signup = self.client.post('/api/auth/register/', {
            'account_type': 'CUSTOMER',
            'full_name': 'Normalized User',
            'phone': '+231 770-000-088',
            'password': '1234',
        }, format='json')
        self.assertEqual(spaced_signup.status_code, 201)
        self.assertEqual(spaced_signup.data['user']['phone'], '+231770000088')

        spaced_login = self.client.post('/api/auth/login/', {
            'portal': 'CUSTOMER',
            'identifier': '+231 770 000 088',
            'password': '1234',
        }, format='json')
        self.assertEqual(spaced_login.status_code, 200)

    def test_login_and_registration_rate_limiting(self):
        cache.clear()
        # auth_login rate is 15/minute
        for _ in range(15):
            res = self.client.post('/api/auth/login/', {
                'portal': 'CUSTOMER',
                'identifier': '+231770000001',
                'password': 'wrong',
            }, format='json')
            self.assertEqual(res.status_code, 400)

        throttled_login = self.client.post('/api/auth/login/', {
            'portal': 'CUSTOMER',
            'identifier': '+231770000001',
            'password': '1234',
        }, format='json')
        self.assertEqual(throttled_login.status_code, 429)

        cache.clear()
        # auth_register rate is 10/minute
        for idx in range(10):
            res = self.client.post('/api/auth/register/', {
                'account_type': 'CUSTOMER',
                'full_name': f'User {idx}',
                'phone': f'+2317710000{idx:02d}',
                'password': '1234',
            }, format='json')
            self.assertEqual(res.status_code, 201)

        throttled_reg = self.client.post('/api/auth/register/', {
            'account_type': 'CUSTOMER',
            'full_name': 'Blocked User',
            'phone': '+231771000099',
            'password': '1234',
        }, format='json')
        self.assertEqual(throttled_reg.status_code, 429)
        cache.clear()


class MerchantPortalTests(TestCase):
    def setUp(self):
        cache.clear()
        call_command('seed_demo_data')
        self.anon_client = APIClient()
        self.customer_client = APIClient()
        self.merchant_a_client = APIClient()
        self.merchant_b_client = APIClient()
        self.admin_client = APIClient()

        # Register Merchant B
        reg_b = self.anon_client.post('/api/auth/register/', {
            'account_type': 'MERCHANT',
            'business_name': 'Green Valley Grocers',
            'merchant_id': 'mer_green_02',
            'password': 'pass9999',
        }, format='json')
        self.assertEqual(reg_b.status_code, 201)

        cust_token = self.anon_client.post('/api/auth/login/', {
            'portal': 'CUSTOMER',
            'identifier': '+231770000001',
            'password': '1234',
        }, format='json').data['token']
        self.customer_client.credentials(HTTP_AUTHORIZATION=f'Token {cust_token}')

        merch_a_token = self.anon_client.post('/api/auth/login/', {
            'portal': 'MERCHANT',
            'identifier': 'mer_demo_001',
            'password': '1234',
        }, format='json').data['token']
        self.merchant_a_client.credentials(HTTP_AUTHORIZATION=f'Token {merch_a_token}')

        merch_b_token = self.anon_client.post('/api/auth/login/', {
            'portal': 'MERCHANT',
            'identifier': 'MER_GREEN_02',
            'password': 'pass9999',
        }, format='json').data['token']
        self.merchant_b_client.credentials(HTTP_AUTHORIZATION=f'Token {merch_b_token}')

        admin_token = self.anon_client.post('/api/auth/login/', {
            'portal': 'ADMIN',
            'identifier': 'admin',
            'password': 'admin123',
        }, format='json').data['token']
        self.admin_client.credentials(HTTP_AUTHORIZATION=f'Token {admin_token}')

    def test_merchant_login_role_preservation_and_case_insensitive_duplicate_block(self):
        # Case-variant duplicate merchant_id signup must be blocked
        dup = self.anon_client.post('/api/auth/register/', {
            'account_type': 'MERCHANT',
            'business_name': 'Duplicate Case Co',
            'merchant_id': 'MER_DEMO_001',
            'password': '1234',
        }, format='json')
        self.assertEqual(dup.status_code, 400)

        # Merchant user with is_staff=True must STILL resolve role='MERCHANT', never 'ADMIN'
        from django.contrib.auth.models import User
        merch_user = User.objects.get(username='mer_demo_001')
        merch_user.is_staff = True
        merch_user.save(update_fields=['is_staff'])

        login_res = self.anon_client.post('/api/auth/login/', {
            'portal': 'MERCHANT',
            'identifier': 'mer_demo_001',
            'password': '1234',
        }, format='json')
        self.assertEqual(login_res.status_code, 200)
        self.assertEqual(login_res.data['user']['role'], 'MERCHANT')

        # Even with is_staff=True, MERCHANT user cannot log into ADMIN portal or call admin APIs
        wrong_admin_login = self.anon_client.post('/api/auth/login/', {
            'portal': 'ADMIN',
            'identifier': 'mer_demo_001',
            'password': '1234',
        }, format='json')
        self.assertEqual(wrong_admin_login.status_code, 400)
        self.assertEqual(self.merchant_a_client.get('/api/operations/dashboard/').status_code, 403)

    def test_merchant_profile_dashboard_and_cross_merchant_isolation(self):
        # Customer pays Merchant A: Food 120.00 (SUCCESS), Water 50.00 (FAILED), Food 30.00 (PENDING)
        # Customer pays Merchant B: Water 80.00 (SUCCESS)
        p_a_ok = self.customer_client.post('/api/customer/payments/', {
            'merchant_id': 'mer_demo_001',
            'category': 'FOOD',
            'amount': '120.00',
            'description': 'Merchant A groceries',
        }, format='json').data['payment']['id']
        p_a_fail = self.customer_client.post('/api/customer/payments/', {
            'merchant_id': 'mer_demo_001',
            'category': 'WATER',
            'amount': '50.00',
            'description': 'Merchant A failed utility',
        }, format='json').data['payment']['id']
        p_a_pend = self.customer_client.post('/api/customer/payments/', {
            'merchant_id': 'mer_demo_001',
            'category': 'FOOD',
            'amount': '30.00',
            'description': 'Merchant A pending order',
        }, format='json').data['payment']['id']
        p_b_ok = self.customer_client.post('/api/customer/payments/', {
            'merchant_id': 'mer_green_02',
            'category': 'WATER',
            'amount': '80.00',
            'description': 'Merchant B supply',
        }, format='json').data['payment']['id']

        self.admin_client.post(f'/api/operations/payments/{p_a_ok}/process/', {'outcome': 'SUCCESS'}, format='json')
        self.admin_client.post(f'/api/operations/payments/{p_a_fail}/process/', {
            'outcome': 'FAILED',
            'failure_reason': 'Gateway declined',
        }, format='json')
        self.admin_client.post(f'/api/operations/payments/{p_b_ok}/process/', {'outcome': 'SUCCESS'}, format='json')

        # Merchant A overview & profile
        ov_a = self.merchant_a_client.get('/api/merchant/overview/')
        self.assertEqual(ov_a.status_code, 200)
        m_a = ov_a.data['merchant']
        self.assertEqual(m_a['merchant_id'], 'mer_demo_001')
        self.assertEqual(m_a['business_name'], 'City Food & Water Utility')
        self.assertEqual(m_a['payable_balance'], '120.00')
        self.assertEqual(m_a['total_received_amount'], '120.00')
        self.assertEqual(m_a['successful_payment_count'], 1)
        self.assertEqual(m_a['pending_count'], 1)
        self.assertEqual(m_a['failed_count'], 1)
        self.assertEqual(m_a['failed_amount'], '50.00')
        self.assertEqual({p['id'] for p in ov_a.data['payment_history']}, {p_a_ok, p_a_fail, p_a_pend})
        self.assertNotIn(p_b_ok, {p['id'] for p in ov_a.data['payment_history']})

        prof_a = self.merchant_a_client.get('/api/merchant/profile/')
        self.assertEqual(prof_a.status_code, 200)
        self.assertEqual(prof_a.data['profile']['merchant_id'], 'mer_demo_001')
        self.assertEqual(prof_a.data['profile']['total_received_amount'], '120.00')

        # Filtered Merchant A transactions endpoint excludes FAILED unless requested and excludes Merchant B
        tx_a_posted = self.merchant_a_client.get('/api/merchant/transactions/?status=LEDGER_POSTED')
        self.assertEqual(tx_a_posted.status_code, 200)
        self.assertEqual([t['id'] for t in tx_a_posted.data['transactions']], [p_a_ok])

        # Merchant B sees ONLY Merchant B records
        ov_b = self.merchant_b_client.get('/api/merchant/overview/')
        self.assertEqual(ov_b.status_code, 200)
        m_b = ov_b.data['merchant']
        self.assertEqual(m_b['merchant_id'], 'mer_green_02')
        self.assertEqual(m_b['business_name'], 'Green Valley Grocers')
        self.assertEqual(m_b['payable_balance'], '80.00')
        self.assertEqual(m_b['total_received_amount'], '80.00')
        self.assertEqual(m_b['successful_payment_count'], 1)
        self.assertEqual([p['id'] for p in ov_b.data['payment_history']], [p_b_ok])

        # Unauthorized portal endpoints must reject Customer/Admin/Anon on /api/merchant/*
        for url in ('/api/merchant/overview/', '/api/merchant/profile/', '/api/merchant/transactions/'):
            self.assertEqual(self.anon_client.get(url).status_code, 401)
            self.assertEqual(self.customer_client.get(url).status_code, 403)
            self.assertEqual(self.admin_client.get(url).status_code, 403)
