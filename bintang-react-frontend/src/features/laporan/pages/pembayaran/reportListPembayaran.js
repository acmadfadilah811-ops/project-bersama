/**
 * Konfigurasi daftar laporan untuk tab "Laporan Pembayaran".
 * Bentuk sama dengan reportList.js (Produk). Sebagian kolom masih placeholder —
 * akan disesuaikan per screenshot Olsera.
 */

// Toolbar default: tanggal + PDF + EXCEL.
const TB = { paket: false, cari: false };

export const PEMBAYARAN_REPORTS = [
  {
    id: 'ringkasan-metode',
    dataSource: 'ringkasan-metode',
    label: 'Ringkasan Metode Pembayaran',
    toolbar: TB,
    summary: {
      title: 'Ringkasan',
      columns: [
        { key: 'mata_uang', label: 'Mata Uang' },
        { key: 'jumlah', label: 'Jumlah', align: 'right' },
      ],
    },
    columns: [
      { key: 'cara_pembayaran', label: 'Cara Pembayaran' },
      { key: 'akun_bank', label: 'Akun Bank' },
      { key: 'jumlah', label: 'Jumlah', align: 'right' },
    ],
  },
  {
    id: 'pembayaran-sudah-lunas',
    dataSource: 'pembayaran-sudah-lunas',
    label: 'Pembayaran yang sudah lunas',
    toolbar: TB,
    summary: {
      title: 'Ringkasan',
      columns: [
        { key: 'mata_uang', label: 'Mata Uang' },
        { key: 'total_penjualan', label: 'Total Penjualan', align: 'right' },
        { key: 'total_pembayaran', label: 'Total Pembayaran', align: 'right' },
      ],
    },
    columns: [
      { key: 'no_pesanan', label: 'No. Pesanan' },
      { key: 'tanggal_pembayaran', label: 'Tanggal Pembayaran' },
      { key: 'pelanggan', label: 'Pelanggan' },
      { key: 'cara_pembayaran', label: 'Cara Pembayaran' },
      { key: 'sumber_pesanan', label: 'Sumber Pesanan' },
      { key: 'total_pembayaran', label: 'Total Pembayaran', align: 'right' },
    ],
  },
  {
    id: 'pembayaran-belum-lunas',
    dataSource: 'pembayaran-belum-lunas',
    label: 'Pembayaran yang belum lunas',
    dateMode: 'none',
    tampilan: 'kelompok', // per pelanggan: Ringkasan + tabel pesanan (LaporanKelompok.jsx)
    toolbar: { paket: false, cari: true, cariPlaceholder: 'Cari No. Pesanan / Nama Pelanggan' },
    summary: {
      title: 'Ringkasan',
      columns: [
        { key: 'mata_uang', label: 'Mata Uang' },
        { key: 'jumlah', label: 'Total Sisa Tagihan', align: 'right' },
      ],
    },
    columns: [
      { key: 'no_pesanan', label: 'No. Pesanan' },
      { key: 'tanggal', label: 'Tanggal' },
      { key: 'pelanggan', label: 'Pelanggan' },
      { key: 'cara_pembayaran', label: 'Cara Pembayaran' },
      { key: 'total_penjualan', label: 'Total Penjualan', align: 'right' },
      { key: 'telah_dibayar', label: 'Telah Dibayar', align: 'right' },
      { key: 'sisa', label: 'Sisa Tagihan', align: 'right' },
    ],
  },
  {
    id: 'penjualan-pembayaran-pelanggan',
    dataSource: 'penjualan-pembayaran-pelanggan',
    label: 'Penjualan berdasarkan Pembayaran Pelanggan',
    toolbar: TB,
    summary: {
      title: 'Ringkasan',
      columns: [
        { key: 'mata_uang', label: 'Mata Uang' },
        { key: 'total_penjualan', label: 'Total Penjualan', align: 'right' },
        { key: 'biaya_pengiriman', label: 'Biaya Pengiriman', align: 'right' },
        { key: 'total_minus_pengiriman', label: 'Total Penjualan - Biaya Pengiriman', align: 'right' },
      ],
    },
    columns: [
      { key: 'sumber_penjualan', label: 'Sumber Penjualan' },
      { key: 'tipe_pelanggan', label: 'Tipe Pelanggan' },
      { key: 'pelanggan', label: 'Pelanggan' },
      { key: 'total_penjualan', label: 'Total Penjualan', align: 'right' },
      { key: 'biaya_pengiriman', label: 'Biaya Pengiriman', align: 'right' },
      { key: 'total_minus_pengiriman', label: 'Total Penjualan - Biaya Pengiriman', align: 'right' },
    ],
  },
  {
    id: 'piutang-tipe-pelanggan',
    dataSource: 'piutang-tipe-pelanggan',
    label: 'Piutang berdasarkan tipe pelanggan',
    notice: { text: 'Data yang ditampilkan hanya order yang sudah dikonfirmasi (sudah ada pembayaran atau SPK terbit) — pesanan yang masih menunggu review manager tanpa pembayaran/SPK tidak dihitung sebagai piutang.' },
    toolbar: { paket: false, cari: false, sync: 'Resi Gabungan' },
    summary: {
      title: 'Ringkasan',
      columns: [
        { key: 'jumlah_pesanan', label: 'Jumlah Pesanan', align: 'right' },
        { key: 'total_piutang', label: 'Total Sisa Tagihan', align: 'right' },
      ],
    },
    columns: [
      { key: 'tipe_pelanggan', label: 'Tipe Pelanggan' },
      { key: 'jumlah_pesanan', label: 'Jumlah Pesanan', align: 'right' },
      { key: 'total_piutang', label: 'Total Sisa Tagihan', align: 'right' },
    ],
    bottomBar: { label: 'Pilih Pesanan', button: 'Gabung Resi' },
  },
  {
    id: 'penjualan-hutang-jatuh-tempo',
    dataSource: 'penjualan-hutang-jatuh-tempo',
    label: 'Penjualan hutang yang jatuh tempo',
    notice: { text: 'Data yang ditampilkan hanya order yang sudah dikonfirmasi (sudah ada pembayaran atau SPK terbit) — pesanan yang masih menunggu review manager tanpa pembayaran/SPK tidak dihitung sebagai hutang jatuh tempo.' },
    toolbar: TB,
    summary: {
      title: 'Ringkasan',
      columns: [
        { key: 'total_penjualan', label: 'Total Penjualan', align: 'right' },
        { key: 'telah_dibayar', label: 'Telah Dibayar', align: 'right' },
        { key: 'sisa_tagihan', label: 'Sisa Tagihan', align: 'right' },
      ],
    },
    columns: [
      { key: 'no_pesanan', label: 'No. Pesanan' },
      { key: 'pelanggan', label: 'Pelanggan' },
      { key: 'tanggal_jatuh_tempo', label: 'Tanggal Jatuh Tempo' },
      { key: 'total_penjualan', label: 'Total Penjualan', align: 'right' },
      { key: 'telah_dibayar', label: 'Telah Dibayar', align: 'right' },
      { key: 'sisa_tagihan', label: 'Sisa Tagihan', align: 'right' },
    ],
  },
];

export default PEMBAYARAN_REPORTS;
