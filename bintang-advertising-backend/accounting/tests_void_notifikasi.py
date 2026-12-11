from django.contrib.auth import get_user_model
from django.test import TestCase

from accounting.models import NotifikasiKeuangan
from accounting.services.void_notifikasi import notifikasi_void_order, notifikasi_void_pos
from api.models import Order, OrderItem
from api.pos_models import POSSale, POSSaleItem

User = get_user_model()


class VoidNotifikasiRincianTests(TestCase):
    def setUp(self):
        self.kasir = User.objects.create_user(username='kasir_vn', password='x', role='kasir')

    def test_void_pos_menyertakan_nomor_total_dan_produk(self):
        sale = POSSale.objects.create(nomor='POS-VN-1', kasir=self.kasir, total=75000)
        POSSaleItem.objects.create(
            sale=sale, nama_snapshot='Banner 3x1', qty=2, harga_snapshot=25000, subtotal=50000,
        )
        notifikasi_void_pos(sale, actor=self.kasir)
        n = NotifikasiKeuangan.objects.get(kunci=f'void-pos-{sale.pk}')
        self.assertIn('POS-VN-1', n.pesan)
        self.assertIn('Rp 75.000', n.pesan)
        self.assertIn('2x Banner 3x1', n.pesan)

    def test_void_order_menyertakan_nomor_total_dan_produk(self):
        order = Order.objects.create(nomor_wa='081', nama='Budi')
        OrderItem.objects.create(order=order, jenis_produk='Stiker Cromo', qty=3, harga_jual=30000)
        order.refresh_from_db()
        notifikasi_void_order(order, actor=self.kasir, alasan='salah input')
        n = NotifikasiKeuangan.objects.get(kunci=f'void-order-{order.pk}')
        self.assertIn(order.id, n.pesan)
        self.assertIn('3x Stiker Cromo', n.pesan)
        self.assertIn('salah input', n.pesan)
