"""Pencarian GET /pos/sales/?search= juga mencocokkan nama pelanggan, tidak
cuma nomor/catatan -- konsisten dengan pencarian Laporan Pembayaran
(2026-12-19), dipakai halaman Penjualan saat menampilkan transaksi POS lunas.
"""
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from api.models import Contact
from api.pos_models import POSSale

User = get_user_model()


class POSSaleSearchTests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username='owner_pos_search', password='secret', role='owner')
        self.client.force_authenticate(self.owner)
        self.pelanggan = Contact.objects.create(nomor_wa='081200000001', nama='Budi Santoso')
        self.sale = POSSale.objects.create(
            nomor='POS-SEARCH-001', pelanggan=self.pelanggan, total=50000, status='paid',
        )
        POSSale.objects.create(nomor='POS-SEARCH-002', total=30000, status='paid')

    def test_cari_berdasarkan_nomor(self):
        res = self.client.get('/api/pos/sales/?search=SEARCH-001')
        hasil = res.data if isinstance(res.data, list) else res.data['results']
        self.assertEqual([r['nomor'] for r in hasil], ['POS-SEARCH-001'])

    def test_cari_berdasarkan_nama_pelanggan(self):
        res = self.client.get('/api/pos/sales/?search=Budi')
        hasil = res.data if isinstance(res.data, list) else res.data['results']
        self.assertEqual([r['nomor'] for r in hasil], ['POS-SEARCH-001'])

    def test_cari_tanpa_hasil(self):
        res = self.client.get('/api/pos/sales/?search=TIDAK-ADA-999')
        hasil = res.data if isinstance(res.data, list) else res.data['results']
        self.assertEqual(hasil, [])
