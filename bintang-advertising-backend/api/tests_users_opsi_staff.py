"""Dropdown Staff di form Kas Masuk/Keluar (Pendapatan/Pengeluaran) kosong
untuk kasir/admin_finance/spv_finance (2026-12-09).

Root cause: /api/users/ (CustomUserViewSet) cuma boleh dibaca owner/manager/
admin/spv/kordiv (IsOwnerManagerAdminOrSupervisorReadOnly) -- kasir/
admin_finance/spv_finance kena 403, padahal mereka boleh mencatat transaksi
Kas Masuk/Keluar lewat CanAccessFinanceVerification (lihat finance_views.py).
TambahTransaksiModal.jsx manggil /users/ untuk opsi Staff -> 403 -> dropdown
selalu kosong.

Fix: endpoint baru /api/users/opsi-staff/ -- hanya id/username/nama_lengkap
(bukan CustomUserSerializer penuh, supaya data HR seperti no_hp/alamat/
kontrak/BPJS tidak ikut terbawa ke role yang tidak berhak lihat itu).
"""
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

User = get_user_model()


class OpsiStaffTests(APITestCase):
    def setUp(self):
        self.kasir = User.objects.create_user(username='kasir_opsi_staff', password='pw12345', role='kasir')
        self.admin_finance = User.objects.create_user(
            username='admin_finance_opsi_staff', password='pw12345', role='admin_finance',
        )
        self.spv_finance = User.objects.create_user(
            username='spv_finance_opsi_staff', password='pw12345', role='spv_finance',
        )
        self.staff_biasa = User.objects.create_user(
            username='staff_opsi_staff', password='pw12345', role='staff', no_hp='081200000099',
        )
        self.staff_nonaktif = User.objects.create_user(
            username='staff_nonaktif_opsi', password='pw12345', role='staff', is_active=False,
        )

    def test_kasir_bisa_lihat_opsi_staff(self):
        self.client.force_authenticate(self.kasir)
        res = self.client.get('/api/users/opsi-staff/')
        self.assertEqual(res.status_code, 200, res.content)
        usernames = {r['username'] for r in res.json()}
        self.assertIn('staff_opsi_staff', usernames)
        self.assertNotIn('staff_nonaktif_opsi', usernames)

    def test_admin_finance_dan_spv_finance_bisa_lihat_opsi_staff(self):
        for u in (self.admin_finance, self.spv_finance):
            self.client.force_authenticate(u)
            res = self.client.get('/api/users/opsi-staff/')
            self.assertEqual(res.status_code, 200, res.content)

    def test_data_hr_sensitif_tidak_terbawa(self):
        """Endpoint ringkas ini cuma boleh balas id/username/nama_lengkap."""
        self.client.force_authenticate(self.kasir)
        res = self.client.get('/api/users/opsi-staff/')
        baris = next(r for r in res.json() if r['username'] == 'staff_opsi_staff')
        self.assertEqual(set(baris.keys()), {'id', 'username', 'nama_lengkap'})

    def test_users_biasa_tetap_403_untuk_kasir(self):
        """/api/users/ (direktori HR penuh) tetap tertutup untuk kasir -- fix
        ini sengaja TIDAK melonggarkan endpoint itu, cuma menambah yang baru."""
        self.client.force_authenticate(self.kasir)
        res = self.client.get('/api/users/')
        self.assertEqual(res.status_code, 403)

    def test_staff_biasa_tetap_tidak_bisa_opsi_staff(self):
        self.client.force_authenticate(self.staff_biasa)
        res = self.client.get('/api/users/opsi-staff/')
        self.assertEqual(res.status_code, 403)
