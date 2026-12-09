"""Reproduksi: "Tipe transaksi" belum muncul di form Tambah Pendapatan/
Pengeluaran padahal sudah ditambahkan di tab Tipe Transaksi (audit SPV
Finance 2026-12-07, poin ke-2 dari 4 yang masih tertunda).

TambahTransaksiModal.jsx memanggil persis
GET /api/cash-transaction-types/?tipe=pendapatan (atau 'pengeluaran')
untuk mengisi dropdown "Tipe Transaksi". Test ini mereproduksi alur end-to-
end: owner membuat tipe baru lewat tab Tipe Transaksi, lalu admin_finance/
spv_finance/kasir membuka form Tambah Pendapatan dan memanggil endpoint yang
sama persis seperti modal itu.
"""
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

User = get_user_model()


class TipeTransaksiDropdownFinanceTests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username='owner_tipe_dd', password='secret', role='owner')
        self.admin_finance = User.objects.create_user(username='admin_finance_tipe_dd', password='secret', role='admin_finance')
        self.spv_finance = User.objects.create_user(username='spv_finance_tipe_dd', password='secret', role='spv_finance')
        self.kasir = User.objects.create_user(username='kasir_tipe_dd', password='secret', role='kasir')

        # Owner menambah tipe baru lewat tab "Tipe Transaksi" (persis alur
        # TambahTipeTransaksiForm.jsx -> handleSaveTipe -> tipe di-lowercase).
        self.client.force_authenticate(self.owner)
        res = self.client.post('/api/cash-transaction-types/', {'nama': 'Tips Pelanggan', 'tipe': 'pendapatan'}, format='json')
        assert res.status_code == status.HTTP_201_CREATED, res.content

    def test_admin_finance_melihat_tipe_yang_baru_ditambahkan_owner(self):
        self.client.force_authenticate(self.admin_finance)
        res = self.client.get('/api/cash-transaction-types/', {'tipe': 'pendapatan'})
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.content)
        nama = {t['nama'] for t in res.json()}
        self.assertIn('Tips Pelanggan', nama)

    def test_spv_finance_melihat_tipe_yang_baru_ditambahkan_owner(self):
        self.client.force_authenticate(self.spv_finance)
        res = self.client.get('/api/cash-transaction-types/', {'tipe': 'pendapatan'})
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.content)
        nama = {t['nama'] for t in res.json()}
        self.assertIn('Tips Pelanggan', nama)

    def test_kasir_melihat_tipe_yang_baru_ditambahkan_owner(self):
        self.client.force_authenticate(self.kasir)
        res = self.client.get('/api/cash-transaction-types/', {'tipe': 'pendapatan'})
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.content)
        nama = {t['nama'] for t in res.json()}
        self.assertIn('Tips Pelanggan', nama)

    def test_filter_pengeluaran_tidak_ikut_bawa_tipe_pendapatan(self):
        """Sekaligus pastikan filter ?tipe= benar-benar memisah, bukan cuma
        kebetulan semua tipe ikut lolos karena permission longgar."""
        self.client.force_authenticate(self.spv_finance)
        res = self.client.get('/api/cash-transaction-types/', {'tipe': 'pengeluaran'})
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.content)
        nama = {t['nama'] for t in res.json()}
        self.assertNotIn('Tips Pelanggan', nama)
