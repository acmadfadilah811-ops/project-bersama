import { fetchAllPages } from '../../../utils/paginatedApi';

/**
 * Gabungkan transaksi POS (`/pos/sales/`) dan Pesanan (`/orders/`) jadi satu
 * daftar seragam -- diekstrak 2026-12-19 dari usePosHistory.js (kasir) supaya
 * logikanya bisa dipakai juga oleh tampilan read-only SPV Finance
 * (TransaksiPenjualanPos.jsx, menu "Transaksi & Pembayaran") tanpa duplikasi.
 * Murni pemindahan logic, tidak ada perubahan perilaku pada usePosHistory.
 */

export const ORDER_STATUS_LABEL = {
  draft: 'DRAFT',
  quotation: 'PENAWARAN',
  review: 'REVIEW',
  desain: 'PROSES DESAIN',
  proses: 'PROSES PRODUKSI',
  ready: 'SIAP DIAMBIL',
  selesai: 'SELESAI',
  batal: 'DIBATALKAN',
};

export const ORDER_SUMBER_LABEL = {
  wa: 'Order via WA',
  pos: 'Order via Kasir (DP)',
  manual: 'Order Manual',
};

// Satu bentuk item yang sama dipakai baik untuk baris POSSaleItem maupun
// OrderItem, supaya render di bawah tidak perlu tahu asalnya — dan tidak lagi
// salah baca nama field (penyebab NaN sebelumnya: kode lama pakai `harga`/
// `jumlah`/`harga_total` yang memang tidak pernah ada di kedua model ini).
export function normalizePosItem(it) {
  const qty = Number(it.qty) || 0;
  const jumlah = Number(it.subtotal || 0);
  const namaSatuan = Number(it.harga_snapshot || 0);
  const nama = it.nama_snapshot || it.nama || 'Item';
  return {
    // Bentuk baru dipakai render tabel di layar ini.
    nama, qty, harga_satuan: namaSatuan, jumlah,
    // Alias nama field lama — ReceiptPrint.jsx (Cetak Resi) baca field ini
    // langsung, jangan diubah supaya cetak resi POS tidak ikut rusak.
    nama_snapshot: nama, harga_snapshot: namaSatuan, subtotal: jumlah,
    uom_kode: it.uom_kode,
    // Pembulatan per item (Pengaturan POS): selisih baris ini; 0 pada mode per nota.
    pembulatan: Number(it.pembulatan || 0),
  };
}

export function normalizeOrderItem(it) {
  const qty = Number(it.qty) || 0;
  const jumlah = Number(it.harga_jual || 0); // harga_jual di OrderItem = total baris, bukan per-satuan
  const hargaSatuan = qty > 0 ? jumlah / qty : jumlah;
  const nama = it.jenis_produk || it.product_nama || 'Item';
  return {
    nama, qty, harga_satuan: hargaSatuan, jumlah,
    // Alias supaya Cetak Resi (ReceiptPrint.jsx) tetap bisa dipakai untuk Pesanan juga.
    nama_snapshot: nama, harga_snapshot: hargaSatuan, subtotal: jumlah,
    // Field mentah untuk Reorder (buildReorderItems) -- item di sini SUDAH
    // dinormalisasi (bukan payload OrderItemSerializer asli), jadi field
    // product/variant/paket/dll HARUS diteruskan manual di sini, tidak
    // otomatis ikut seperti object aslinya.
    product: it.product ?? null,
    variant: it.variant ?? null,
    paket: it.paket ?? null,
    panjang: it.panjang || 0,
    lebar: it.lebar || 0,
    harga_per_m2: it.harga_per_m2 || 0,
    keterangan_detail: it.keterangan_detail || '',
    harga_jual: jumlah,
  };
}

/**
 * Ambil & gabungkan riwayat transaksi POS dan Pesanan jadi satu daftar
 * seragam, terurut terbaru dulu. `cariSemua` true = abaikan rentang tanggal
 * (hati-hati: bisa menarik seluruh riwayat sepanjang masa).
 */
