"""Regresi: kolom Masuk/Keluar rekap Pergerakan Stok harus ikut memuat Stok Opname & Saldo Awal.

Laporan user 2026-12-15: opname +500 membuat stok benar (Awal & Sisa berubah) tetapi semua kolom
mutasi kosong. Rumus yang harus selalu cocok: Awal + Masuk + Pengembalian - Penjualan - Keluar = Sisa.
"""
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from .product_models import Product, ProductCategory, ProductStockMovement
from .services.ringkasan_mutasi_stok import jumlahkan_mutasi

User = get_user_model()


class KolomRekapPergerakanStokTests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username='owner_kolom_mov', password='x', role='owner')
        self.client.force_authenticate(self.owner)
        kategori = ProductCategory.objects.create(nama='Kategori Kolom Mov', key='test-kat-kolom-mov')
        self.produk = Product.objects.create(
            nama='Produk Kolom Mov', kategori=kategori, sku='KOLOM-MOV-1', qty_stok=0, lacak_inventori=True,
        )
        self.hari = date.today()

    def _mutasi(self, tipe, qty, awal, akhir):
        return ProductStockMovement.objects.create(
            product=self.produk, tipe=tipe, qty=Decimal(qty), stok_awal=Decimal(awal),
            stok_akhir=Decimal(akhir), tanggal=self.hari,
        )

    def _baris(self):
        self.produk.qty_stok = 0
        res = self.client.get('/api/product-stock-movements/summary/', {
            'start_date': self.hari.isoformat(), 'end_date': self.hari.isoformat(), 'search': 'Produk Kolom Mov',
        })
        self.assertEqual(res.status_code, 200, res.content)
        data = res.json()
        rows = data['results'] if isinstance(data, dict) else data
        return [r for r in rows if r['product'] == 'Produk Kolom Mov'][0]

    def test_opname_tambah_masuk_kolom_masuk(self):
        self._mutasi('opname', '500', '10000', '10500')
        self._mutasi('opname', '500', '10500', '11000')
        baris = self._baris()
        self.assertEqual(baris['initial'], 10000.0)
        self.assertEqual(baris['in'], 1000.0)
        self.assertEqual(baris['out'], 0.0)
        self.assertEqual(baris['sisa'], 11000.0)

    def test_opname_kurang_masuk_kolom_keluar(self):
        self._mutasi('opname', '1000', '11000', '10000')
        baris = self._baris()
        self.assertEqual(baris['out'], 1000.0)
        self.assertEqual(baris['in'], 0.0)

    def test_semua_jenis_mutasi_cocok_dengan_sisa(self):
        self._mutasi('masuk', '10', '100', '110')
        self._mutasi('penjualan', '4', '110', '106')
        self._mutasi('pengembalian', '1', '106', '107')
        self._mutasi('keluar', '2', '107', '105')
        self._mutasi('opname', '5', '105', '110')
        baris = self._baris()
        hitung = (baris['initial'] + baris['in'] + baris['returnStock']
                  - baris['sales'] - baris['out'])
        self.assertEqual(hitung, baris['sisa'])
        self.assertEqual((baris['in'], baris['returnStock'], baris['sales'], baris['out']),
                         (15.0, 1.0, 4.0, 2.0))

    def test_opname_tanpa_selisih_tidak_dihitung(self):
        m = self._mutasi('opname', '0', '50', '50')
        self.assertEqual(jumlahkan_mutasi([m]), {'in': 0.0, 'out': 0.0, 'sales': 0.0, 'returnStock': 0.0})

    def test_saldo_awal_dihitung_sebagai_masuk(self):
        m = self._mutasi('saldo_awal', '30', '0', '30')
        self.assertEqual(jumlahkan_mutasi([m])['in'], 30.0)
