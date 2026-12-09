import { useEffect, useState } from 'react';
import apiClient from '../../../api/apiClient';
import { fetchAllPages } from '../../../utils/paginatedApi';
import { notifyApiError, notifyError, notifySuccess } from '../../../utils/notify';
import { todayISO } from '../../../utils/date';
import { bolehKelompokUnit, cocokUnit } from '../../../utils/unitBisnis';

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
function normalizePosItem(it) {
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

function normalizeOrderItem(it) {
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
 * Semua state + logic data Riwayat Transaksi POS/Pesanan (PosHistory.jsx) --
 * diekstrak 2026-12-09 supaya PosHistory.jsx tidak melebihi hard limit 1000
 * baris (sebelumnya 1514 baris, lihat AGENTS.md). Murni pemindahan logic,
 * tidak ada perubahan perilaku.
 */
export default function usePosHistory(user) {
  const isKasir = user?.role?.toLowerCase() === 'kasir';
  const [sales, setSales] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  // Riwayat dipisah per unit bisnis (2026-10-14): kasir hanya menerima transaksi unitnya
  // dari server; owner/manager/admin bisa memilih unit lewat tombol di bawah.
  const [unitFilter, setUnitFilter] = useState('');
  const kelompokUnit = bolehKelompokUnit(user?.role);
  const [paymentFilter, setPaymentFilter] = useState('ALL');
  const [showPaymentFilterModal, setShowPaymentFilterModal] = useState(false);
  const [selectedSale, setSelectedSale] = useState(null);
  const [showActionDropdown, setShowActionDropdown] = useState(false);
  const [voiding, setVoiding] = useState(false);
  const [showSpkModal, setShowSpkModal] = useState(false);
  // Pelunasan dari riwayat (2026-11-03): pesanan yang masih ada sisa tagihan bisa dilunasi tanpa pindah halaman.
  const [orderDilunasi, setOrderDilunasi] = useState(null);
  const [sendingEmail, setSendingEmail] = useState(false);
  const [sendingWa, setSendingWa] = useState(false);
  const [showVoidModal, setShowVoidModal] = useState(false);
  const [showVoidOtpModal, setShowVoidOtpModal] = useState(false);
  const [showEmailModal, setShowEmailModal] = useState(false);
  const [emailInput, setEmailInput] = useState('');
  const [showWaModal, setShowWaModal] = useState(false);
  const [waInput, setWaInput] = useState('');
  const [showLogsModal, setShowLogsModal] = useState(false);
  const [showReturModal, setShowReturModal] = useState(false);
  const [returCatatan, setReturCatatan] = useState('');
  const [returNominal, setReturNominal] = useState('');
  const [returTanggal, setReturTanggal] = useState('');
  const [returLangsungKonfirmasi, setReturLangsungKonfirmasi] = useState(false);
  const [processingRetur, setProcessingRetur] = useState(false);
  // Konfirmasi retur (2026-09-18) butuh OTP owner kalau aktornya bukan
  // owner/manager/admin -- lihat api/services/order_return_otp.py &
  // ReturOrderOtpModal.jsx. Mengajukan status Tunda TETAP bebas tanpa OTP.
  const [showReturOtpModal, setShowReturOtpModal] = useState(false);
  const [pendingReturId, setPendingReturId] = useState(null);
  const ROLE_BYPASS_RETUR_OTP = ['owner', 'manager', 'admin'];
  const isReturOtpBypass = ROLE_BYPASS_RETUR_OTP.includes(user?.role);

  // Reorder akibat human error eksekusi staff (2026-09-24, bukan salah
  // sistem/pelanggan) -- reuse checkout-pos NORMAL (SpkPublishModal yang
  // sudah ada), harga item 50% via is_custom_priced, ditautkan reorder_dari.
  const [showReorderModal, setShowReorderModal] = useState(false);
  const [reorderCatatan, setReorderCatatan] = useState('');
  const [showReorderSpkModal, setShowReorderSpkModal] = useState(false);
  const [reordering, setReordering] = useState(false);
  // 50% pesanan pengganti ditanggung staff yang salah (2026-09-28): dibayar
  // tunai di kasir atau dipotong gaji; notanya tidak dikirim ke pelanggan.
  const [reorderStaffId, setReorderStaffId] = useState('');
  const [reorderMetode, setReorderMetode] = useState('tunai');
  const [daftarStaff, setDaftarStaff] = useState([]);

  // Volume transaksi advertising bisa ~100/hari -- filter tanggal (default
  // hari ini) supaya jumlah baris yang ditarik dari server tetap terbatas
  // (kelas masalah sama dengan fetch-all katalog produk yang diperbaiki
  // sebelumnya), plus paginasi di sisi render supaya daftar tidak makin
  // berat seiring waktu. "Cari Semua" mengabaikan rentang tanggal.
  // Riwayat menggabungkan 2 sumber (/pos/sales/ & /orders/) jadi satu daftar
  // -- paginasi gabungan lintas-sumber di server tidak sepele, jadi di sini
  // paginasinya di sisi render atas hasil yang SUDAH dibatasi tanggal
  // (bukan lagi seluruh riwayat sepanjang masa seperti sebelumnya).
  // todayISO() (utils/date.js) -- BUKAN toISOString().slice(0,10): itu
  // tanggal UTC, jadi dini hari WIB (00:00-07:00) salah jatuh ke "kemarin"
  // (bug ditemukan user 2026-09-07, kasus serupa di Kanban Personal).
  const [dateFrom, setDateFrom] = useState(todayISO());
  const [dateTo, setDateTo] = useState(todayISO());
  const [cariSemua, setCariSemua] = useState(false);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);

  const fetchSales = async () => {
    setLoading(true);
    try {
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

      const formatted = [...posFormatted, ...orderFormatted].sort(
        (a, b) => new Date(b.created_at) - new Date(a.created_at),
      );
      setSales(formatted);
      setSelectedSale((prev) => formatted.find((s) => s.tipe === prev?.tipe && s.id === prev?.id) || formatted[0] || null);
      return formatted;
    } catch (err) {
      setSales([]);
      setSelectedSale(null);
      notifyApiError(err, 'Gagal memuat riwayat transaksi.');
      return [];
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSales();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dateFrom, dateTo, cariSemua]);

  useEffect(() => {
    setPage(1);
  }, [searchTerm, paymentFilter, dateFrom, dateTo, cariSemua, unitFilter]);

  const handleKirimResiWaSubmit = async (e) => {
    e.preventDefault();
    if (!selectedSale) return;
    let phone = (waInput || '').replace(/[^0-9]/g, '');
    if (phone.length < 8 || phone.length > 15) {
      notifyApiError(null, 'Nomor WhatsApp tidak valid. Gunakan 8–15 digit.');
      return;
    }
    if (phone.startsWith('0')) phone = `62${phone.slice(1)}`;
    else if (!phone.startsWith('62')) phone = `62${phone}`;

    let msg = `*Resi ${selectedSale.nomor}*\n\n`;
    (selectedSale.items || []).forEach((it) => {
      msg += `• ${it.nama_snapshot || it.nama} x${it.qty} = Rp ${Number(it.subtotal || 0).toLocaleString('id-ID')}\n`;
    });
    msg += `\nTotal: Rp ${Number(selectedSale.total).toLocaleString('id-ID')}\nMetode Bayar: ${selectedSale.metode_bayar}\n\nTerima kasih telah berbelanja!`;

    setSendingWa(true);
    try {
      await apiClient.post('/whatsapp/send/', { number: phone, text: msg });
      notifySuccess('Resi terkirim', `Resi ${selectedSale.nomor} dikirim ke WhatsApp ${phone}.`);
      setShowWaModal(false);
    } catch (err) {
      notifyApiError(err, 'Gagal mengirim resi via WhatsApp.');
    } finally {
      setSendingWa(false);
    }
  };

  const handleEmailResiSubmit = async (e) => {
    e.preventDefault();
    if (!selectedSale || !emailInput || !emailInput.trim()) return;
    setSendingEmail(true);
    try {
      const res = await apiClient.post(`/pos/sales/${selectedSale.id}/email-resi/`, { email: emailInput.trim() });
      notifySuccess('Berhasil', res.data?.message || `Resi dikirim ke ${emailInput.trim()}.`);
      setShowEmailModal(false);
    } catch (err) {
      notifyApiError(err, 'Gagal mengirim resi via email.');
    } finally {
      setSendingEmail(false);
    }
  };

  const handleConfirmVoid = async (alasan, opsi = {}) => {
    if (!selectedSale) return;
    setVoiding(true);
    try {
      if (selectedSale.tipe === 'order') {
        await apiClient.post(`/orders/${selectedSale.id}/batalkan/`, { alasan });
        notifySuccess('Berhasil', `Pesanan ${selectedSale.nomor} berhasil dibatalkan.`);
      } else {
        await apiClient.post(`/pos/sales/${selectedSale.id}/void/`, { alasan, bahan_terpakai: !!opsi.bahan_terpakai });
        notifySuccess('Berhasil', `Transaksi ${selectedSale.nomor} berhasil di-void / refund.`);
      }
      fetchSales();
    } catch (err) {
      notifyApiError(err, selectedSale.tipe === 'order' ? 'Gagal membatalkan pesanan.' : 'Gagal memproses Refund/Void.');
    } finally {
      setVoiding(false);
    }
  };

  const openReturModal = () => {
    if (!selectedSale) return;
    setReturCatatan('');
    setReturNominal(String(Math.round(selectedSale.total || 0)));
    setReturTanggal(new Date().toISOString().slice(0, 10));
    setReturLangsungKonfirmasi(false);
    setShowActionDropdown(false);
    setShowReturModal(true);
  };

  const openReorderModal = () => {
    if (!selectedSale) return;
    setReorderCatatan('');
    setReorderStaffId('');
    setReorderMetode('tunai');
    setShowActionDropdown(false);
    setShowReorderModal(true);
    if (daftarStaff.length === 0) {
      apiClient.get('/pos/sales/staff-list/')
        .then((res) => setDaftarStaff(Array.isArray(res.data) ? res.data : []))
        .catch(() => setDaftarStaff([]));
    }
  };

  const handleReorderCatatanSubmit = (e) => {
    e.preventDefault();
    if (!reorderCatatan.trim() || !reorderStaffId) return;
    setShowReorderModal(false);
    setShowReorderSpkModal(true);
  };

  // Item paket dilewati (harga paket dihitung ulang penuh dari master paket
  // di checkout-pos, tidak bisa dipotong 50% via is_custom_priced) -- known
  // gap, item produk katalog & item kustom (mayoritas order) tercakup penuh.
  const buildReorderItems = (items) => (items || [])
    .filter((it) => !it.paket)
    .map((it) => {
      const qty = Number(it.qty) || 1;
      const hargaSatuanAsli = Number(it.harga_jual || 0) / qty;
      return {
        product_id: it.product || null,
        variant_id: it.variant || null,
        qty,
        harga_satuan: Math.round(hargaSatuanAsli * 0.5),
        nama: it.nama || 'Item Reorder',
        is_custom_priced: true,
        panjang: it.panjang || 0,
        lebar: it.lebar || 0,
        harga_per_m2: it.harga_per_m2 || 0,
        catatan: it.keterangan_detail || '',
      };
    });

  const handleReorderTerbitkan = async (spkPayload) => {
    if (!selectedSale || reordering) return;
    const items = buildReorderItems(selectedSale.items);
    if (items.length === 0) {
      notifyError('Tidak ada item untuk di-reorder', 'Semua item pada pesanan ini berupa paket, belum didukung untuk Reorder.');
      return;
    }
    setReordering(true);
    try {
      const jumlahBayar = items.reduce((acc, it) => acc + it.harga_satuan * it.qty, 0);
      const idempotencyKey = window.crypto?.randomUUID
        ? window.crypto.randomUUID()
        : `00000000-0000-4000-8000-${`${Date.now().toString(16)}${Math.random().toString(16).slice(2)}`.replace(/[^a-f0-9]/g, '').padEnd(12, '0').slice(-12)}`;
      await apiClient.post('/orders/checkout-pos/', {
        idempotency_key: idempotencyKey,
        // Baris Riwayat (tipe 'order') menyimpan nama di `pelanggan_name` dan
        // nomor WA di `pelanggan` -- tidak ada field `nama`/`nomor_wa`, jadi
        // dulu nomor WA terkirim kosong ("nomor WA tidak valid").
        nama: selectedSale.pelanggan_name,
        nomor_wa: selectedSale.pelanggan,
        items,
        jumlah_bayar: jumlahBayar,
        metode_pembayaran: 'tunai',
        dilayani_oleh_id: user?.id,
        jatuh_tempo: new Date().toISOString().slice(0, 10),
        spk: spkPayload,
        reorder_dari: selectedSale.id,
        catatan: `Reorder dari ${selectedSale.nomor || selectedSale.id} (human error eksekusi staff): ${reorderCatatan.trim()}`,
        penanggung_staff_id: Number(reorderStaffId),
        metode_tanggungan: reorderMetode,
      });
      const namaStaff = daftarStaff.find((st) => String(st.id) === String(reorderStaffId))?.nama || 'staff';
      notifySuccess(
        'Reorder berhasil',
        reorderMetode === 'tunai'
          ? `SPK diterbitkan. Tanggungan 50% dibayar tunai oleh ${namaStaff}. Nota tidak dikirim ke pelanggan.`
          : `SPK diterbitkan. Tanggungan 50% dicatat untuk potong gaji ${namaStaff} (Nota Human Error). Nota tidak dikirim ke pelanggan.`,
      );
      setShowReorderSpkModal(false);
      setReorderCatatan('');
      fetchSales();
    } catch (err) {
      notifyApiError(err, 'Gagal membuat reorder.');
      throw err;
    } finally {
      setReordering(false);
    }
  };

  const handleConfirmRetur = async (e) => {
    e.preventDefault();
    if (!selectedSale || processingRetur) return;
    setProcessingRetur(true);
    try {
      // Owner/manager/admin (bypass OTP, lihat api/services/order_return_
      // otp.py) boleh langsung minta 'Dikonfirmasi' dalam satu panggilan
      // seperti sebelumnya. Role lain (kasir) SELALU dibuat 'Tunda' dulu --
      // kalau minta langsung konfirmasi, lanjut ke alur OTP terpisah
      // (ReturOrderOtpModal) setelah retur-nya tercatat.
      const statusDiminta = returLangsungKonfirmasi ? 'Dikonfirmasi' : 'Tunda';
      const res = await apiClient.post(`/orders/${selectedSale.id}/retur/`, {
        catatan: returCatatan,
        tanggal_pengembalian: returTanggal,
        nominal_refund: Number(returNominal) || 0,
        status: isReturOtpBypass ? statusDiminta : 'Tunda',
      });

      // pengembalian_aktif = daftar_pengembalian.exclude(status='Batal').first(),
      // dan PengembalianOrder di-ordering '-dibuat_pada' (terbaru duluan) --
      // jadi ini selalu retur yang baru saja dibuat di atas, bukan yang lama.
      const returBaru = res.data?.pengembalian_aktif || res.data?.daftar_pengembalian?.[0];

      if (returLangsungKonfirmasi && !isReturOtpBypass && returBaru?.id) {
        // Kasir minta langsung konfirmasi -- retur sudah tercatat 'Tunda',
        // lanjut ke alur OTP untuk konfirmasinya.
        notifySuccess('Diajukan', `Retur ${selectedSale.nomor} tercatat (Tunda). Lanjutkan konfirmasi lewat persetujuan OTP owner.`);
        setShowReturModal(false);
        setPendingReturId(returBaru.id);
        setShowReturOtpModal(true);
        fetchSales();
        return;
      }

      notifySuccess(
        'Berhasil',
        returLangsungKonfirmasi && isReturOtpBypass
          ? `Retur ${selectedSale.nomor} dikonfirmasi — stok sudah otomatis ditambahkan kembali.`
          : `Pengembalian pesanan ${selectedSale.nomor} berhasil diajukan (status Tunda) — stok belum berubah sampai dikonfirmasi.`
      );
      setShowReturModal(false);
      fetchSales();
    } catch (err) {
      notifyApiError(err, 'Gagal mengajukan pengembalian pesanan.');
    } finally {
      setProcessingRetur(false);
    }
  };

  // Filter sales based on search term & payment method filter
  const filteredSales = sales.filter((item) => {
    const matchSearch =
      item.nomor.toLowerCase().includes(searchTerm.toLowerCase()) ||
      (item.pelanggan_name || '').toLowerCase().includes(searchTerm.toLowerCase()) ||
      (item.items_summary || '').toLowerCase().includes(searchTerm.toLowerCase());

    if (!matchSearch) return false;
    if (kelompokUnit && !cocokUnit(item.unit_bisnis, unitFilter)) return false;

    if (paymentFilter === 'ALL') return true;
    return item.metode_bayar.toUpperCase() === paymentFilter.toUpperCase();
  });

  const totalPages = Math.max(1, Math.ceil(filteredSales.length / pageSize));
  const pagedSales = filteredSales.slice((page - 1) * pageSize, page * pageSize);

  return {
    isKasir,
    sales, loading, fetchSales,
    searchTerm, setSearchTerm,
    unitFilter, setUnitFilter, kelompokUnit,
    paymentFilter, setPaymentFilter,
    showPaymentFilterModal, setShowPaymentFilterModal,
    selectedSale, setSelectedSale,
    showActionDropdown, setShowActionDropdown,
    voiding,
    showSpkModal, setShowSpkModal,
    orderDilunasi, setOrderDilunasi,
    sendingEmail, sendingWa,
    showVoidModal, setShowVoidModal,
    showVoidOtpModal, setShowVoidOtpModal,
    showEmailModal, setShowEmailModal, emailInput, setEmailInput,
    showWaModal, setShowWaModal, waInput, setWaInput,
    showLogsModal, setShowLogsModal,
    showReturModal, setShowReturModal,
    returCatatan, setReturCatatan,
    returNominal, setReturNominal,
    returTanggal, setReturTanggal,
    returLangsungKonfirmasi, setReturLangsungKonfirmasi,
    processingRetur,
    showReturOtpModal, setShowReturOtpModal,
    pendingReturId, setPendingReturId,
    showReorderModal, setShowReorderModal,
    reorderCatatan, setReorderCatatan,
    showReorderSpkModal, setShowReorderSpkModal,
    reorderStaffId, setReorderStaffId,
    reorderMetode, setReorderMetode,
    daftarStaff,
    dateFrom, setDateFrom, dateTo, setDateTo, cariSemua, setCariSemua,
    page, setPage, pageSize, setPageSize,
    handleKirimResiWaSubmit, handleEmailResiSubmit, handleConfirmVoid,
    openReturModal, openReorderModal, handleReorderCatatanSubmit,
    handleReorderTerbitkan, handleConfirmRetur,
    filteredSales, totalPages, pagedSales,
  };
}
