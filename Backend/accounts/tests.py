from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient


class AuthTests(TestCase):
    def setUp(self):
        call_command('seed_demo_data')
        self.client = APIClient()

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
