"""Nomor order baru ORD-<kode unit 2 digit>-<DDMMYYYY>-<urutan 3 digit> (2026-12-15)."""
import re
import uuid
from datetime import date

from django.test import TestCase

from .models import Order, UnitBisnis
from .services.lacak_pesanan import cari_id
from .services.nomor_order import kode_unit, nomor_order_baru

POLA = re.compile(r'^ORD-\d{2}-\d{8}-\d{3,}$')


class NomorOrderTests(TestCase):
    def test_kode_unit_dua_digit_dan_00_tanpa_unit(self):
        self.assertEqual(kode_unit(1), '01')
        self.assertEqual(kode_unit(2), '02')
        self.assertEqual(kode_unit(None), '00')
        self.assertEqual(kode_unit(105), '05')

    def test_format_kode_tanggal_dan_urutan(self):
        nomor = nomor_order_baru(2, date(2026, 12, 15))
        self.assertEqual(nomor, 'ORD-02-15122026-001')

    def test_urutan_naik_per_unit_dan_tanggal(self):
        hari = date(2026, 12, 15)
        unit = UnitBisnis.objects.create(nama='Unit Tes')
        Order.objects.create(id=nomor_order_baru(unit.id, hari), nama='A', nomor_wa='0811')
        kode = kode_unit(unit.id)
        self.assertEqual(Order.objects.get(nama='A').id, f'ORD-{kode}-15122026-001')
        Order.objects.create(id=nomor_order_baru(unit.id, hari), nama='B', nomor_wa='0812')
        self.assertEqual(nomor_order_baru(unit.id, hari), f'ORD-{kode}-15122026-003')
        # unit lain dan hari lain mulai dari 001 lagi
        self.assertEqual(nomor_order_baru(None, hari), 'ORD-00-15122026-001')
        self.assertEqual(nomor_order_baru(unit.id, date(2026, 12, 16)), f'ORD-{kode}-16122026-001')

    def test_order_lama_tidak_mengganggu_urutan(self):
        Order.objects.create(id='ORD-20261212-9827', nama='Lama', nomor_wa='0811')
        Order.objects.create(id='POS-ORD-C96507FE5A10491480ED1E7B22D46048', nama='Lama POS', nomor_wa='0812')
        self.assertEqual(nomor_order_baru(1, date(2026, 12, 12)), 'ORD-01-12122026-001')

    def test_lewat_999_lanjut_empat_digit(self):
        Order.objects.create(id='ORD-01-15122026-999', nama='A', nomor_wa='0811')
        self.assertEqual(nomor_order_baru(1, date(2026, 12, 15)), 'ORD-01-15122026-1000')

    def test_order_baru_default_memakai_format_baru(self):
        order = Order.objects.create(nama='Default', nomor_wa='0811')
        self.assertRegex(order.id, POLA)
        self.assertTrue(order.id.startswith('ORD-00-'))

    def test_bot_wa_mengenali_nomor_baru(self):
        self.assertEqual(cari_id('tolong cek ord-02-15122026-001 ya'), 'ORD-02-15122026-001')

    def test_kunci_idempotensi_unik(self):
        kunci = uuid.uuid4()
        Order.objects.create(id='ORD-01-15122026-001', nama='A', nomor_wa='0811', idempotency_key=kunci)
        from django.db import IntegrityError, transaction
        with self.assertRaises(IntegrityError), transaction.atomic():
            Order.objects.create(id='ORD-01-15122026-002', nama='B', nomor_wa='0812', idempotency_key=kunci)
