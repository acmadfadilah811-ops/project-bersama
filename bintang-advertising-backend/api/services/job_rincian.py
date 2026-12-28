"""Rincian tambahan SPK untuk layar Antrean Global (staff melihat isi order
SEBELUM mengklaim pekerjaan).

Dipisahkan dari serializers.py (sudah terlalu besar, lihat AGENTS.md) supaya
serializer cukup mendelegasikan satu panggilan.
"""


def catatan_order(job):
    """Catatan pelanggan tingkat ORDER (bukan per item) untuk SPK `job`.

    Catatan per item (`keterangan_detail`) sudah ada di `order_item_detail`.
    Catatan tingkat order hanya ada di alur order; SPK dari nota POS tidak
    punya padanannya, jadi dikembalikan string kosong (bukan None) agar
    frontend tidak perlu bercabang.
    """
    if not job.order_item_id:
        return ''
    return (job.order_item.order.catatan_pelanggan or '').strip()
