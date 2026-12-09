"""Tab "Tipe Pelanggan" (CustomerGroup) 403 untuk Admin/SPV Finance (2026-12-09).

Dilaporkan: "halaman tipe pelanggan hanya menampilkan guest padahal sudah
ada data agen/corporate/member". Root cause: CustomerGroupViewSet masih
pakai IsOwnerManagerAdminOrKasir (tidak termasuk admin_finance/spv_finance)
-- ketinggalan saat Customer/SupplierViewSet diperbaiki 2026-09-24 dengan
IsOwnerManagerAdminKasirOrFinanceRole. GET /api/customer-groups/ 403 utuh
untuk Finance role -> frontend CustomerSupplierApp.jsx gagal fetchGroups(),
`groups` tetap [] -> yang tampil cuma kartu "Guest" (statis di UI, bukan
dari API), tipe asli (Agen/Corporate/Member) tidak pernah termuat.
"""
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from api.customer_models import CustomerGroup

User = get_user_model()


class CustomerGroupFinanceAccessTests(APITestCase):
    def setUp(self):
        self.admin_finance = User.objects.create_user(
            username='admin_finance_grp', password='pw12345', role='admin_finance',
        )
        self.spv_finance = User.objects.create_user(
            username='spv_finance_grp', password='pw12345', role='spv_finance',
        )
        self.staff = User.objects.create_user(username='staff_grp', password='pw12345', role='staff')
        CustomerGroup.objects.create(nama='Agen')
        CustomerGroup.objects.create(nama='Corporate')
        CustomerGroup.objects.create(nama='Member')

    def test_admin_finance_dan_spv_finance_bisa_lihat_semua_tipe_pelanggan(self):
        for u in (self.admin_finance, self.spv_finance):
            self.client.force_authenticate(u)
            res = self.client.get('/api/customer-groups/')
            self.assertEqual(res.status_code, 200, res.content)
            nama = {g['nama'] for g in res.json()}
            self.assertTrue({'Agen', 'Corporate', 'Member'}.issubset(nama), nama)

    def test_staff_tetap_403(self):
        """Fix ini sengaja tidak melonggarkan ke staff -- BE-24 tetap berlaku."""
        self.client.force_authenticate(self.staff)
        res = self.client.get('/api/customer-groups/')
        self.assertEqual(res.status_code, 403)
