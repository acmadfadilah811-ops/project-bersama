"""Notifikasi void transaksi (POS & pembatalan Pesanan) ke SPV Finance,
Owner, dan Manager (2026-12-10) -- dipanggil dari api/pos_services.py
(void_sale) dan api/services/order_actions.py (batalkan_order) persis saat
void/pembatalan selesai diproses, supaya finance tahu tiap kali ada
transaksi yang dibatalkan beserta detailnya (nomor, nilai, siapa yang
void/membatalkan, alasan). Dibaca lewat lonceng notifikasi yang sudah ada
(NotifikasiKeuanganBell.jsx -> /accounting/notifikasi/), tidak perlu
endpoint/model baru -- `get_or_create` berdasar `kunci` supaya pemanggilan
ulang (mis. retry) tidak menggandakan notifikasi."""
from ..models import NotifikasiKeuangan


def _rupiah(nilai):
    try:
        return f"Rp {int(nilai):,}".replace(',', '.')
    except (TypeError, ValueError):
        return f"Rp {nilai}"


def _nama_aktor(actor):
    if not actor:
        return '-'
    return getattr(actor, 'nama_lengkap', '') or getattr(actor, 'username', '') or '-'


def notifikasi_void_pos(sale, actor, alasan=""):
    """Dipanggil dari void_sale() SETELAH sale.status = 'void' disimpan."""
    nama_pelanggan = sale.pelanggan.nama if sale.pelanggan_id else 'Umum'
    pesan = (
        f"Transaksi POS {sale.nomor} ({nama_pelanggan}) senilai {_rupiah(sale.total)} "
        f"di-void oleh {_nama_aktor(actor)}."
    )
    if alasan:
        pesan += f" Alasan: {alasan}"
    NotifikasiKeuangan.objects.get_or_create(
        kunci=f"void-pos-{sale.pk}"[:120],
        defaults={
            "jenis": NotifikasiKeuangan.Jenis.VOID_TRANSAKSI,
            "judul": f"Void transaksi POS {sale.nomor}"[:200],
            "pesan": pesan[:2000],
            "tautan": "/kasir/riwayat-void",
            "data": {"pos_sale_id": sale.pk, "nomor": sale.nomor, "total": str(sale.total)},
        },
    )


def notifikasi_void_order(order, actor, alasan=""):
    """Dipanggil dari batalkan_order() SETELAH order.status_global = 'batal' disimpan."""
    pesan = (
        f"Pesanan {order.id} ({order.nama or '-'}) senilai {_rupiah(order.total_harga)} "
        f"dibatalkan oleh {_nama_aktor(actor)}."
    )
    if alasan:
        pesan += f" Alasan: {alasan}"
    NotifikasiKeuangan.objects.get_or_create(
        kunci=f"void-order-{order.pk}"[:120],
        defaults={
            "jenis": NotifikasiKeuangan.Jenis.VOID_TRANSAKSI,
            "judul": f"Pembatalan pesanan {order.id}"[:200],
            "pesan": pesan[:2000],
            "tautan": "/kasir/riwayat-void",
            "data": {"order_id": order.id, "total_harga": order.total_harga},
        },
    )
