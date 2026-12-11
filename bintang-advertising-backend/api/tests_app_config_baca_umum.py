from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from api.models import SystemConfig

User = get_user_model()


class AppConfigBacaUmumTests(APITestCase):
    def setUp(self):
        SystemConfig.objects.create(key='opname_visibility_settings', value='{"hideQtySistem": true}')
        SystemConfig.objects.create(key='ai_koboi_api_key', value='rahasia')

    def test_semua_role_login_boleh_baca_kunci_opname(self):
        for role in ('spv_finance', 'admin_finance', 'admin', 'staff', 'kasir'):
            self.client.force_authenticate(User.objects.create_user(username=f'u_{role}', password='x', role=role))
            res = self.client.get('/api/app-config/opname_visibility_settings/')
            self.assertEqual(res.status_code, 200, role)

    def test_kunci_lain_dan_daftar_tetap_tertutup(self):
        self.client.force_authenticate(User.objects.create_user(username='u_spv', password='x', role='spv_finance'))
        self.assertEqual(self.client.get('/api/app-config/ai_koboi_api_key/').status_code, 403)
        self.assertEqual(self.client.get('/api/app-config/').status_code, 403)

    def test_tulis_kunci_opname_tetap_khusus_owner_manager(self):
        self.client.force_authenticate(User.objects.create_user(username='u_spv2', password='x', role='spv_finance'))
        res = self.client.patch('/api/app-config/opname_visibility_settings/', {'value': 'x'}, format='json')
        self.assertEqual(res.status_code, 403)

    def test_tanpa_login_ditolak(self):
        self.assertIn(self.client.get('/api/app-config/opname_visibility_settings/').status_code, (401, 403))
