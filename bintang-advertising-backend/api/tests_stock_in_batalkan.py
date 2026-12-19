"""Pembatalan Stok Masuk yang sudah posting (POST /stock-in-documents/:id/batalkan/).

Lihat api/services/stock_in_batalkan.py untuk desain & syaratnya -- disetujui
manager sebelum koding (F1 Aturan Engineering, permintaan user 2026-12-19:
kolom "Pengembalian" di Pergerakan Stok perlu menampilkan pembatalan input).
"""
from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from accounting.models import Account, AccountClassification, AccountingSettings, JournalEntry
from api import stock_fifo
from api.product_models import (
    Product, ProductCategory, ProductStockMovement, Purchase, PurchaseItem,
    StockInDocument, StockInDocumentItem, StockLayer,
)

User = get_user_model()


class StockInBatalkanTestsBase(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username='owner_batalkan', password='secret', role='owner')
        self.client.force_authenticate(self.owner)
        self.kategori = ProductCategory.objects.create(nama='Kategori Batalkan', key='test-kat-batalkan')
        self.produk = Product.objects.create(
            nama='Produk Uji Batalkan', kategori=self.kategori,
            sku='TEST-BTL-1', qty_stok=Decimal('0'), lacak_inventori=True, harga_beli=Decimal('0'),
        )

        asset_cls = AccountClassification.objects.create(
            name='Persediaan Batalkan', account_type='asset', code_range_start=11000, code_range_end=11999,
        )
        liability_cls = AccountClassification.objects.create(
            name='Hutang Batalkan', account_type='liability', code_range_start=21000, code_range_end=21999,
        )
        inventory = Account.objects.create(code='11402', name='Persediaan Uji Batalkan', account_type='asset', classification=asset_cls)
        payable = Account.objects.create(code='21002', name='Hutang Uji Batalkan', account_type='liability', classification=liability_cls)
        advance = Account.objects.create(code='11702', name='Uang Muka Uji Batalkan', account_type='asset', classification=asset_cls)
        AccountingSettings.objects.create(
            accounting_start_date=date.today(), is_active=True,
            purchase_inventory_account=inventory, purchase_payable_account=payable,
            purchase_advance_account=advance,
        )

    def _buat_dan_posting_stock_in(self, qty=Decimal('5'), harga_beli=Decimal('10000')):
        document = StockInDocument.objects.create(tanggal=date.today(), supplier='Supplier Uji Batalkan')
        StockInDocumentItem.objects.create(document=document, product=self.produk, harga_beli=harga_beli, qty=qty)
        response = self.client.post(f'/api/stock-in-documents/{document.id}/post-document/', {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        document.refresh_from_db()
        return document


class StockInBatalkanHappyPathTests(StockInBatalkanTestsBase):
    def test_batalkan_mengembalikan_qty_dan_harga_beli(self):
        document = self._buat_dan_posting_stock_in(qty=Decimal('5'), harga_beli=Decimal('10000'))
        self.produk.refresh_from_db()
        self.assertEqual(self.produk.qty_stok, Decimal('5'))
        self.assertEqual(self.produk.harga_beli, Decimal('10000'))

        response = self.client.post(f'/api/stock-in-documents/{document.id}/batalkan/', {}, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        document.refresh_from_db()
        self.assertEqual(document.status, 'batal')
        self.produk.refresh_from_db()
        self.assertEqual(self.produk.qty_stok, Decimal('0'))
        self.assertEqual(self.produk.harga_beli, Decimal('0'))

    def test_batalkan_mencatat_movement_pengembalian(self):
        document = self._buat_dan_posting_stock_in()

        self.client.post(f'/api/stock-in-documents/{document.id}/batalkan/', {}, format='json')

        self.assertTrue(ProductStockMovement.objects.filter(
            product=self.produk, tipe='pengembalian', stock_in_document=document,
        ).exists())

    def test_batalkan_menghapus_lapisan_fifo_yang_belum_terpakai(self):
        document = self._buat_dan_posting_stock_in()
        self.assertTrue(StockLayer.objects.filter(sumber_tipe='stock_in', sumber_nomor=document.nomor).exists())

        self.client.post(f'/api/stock-in-documents/{document.id}/batalkan/', {}, format='json')

        self.assertFalse(StockLayer.objects.filter(sumber_tipe='stock_in', sumber_nomor=document.nomor).exists())

    def test_batalkan_membalik_jurnal_tanpa_menghapus_jurnal_asli(self):
        document = self._buat_dan_posting_stock_in()
        original = JournalEntry.objects.get(source_type=JournalEntry.SourceType.STOCK_IN, source_id=document.id)

        self.client.post(f'/api/stock-in-documents/{document.id}/batalkan/', {}, format='json')

        original.refresh_from_db()
        self.assertEqual(original.status, JournalEntry.Status.POSTED)  # M7: tidak pernah dihapus/diedit
        reversal = JournalEntry.objects.get(reversed_entry=original)
        self.assertEqual(
            sum(l.debit for l in reversal.lines.all()),
            sum(l.kredit for l in original.lines.all()),
        )

    def test_batalkan_dua_kali_ditolak(self):
        document = self._buat_dan_posting_stock_in()
        self.client.post(f'/api/stock-in-documents/{document.id}/batalkan/', {}, format='json')

        second = self.client.post(f'/api/stock-in-documents/{document.id}/batalkan/', {}, format='json')

        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)


class StockInBatalkanValidationTests(StockInBatalkanTestsBase):
    def test_batalkan_ditolak_bila_sudah_ada_mutasi_lain_sesudahnya(self):
        document = self._buat_dan_posting_stock_in(qty=Decimal('5'))
        # Mutasi lain (stok keluar manual) sesudah Stok Masuk ini.
        ProductStockMovement.objects.create(
            product=self.produk, tipe='keluar', qty=Decimal('1'),
            stok_awal=Decimal('5'), stok_akhir=Decimal('4'), tanggal=date.today(),
        )
        self.produk.qty_stok = Decimal('4')
        self.produk.save(update_fields=['qty_stok'])

        response = self.client.post(f'/api/stock-in-documents/{document.id}/batalkan/', {}, format='json')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('transaksi stok lain', response.data['error'])
        document.refresh_from_db()
        self.assertEqual(document.status, 'selesai')  # tidak berubah

    def test_batalkan_ditolak_bila_lapisan_sudah_terpakai_sebagian(self):
        document = self._buat_dan_posting_stock_in(qty=Decimal('5'))
        stock_fifo.consume_layers(self.produk, None, Decimal('2'))

        response = self.client.post(f'/api/stock-in-documents/{document.id}/batalkan/', {}, format='json')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('sudah terpakai', response.data['error'])

    def test_batalkan_ditolak_untuk_dokumen_dari_pembelian(self):
        purchase = Purchase.objects.create(nomor='PB-BTL-001', tanggal=date.today(), supplier='Supplier PO')
        PurchaseItem.objects.create(purchase=purchase, product=self.produk, harga_beli=Decimal('10000'), qty=Decimal('5'))
        document = StockInDocument.objects.create(tanggal=date.today(), supplier='Supplier PO', purchase=purchase)
        StockInDocumentItem.objects.create(document=document, product=self.produk, harga_beli=Decimal('10000'), qty=Decimal('5'))
        response = self.client.post(f'/api/stock-in-documents/{document.id}/post-document/', {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)

        response = self.client.post(f'/api/stock-in-documents/{document.id}/batalkan/', {}, format='json')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('Retur Pembelian', response.data['error'])

    def test_batalkan_ditolak_untuk_dokumen_draft(self):
        document = StockInDocument.objects.create(tanggal=date.today(), supplier='Supplier Draft')
        StockInDocumentItem.objects.create(document=document, product=self.produk, harga_beli=Decimal('10000'), qty=Decimal('5'))

        response = self.client.post(f'/api/stock-in-documents/{document.id}/batalkan/', {}, format='json')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_batalkan_ditolak_untuk_role_tanpa_akses(self):
        document = self._buat_dan_posting_stock_in()
        kasir = User.objects.create_user(username='kasir_batalkan', password='secret', role='kasir')
        self.client.force_authenticate(kasir)

        response = self.client.post(f'/api/stock-in-documents/{document.id}/batalkan/', {}, format='json')

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