export async function muatRiwayatGabungan({ dateFrom, dateTo, cariSemua } = {}) {
  const dateParams = cariSemua ? {} : { date_from: dateFrom, date_to: dateTo };
  const [posData, orderData] = await Promise.all([
    fetchAllPages('/pos/sales/', { params: dateParams }),
    fetchAllPages('/orders/', { params: dateParams }),
  ]);

  const posFormatted = posData.map((item) => {
    const items = (item.items || []).map(normalizePosItem);
    return {
      tipe: 'pos',
      id: item.id,
      nomor: item.nomor,
      created_at: item.created_at,
      date_str: new Date(item.created_at).toLocaleDateString('id-ID', {
        day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit'
      }),
      kasir_name: item.kasir_name || '-',
      unit_bisnis: item.unit_bisnis ?? null,
      unit_nama: item.unit_bisnis_nama || '',
      pelanggan_name: item.pelanggan_name || '',
      pelanggan: item.pelanggan || null, // PK Contact = nomor_wa, dipakai utk Kirim Resi WA
      metode_bayar: (item.metode_bayar || 'CASH').toUpperCase(),
      status: (item.status || '').toUpperCase(),
      is_void: (item.status || '').toUpperCase() === 'VOID',
      diambil_pada: item.diambil_pada || null,
      total: Number(item.total || 0),
      dp_dibayar: 0,
      sisa_tagihan: 0,
      items_summary: items.map((i) => `${i.qty}x ${i.nama}`).join(', '),
      items,
      // Field mentah untuk ReceiptPrint (Cetak Resi) — sama seperti yang
      // dikembalikan POSSaleSerializer, tidak diringkas ulang di sini.
      subtotal: item.subtotal,
      diskon: item.diskon,
      pajak: item.pajak,
      pembulatan: item.pembulatan,
      dibayar: item.dibayar,
      kembalian: item.kembalian,
      catatan: item.catatan,
    };
  });

  const orderFormatted = orderData.map((order) => {
    const items = (order.items || []).map(normalizeOrderItem);
    const sisaTagihan = Number(order.sisa_tagihan || 0);
    const dpDibayar = Number(order.dp_dibayar || 0);
    const isBatal = order.status_global === 'batal';
    return {
      tipe: 'order',
      id: order.id,
      nomor: order.id,
      created_at: order.waktu,
      date_str: new Date(order.waktu).toLocaleDateString('id-ID', {
        day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit'
      }),
      kasir_name: order.dilayani_oleh_nama || '-',
      unit_bisnis: order.unit_bisnis ?? null,
      unit_nama: order.unit_bisnis_nama || '',
      pelanggan_name: order.nama || '',
      pelanggan: order.nomor_wa || null,
      metode_bayar: (order.metode_pembayaran || '-').toUpperCase(),
      status: isBatal ? 'VOID' : (ORDER_STATUS_LABEL[order.status_global] || order.status_global || '').toUpperCase(),
      status_global: order.status_global,
      sumber: order.sumber || 'manual',
      // Order kasir yang lunas tidak diberi label "(DP)" (2026-10-14).
      sumber_label: order.sumber === 'pos' && sisaTagihan <= 0
        ? 'Order via Kasir'
        : ORDER_SUMBER_LABEL[order.sumber] || 'Order Manual',
      is_void: isBatal,
      total: Number(order.total_harga || 0),
      dp_dibayar: dpDibayar,
      sisa_tagihan: sisaTagihan,
      // Keterangan pembayaran khusus Pesanan (DP/lunas) — POS selalu lunas
      // di muka jadi tidak perlu keterangan ini.
      keterangan_bayar: isBatal
        ? ''
        : sisaTagihan > 0
          ? (dpDibayar > 0
              ? `Baru bayar DP Rp ${dpDibayar.toLocaleString('id-ID')} — Sisa tagihan Rp ${sisaTagihan.toLocaleString('id-ID')}`
              : `Belum dibayar — Sisa tagihan Rp ${sisaTagihan.toLocaleString('id-ID')}`)
          : 'Lunas',
      items_summary: items.map((i) => `${i.qty}x ${i.nama}`).join(', '),
      items,
      subtotal: order.total_harga,
      diskon: order.diskon_kupon + order.diskon_otomatis,
      pajak: 0,
      dibayar: dpDibayar,
      kembalian: 0,
      catatan: order.catatan_pelanggan,
      raw: order, // data pesanan asli, dipakai PelunasanModal
    };
  });

  return [...posFormatted, ...orderFormatted].sort(
    (a, b) => new Date(b.created_at) - new Date(a.created_at),
  );
}
