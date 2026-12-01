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
