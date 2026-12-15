"""Penempatan satu mutasi stok ke kolom rekap Pergerakan Stok.

Dipakai halaman Pergerakan Stok (ProductStockMovementViewSet.summary) dan
ekspor Excel-nya (ExportStockMovementView) supaya keduanya selalu sepakat:
  Awal + Masuk + Pengembalian - Penjualan - Keluar = Sisa

Sebelumnya hanya tipe masuk/produksi/keluar/penjualan/pengembalian yang
dihitung. Stok Opname dan Saldo Awal ikut mengubah stok (Awal & Sisa benar)
tetapi tidak masuk kolom mana pun, sehingga penambahan hasil opname tidak
tampak di rekap (laporan user 2026-12-15).
"""

KOLOM_MASUK = 'in'
KOLOM_KELUAR = 'out'
KOLOM_PENJUALAN = 'sales'
KOLOM_PENGEMBALIAN = 'returnStock'


def kolom_mutasi(mutasi):
    """Return (kolom, jumlah positif), atau None bila mutasi tidak mengubah stok."""
    tipe = mutasi.tipe
    if tipe in ('masuk', 'produksi', 'saldo_awal'):
        return KOLOM_MASUK, float(mutasi.qty)
    if tipe == 'keluar':
        return KOLOM_KELUAR, float(mutasi.qty)
    if tipe == 'penjualan':
        return KOLOM_PENJUALAN, float(mutasi.qty)
    if tipe == 'pengembalian':
        return KOLOM_PENGEMBALIAN, float(mutasi.qty)
    if tipe == 'opname':
        # Opname menyimpan qty positif; arahnya dilihat dari selisih stok.
        selisih = float(mutasi.stok_akhir) - float(mutasi.stok_awal)
        if selisih > 0:
            return KOLOM_MASUK, selisih
        if selisih < 0:
            return KOLOM_KELUAR, -selisih
    return None


def jumlahkan_mutasi(daftar_mutasi):
    """Jumlah per kolom untuk daftar mutasi dalam satu periode."""
    total = {KOLOM_MASUK: 0.0, KOLOM_KELUAR: 0.0, KOLOM_PENJUALAN: 0.0, KOLOM_PENGEMBALIAN: 0.0}
    for mutasi in daftar_mutasi:
        hasil = kolom_mutasi(mutasi)
        if hasil:
            total[hasil[0]] += hasil[1]
    return total
