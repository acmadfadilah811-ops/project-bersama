"""Nomor order baru (2026-12-15, permintaan user): ``ORD-<kode unit 2 digit>-<DDMMYYYY>-<urutan 3 digit>``.

Contoh: ``ORD-02-15122026-001`` = order pertama Star Advertising pada 15 Desember 2026.

- Kode unit = id unit bisnis dua digit (StarFoto id 1 -> ``01``, Star Advertising id 2 -> ``02``);
  tanpa unit bisnis -> ``00``. Unit baru otomatis mendapat kode berikutnya, tanpa pengaturan tambahan.
- Urutan 3 digit mulai dari 001 dan di-reset tiap hari per unit, supaya nomor tetap unik walau ada banyak
  order di unit dan hari yang sama (id order = primary key). Lewat 999 lanjut 4 digit.
- Order lama (``ORD-YYYYMMDD-XXXX`` dan ``POS-ORD-...``) tidak diubah.
"""

from django.db import connection
from django.utils import timezone


def kode_unit(unit_bisnis_id):
    """Dua digit kode unit bisnis; ``00`` bila order belum punya unit."""
    try:
        return f'{int(unit_bisnis_id) % 100:02d}' if unit_bisnis_id else '00'
    except (TypeError, ValueError):
        return '00'


def _kunci_urutan(awalan):
    """Kunci advisory PostgreSQL selama transaksi berjalan, agar dua order bersamaan tidak mendapat urutan sama.

    Hanya efektif bila dipanggil di dalam ``transaction.atomic`` (checkout kasir sudah atomik); di luar itu
    kunci langsung lepas dan tabrakan nomor tetap ditolak oleh primary key.
    """
    if connection.vendor == 'postgresql':
        with connection.cursor() as cursor:
            cursor.execute('SELECT pg_advisory_xact_lock(hashtext(%s))', [awalan])


def nomor_order_baru(unit_bisnis_id=None, tanggal=None):
    """Nomor order berikutnya untuk unit bisnis dan tanggal (default hari ini, zona waktu aplikasi)."""
    from ..models import Order

    tanggal = tanggal or timezone.localdate()
    awalan = f'ORD-{kode_unit(unit_bisnis_id)}-{tanggal:%d%m%Y}-'
    _kunci_urutan(awalan)
    terakhir = 0
    for nomor in Order.objects.filter(id__startswith=awalan).values_list('id', flat=True):
        urutan = nomor[len(awalan):]
        if urutan.isdigit():
            terakhir = max(terakhir, int(urutan))
    return f'{awalan}{terakhir + 1:03d}'
