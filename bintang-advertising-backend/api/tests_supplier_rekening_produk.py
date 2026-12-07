"""Field rekening pembayaran Supplier + tab Produk Rincian Supplier (2026-12-07).

Temuan audit SPV Finance: (1) profil Supplier tidak punya tempat mencatat
nomor rekening pembayaran, (2) tab "Produk" di Rincian Supplier selalu kosong
walau supplier sudah punya riwayat pembelian -- ternyata memang belum pernah
disambungkan ke data Purchase/PurchaseItem sama sekali (stub statis).
"""
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from api.customer_models import Supplier
from api.product_models import Product, Purchase, PurchaseItem

User = get_user_model()


class SupplierRekeningPembayaranTest(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username='owner_sup_rek', password='pw12345', role='owner')
        self.supplier = Supplier.objects.create(nama='CV Rekening Test')

    def test_simpan_dan_baca_rekening_pembayaran(self):
        self.client.force_authenticate(user=self.owner)
        res = self.client.patch(
            f'/api/suppliers/{self.supplier.id}/',
            {
                'nama_bank': 'BCA',
                'nomor_rekening': '1234567890',
                'nama_pemilik_rekening': 'CV Rekening Test',
            },
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        self.supplier.refresh_from_db()
        self.assertEqual(self.supplier.nama_bank, 'BCA')
        self.assertEqual(self.supplier.nomor_rekening, '1234567890')

        res = self.client.get(f'/api/suppliers/{self.supplier.id}/')
        self.assertEqual(res.data['nama_bank'], 'BCA')


class SupplierProdukTest(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username='owner_sup_produk', password='pw12345', role='owner')
        self.client.force_authenticate(user=self.owner)
        self.supplier = Supplier.objects.create(nama='CV Produk Test')
        self.lain = Supplier.objects.create(nama='CV Lain')
        self.tinta = Product.objects.create(nama='Tinta Eco Solvent')
        self.roll = Product.objects.create(nama='Roll Banner')

    def _purchase(self, nomor, supplier, tanggal, status_pembelian='selesai'):
        return Purchase.objects.create(
            nomor=nomor, tanggal=tanggal, supplier_ref=supplier, status=status_pembelian,
        )

    def test_produk_kosong_tanpa_riwayat_pembelian(self):
        res = self.client.get(f'/api/suppliers/{self.supplier.id}/produk/')
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        self.assertEqual(res.data, [])

    def test_produk_teragregasi_dari_pembelian_terhubung(self):
        p1 = self._purchase('PO-REK-1', self.supplier, date(2026, 11, 1))
        PurchaseItem.objects.create(purchase=p1, product=self.tinta, qty=Decimal('5'), harga_beli=Decimal('100000'))
        p2 = self._purchase('PO-REK-2', self.supplier, date(2026, 12, 1))
        PurchaseItem.objects.create(purchase=p2, product=self.tinta, qty=Decimal('3'), harga_beli=Decimal('120000'))

        # Pembelian dari supplier LAIN tidak boleh ikut.
        p_lain = self._purchase('PO-REK-LAIN', self.lain, date(2026, 12, 1))
        PurchaseItem.objects.create(purchase=p_lain, product=self.roll, qty=Decimal('1'), harga_beli=Decimal('50000'))

        res = self.client.get(f'/api/suppliers/{self.supplier.id}/produk/')
        self.assertEqual(res.status_code, status.HTTP_200_OK, res.data)
        self.assertEqual(len(res.data), 1)
        baris = res.data[0]
        self.assertEqual(baris['nama'], 'Tinta Eco Solvent')
        self.assertEqual(baris['total_qty'], 8.0)
        self.assertEqual(baris['harga_beli_terakhir'], 120000.0)
        self.assertEqual(baris['pembelian_terakhir'], '2026-12-01')

    def test_pembelian_batal_tidak_ikut_dihitung(self):
        p1 = self._purchase('PO-REK-BATAL', self.supplier, date(2026, 12, 1), status_pembelian='batal')
        PurchaseItem.objects.create(purchase=p1, product=self.tinta, qty=Decimal('5'), harga_beli=Decimal('100000'))
        res = self.client.get(f'/api/suppliers/{self.supplier.id}/produk/')
        self.assertEqual(res.data, [])
