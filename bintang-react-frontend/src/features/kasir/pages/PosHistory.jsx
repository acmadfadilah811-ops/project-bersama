import { useEffect } from 'react';
import { useLocation } from 'react-router-dom';
import { Cloud, Search, Filter, MoreVertical, Banknote, Clock, User, DollarSign, Printer, Mail, Smartphone, Factory, XCircle, Eye, Calendar, Globe2, RotateCcw } from 'lucide-react';
import apiClient from '../../../api/apiClient';
import { notifyError, notifySuccess } from '../../../utils/notify';
import { useAuth } from '../../../context/AuthContext';
import PosHeaderBar from '../components/PosHeaderBar';
import useMetodePembayaran from '../hooks/useMetodePembayaran';
import usePosHistory from '../hooks/usePosHistory';
import SpkPublishModal from '../components/SpkPublishModal';
import ReceiptPrint from '../components/ReceiptPrint';
import VoidOrderModal from '../components/VoidOrderModal';
import PelunasanModal from '../components/PelunasanModal';
import VoidOrderOtpModal from '../components/VoidOrderOtpModal';
import ReturOrderOtpModal from '../components/ReturOrderOtpModal';
import PaymentFilterModal from '../components/PaymentFilterModal';
import PosReturModal from '../components/PosReturModal';
import PosReorderModal from '../components/PosReorderModal';
import EmailResiModal from '../components/EmailResiModal';
import WaResiModal from '../components/WaResiModal';
import TransaksiLogsModal from '../components/TransaksiLogsModal';
import { getPrintErrorMessage, printReceipt } from '../../printing/services/printService';
import UnitBisnisFilter from '../../../components/UnitBisnisFilter';
import { hitungPerUnit } from '../../../utils/unitBisnis';

export default function PosHistory({ onToggleSidebar }) {
  const { businessSettings, user } = useAuth();
  const location = useLocation();
  const metodeMaster = useMetodePembayaran(true);
  const h = usePosHistory(user);

  // Klik-tembus dari Riwayat Transaksi pelanggan (CustomerDetailPage.jsx,
  // sumber 'POS') -- buka langsung nota POS yang dimaksud via `nomor`.
  // Dipaksa "Cari Semua" karena nota bisa dari tanggal berapa pun, bukan
  // cuma rentang tanggal default (hari ini) yang biasanya dipakai Riwayat.
  useEffect(() => {
    if (location.state?.openSaleNomor) {
      h.setCariSemua(true);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [location.state]);

  useEffect(() => {
    const nomor = location.state?.openSaleNomor;
    if (!nomor || h.loading) return;
    const found = h.sales.find((s) => s.tipe === 'pos' && String(s.nomor) === String(nomor));
    if (found) h.setSelectedSale(found);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [location.state, h.loading, h.sales]);

  // Opsi filter = metode pembayaran master Finance (cadangan: CASH bila gagal dimuat).
  const paymentOptions = [
    { id: 'ALL', label: 'Semua Tipe Pembayaran' },
    ...(metodeMaster && metodeMaster.length > 0
      ? metodeMaster.map((m) => ({ id: m.nama, label: m.nama }))
      : [{ id: 'CASH', label: 'CASH' }]),
  ];

  return (
    <div className="flex-1 flex flex-col h-full bg-[#EAEAEA] overflow-hidden select-none">
      {/* Top Header Bar SS 1 with Setrip 3 */}
      <PosHeaderBar
        onToggleSidebar={onToggleSidebar}
      />

      {h.kelompokUnit && (
        <div className="bg-white border-b border-slate-200 px-4 py-1.5 shrink-0">
          <UnitBisnisFilter
            value={h.unitFilter}
            onChange={h.setUnitFilter}
            jumlah={hitungPerUnit(h.sales, (s) => s.unit_bisnis)}
          />
        </div>
      )}

      {/* Sub-Header Blue Bar SS 1, 2, 3 */}
      <div className="bg-[#0088FF] px-4 py-2 text-white flex items-center justify-between shadow-sm shrink-0 gap-4 text-xs font-semibold border-t border-white/10">
        {/* Left Section: Cloud Online, Search Bar, Payment Filter Button */}
        <div className="flex items-center gap-4 flex-1">
          <div className="flex items-center gap-1.5 shrink-0 font-bold">
            <Cloud size={16} />
            <span>Online</span>
          </div>

          {/* Search Input */}
          <div className="relative w-64">
            <Search size={14} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              placeholder="Cari"
              value={h.searchTerm}
              onChange={(e) => h.setSearchTerm(e.target.value)}
              className="w-full bg-white text-slate-800 pl-8 pr-3 py-1 rounded text-xs focus:outline-none placeholder:text-slate-400 font-semibold"
            />
          </div>

          {/* Payment Method Filter Button */}
          <button
            type="button"
            onClick={() => h.setShowPaymentFilterModal(true)}
            className="flex items-center gap-2 hover:bg-white/10 px-3 py-1 rounded cursor-pointer transition-all shrink-0"
          >
            <span>{h.paymentFilter === 'ALL' ? 'Semua Tipe Pembayaran' : h.paymentFilter}</span>
            <Filter size={15} />
          </button>
        </div>

        {/* Right Section: Filter Tanggal, Cari Semua & Header Vertical Dots */}
        <div className="flex items-center gap-2 shrink-0">
          <div className={`flex items-center gap-1 bg-white/10 rounded px-2 py-1 ${h.cariSemua ? 'opacity-40 pointer-events-none' : ''}`}>
            <Calendar size={13} />
            <input
              type="date"
              value={h.dateFrom}
              onChange={(e) => h.setDateFrom(e.target.value)}
              className="bg-transparent text-white text-[11px] font-bold outline-none [color-scheme:dark]"
            />
            <span className="text-white/50 text-[10px]">–</span>
            <input
              type="date"
              value={h.dateTo}
              onChange={(e) => h.setDateTo(e.target.value)}
              className="bg-transparent text-white text-[11px] font-bold outline-none [color-scheme:dark]"
            />
          </div>
          <button
            type="button"
            onClick={() => h.setCariSemua((v) => !v)}
            title="Cari semua tanggal (abaikan filter tanggal)"
            className={`flex items-center gap-1 px-2 py-1 rounded text-[10px] font-black uppercase tracking-wide cursor-pointer transition-all ${
              h.cariSemua ? 'bg-white text-[#0088FF]' : 'bg-white/10 hover:bg-white/20'
            }`}
          >
            <Globe2 size={12} /> Semua
          </button>
          <button type="button" className="hover:bg-white/10 p-1 rounded cursor-pointer">
            <MoreVertical size={16} />
          </button>
        </div>
      </div>

      {/* Main Split Content: Left List & Right Detail SS 1 */}
      <div className="flex-1 flex min-h-0 overflow-hidden">

        {/* LEFT COLUMN: Daftar Semua Riwayat Transaksi (~60% width) */}
        <div className="flex-[3] bg-white border-r border-slate-300 flex flex-col min-h-0">
        <div className="flex-1 overflow-y-auto divide-y divide-slate-100 min-h-0">
          {h.loading ? (
            <div className="p-8 text-center text-slate-400 text-xs font-semibold">Memuat riwayat transaksi...</div>
          ) : h.filteredSales.length === 0 ? (
            <div className="p-8 text-center text-slate-400 text-xs font-semibold">Tidak ada transaksi ditemukan</div>
          ) : (
            h.pagedSales.map((sale) => {
              const isSelected = h.selectedSale?.id === sale.id;

              return (
                <div
                  key={sale.id}
                  onClick={() => {
                    h.setSelectedSale(sale);
                    h.setShowActionDropdown(false);
                  }}
                  className={`p-3.5 flex items-center justify-between cursor-pointer transition-all ${
                    isSelected
                      ? 'bg-[#F0F7FF] border-l-4 border-[#0088FF]'
                      : 'hover:bg-slate-50 border-l-4 border-transparent'
                  }`}
                >
                  <div className="flex items-start gap-3 min-w-0 flex-1">
                    {/* Banknote Green Icon */}
                    <div className="w-10 h-10 rounded-lg bg-white border border-emerald-400 flex items-center justify-center text-emerald-600 shadow-sm shrink-0 mt-0.5">
                      <Banknote size={24} />
                    </div>

                    <div className="min-w-0 flex-1">
                      <div className="font-extrabold text-slate-900 text-xs tracking-tight flex items-center gap-1.5 flex-wrap">
                        <span>{sale.nomor}</span>
                        {h.kelompokUnit && (
                          <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-slate-100 text-slate-600">
                            {sale.unit_nama || 'Belum ditandai'}
                          </span>
                        )}
                        {sale.tipe === 'order' && (
                          <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-indigo-100 text-indigo-700">
                            {sale.sumber_label}
                          </span>
                        )}
                      </div>
                      <div className="text-xs text-slate-700 font-semibold truncate mt-0.5">
                        {sale.items_summary}
                      </div>
                      <div className="text-xs font-black text-slate-900 mt-0.5">
                        {Math.round(sale.total).toLocaleString('id-ID')} - {sale.metode_bayar}
                        {sale.pelanggan_name && (
                          <span className="font-bold text-slate-800 ml-1">({sale.pelanggan_name})</span>
                        )}
                      </div>
                      {sale.tipe === 'order' && sale.keterangan_bayar && (
                        <div className={`text-[11px] font-bold mt-0.5 ${
                          sale.sisa_tagihan > 0 ? 'text-amber-700' : 'text-emerald-700'
                        }`}>
                          {sale.keterangan_bayar}
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Date & Time (Top Right of Card) */}
                  <div className="text-[11px] font-extrabold text-slate-800 shrink-0 self-start mt-0.5 pl-2">
                    {sale.date_str}
                  </div>
                </div>
              );
            })
          )}
        </div>

          {!h.loading && h.filteredSales.length > 0 && (
            <div className="flex items-center justify-between gap-2 px-4 py-2.5 text-[10px] font-bold text-slate-500 bg-slate-50/60 shrink-0 border-t border-slate-200">
              <div className="flex items-center gap-1.5">
                <span>{h.filteredSales.length} transaksi</span>
                <select
                  value={h.pageSize}
                  onChange={(e) => { h.setPageSize(Number(e.target.value)); h.setPage(1); }}
                  className="bg-white border border-slate-200 rounded-lg px-1.5 py-1 outline-none cursor-pointer text-slate-700"
                >
                  <option value={10}>10</option>
                  <option value={20}>20</option>
                  <option value={50}>50</option>
                </select>
              </div>
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  disabled={h.page <= 1}
                  onClick={() => h.setPage((p) => Math.max(1, p - 1))}
                  className="bg-white border border-slate-200 hover:bg-slate-100 disabled:opacity-40 disabled:cursor-not-allowed rounded-lg px-2 py-1 cursor-pointer"
                >
                  &lt;
                </button>
                <span>{h.page}/{h.totalPages}</span>
                <button
                  type="button"
                  disabled={h.page >= h.totalPages}
                  onClick={() => h.setPage((p) => Math.min(h.totalPages, p + 1))}
                  className="bg-white border border-slate-200 hover:bg-slate-100 disabled:opacity-40 disabled:cursor-not-allowed rounded-lg px-2 py-1 cursor-pointer"
                >
                  &gt;
                </button>
              </div>
            </div>
          )}
        </div>

        {/* RIGHT COLUMN: Detail Per Transaksi (~40% width) SS 1 */}
        {h.selectedSale ? (
          <div className="flex-[2] bg-[#EAEAEA] flex flex-col min-h-0 overflow-hidden relative">

            {/* Metadata Info Header List SS 1 */}
            <div className="p-4 space-y-2 text-xs font-semibold text-slate-700 bg-[#EAEAEA] shrink-0 border-b border-slate-300">
              <div className="flex items-center gap-2 text-slate-700 font-bold flex-wrap">
                <Clock size={16} className="text-slate-600 shrink-0" />
                <span>{h.selectedSale.nomor}</span>
                {h.selectedSale.tipe === 'order' && (
                  <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-indigo-100 text-indigo-700">
                    {h.selectedSale.sumber_label}
                  </span>
                )}
              </div>
              <div className="flex items-center gap-2 text-slate-600">
                <Clock size={16} className="text-slate-600 shrink-0" />
                <span>{h.selectedSale.date_str}</span>
              </div>
              <div className="flex items-center gap-2 text-slate-700">
                <User size={16} className="text-slate-600 shrink-0" />
                <span>
                  {h.selectedSale.kasir_name}
                  {h.selectedSale.unit_nama ? ` · ${h.selectedSale.unit_nama}` : ''}
                </span>
              </div>
              <div className="flex items-center gap-2 text-slate-600">
                <User size={16} className="text-slate-600 shrink-0" />
                <span>{h.selectedSale.pelanggan_name || '-'}</span>
              </div>
              <div className="flex items-center gap-2 text-slate-800 font-bold">
                <DollarSign size={16} className="text-slate-700 shrink-0" />
                <span>{h.selectedSale.metode_bayar}</span>
              </div>
              {/* Status order (SELESAI/SIAP DIAMBIL/dll) dulu cuma nebeng teks
                  kecil di baris metode bayar -- gampang tertukar dengan status
                  bayar "Lunas" (dua hal berbeda: bayar lunas ≠ order status
                  SELESAI). Dibuat badge terpisah & mencolok supaya kasir bisa
                  langsung lihat kenapa menu Retur/Reorder muncul atau tidak
                  (keduanya HANYA untuk status_global 'selesai', 2026-09-24). */}
              {h.selectedSale.tipe === 'order' && (
                <div className="flex items-center gap-2">
                  <Factory size={16} className="text-slate-600 shrink-0" />
                  <span className={`px-2.5 py-1 rounded-full text-[11px] font-black tracking-wide ${
                    h.selectedSale.status_global === 'selesai'
                      ? 'bg-emerald-100 text-emerald-700'
                      : h.selectedSale.status_global === 'batal'
                        ? 'bg-rose-100 text-rose-700'
                        : 'bg-amber-100 text-amber-700'
                  }`}>
                    Status Order: {h.selectedSale.status}
                  </span>
                </div>
              )}
              {h.selectedSale.tipe === 'order' && h.selectedSale.keterangan_bayar && (
                <div className={`flex items-center gap-2 font-bold ${
                  h.selectedSale.sisa_tagihan > 0 ? 'text-amber-700' : 'text-emerald-700'
                }`}>
                  <Banknote size={16} className="shrink-0" />
                  <span>{h.selectedSale.keterangan_bayar}</span>
                </div>
              )}
              {h.selectedSale.tipe === 'order' && h.selectedSale.sisa_tagihan > 0 && !h.selectedSale.is_void
                && !['draft', 'quotation'].includes(h.selectedSale.status_global) && (
                <button
                  type="button"
                  onClick={() => h.setOrderDilunasi(h.selectedSale.raw)}
                  className="px-3 py-2 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-black rounded-lg flex items-center gap-1.5 cursor-pointer shadow-sm self-start"
                  title="Terima pelunasan walau pesanan belum selesai dikerjakan"
                >
                  <Banknote size={14} /> Terima Pelunasan
                </button>
              )}
            </div>

            {/* Items Table SS 1 */}
            <div className="flex-1 flex flex-col min-h-0 bg-[#EAEAEA] overflow-hidden">
              {/* Table Header: Dark Grey SS 1 */}
              <div className="bg-[#555555] text-white text-xs font-bold px-4 py-2 flex justify-between items-center shrink-0">
                <span className="w-1/2">Item</span>
                <span className="w-1/4 text-center">Qty</span>
                <span className="w-1/4 text-right">Jumlah</span>
              </div>

              {/* Table Items Body */}
              <div className="flex-1 overflow-y-auto p-4 space-y-3 bg-[#EAEAEA]">
                {h.selectedSale.items && h.selectedSale.items.length > 0 ? (
                  h.selectedSale.items.map((it, idx) => (
                    <div key={idx} className="flex justify-between items-center text-xs font-semibold text-slate-800">
                      <span className="w-1/2 font-bold truncate">{it.nama}</span>
                      <span className="w-1/4 text-center text-slate-600 font-bold">
                        {it.qty} x {Math.round(it.harga_satuan).toLocaleString('id-ID')}
                      </span>
                      <span className="w-1/4 text-right font-bold text-slate-900">
                        {Math.round(it.jumlah).toLocaleString('id-ID')}
                      </span>
                    </div>
                  ))
                ) : (
                  <div className="p-3 text-center text-slate-400 text-xs font-semibold">Tidak ada item.</div>
                )}
              </div>

              {/* Item Count Summary Row SS 1 */}
              <div className="px-4 py-2.5 bg-[#EAEAEA] text-xs font-semibold text-slate-700 shrink-0 border-t border-slate-300">
                Jumlah Item: {h.selectedSale.items ? h.selectedSale.items.reduce((acc, i) => acc + (Number(i.qty) || 0), 0) : 0}
              </div>
            </div>

            {/* Bottom Total Blue Bar & Three Dots Button SS 1 & SS 2 */}
            <div className="bg-[#EAEAEA] border-t border-slate-300 flex items-center justify-between shrink-0 relative">
              <div className="flex-1 py-3 text-center text-[#0088FF] font-black text-xl">
                Rp {Math.round(h.selectedSale.total).toLocaleString('id-ID')}
              </div>

              {/* Three Dots Button for Action Dropdown SS 2 */}
              <div className="relative">
                <button
                  type="button"
                  onClick={() => h.setShowActionDropdown(!h.showActionDropdown)}
                  className="w-12 h-12 bg-[#0088FF] hover:bg-blue-600 text-white flex items-center justify-center transition-all cursor-pointer shadow-sm"
                >
                  <MoreVertical size={20} />
                </button>

                {/* Dropdown Popup Menu SS 2 */}
                {h.showActionDropdown && (
                  <div className="absolute bottom-full right-0 mb-2 w-48 bg-white rounded-xl shadow-2xl border border-slate-200 py-1.5 z-50 text-xs font-bold text-slate-800 animate-fade-in">
                    <button
                      type="button"
                      disabled={h.sendingWa || !!businessSettings?.pos_ext_settings?.disable_reprint}
                      title={businessSettings?.pos_ext_settings?.disable_reprint ? 'Cetak ulang dinonaktifkan di Pengaturan POS' : undefined}
                      onClick={async () => {
                        h.setShowActionDropdown(false);
                        if (businessSettings?.pos_ext_settings?.disable_reprint) return;
                        // ReceiptPrint dirender di luar dropdown (hidden, hanya
                        // muncul saat print:block). QZ Tray atau dialog browser
                        // dipilih oleh konfigurasi perangkat kasir. Halaman ini
                        // selalu konteks riwayat -- selalu ditandai SALINAN.
                        try {
                          await printReceipt({ receipt: { ...h.selectedSale, isReprint: true }, businessSettings });
                          const endpoint = h.selectedSale.tipe === 'order'
                            ? `/orders/${h.selectedSale.id}/tandai-cetak-ulang/`
                            : `/pos/sales/${h.selectedSale.id}/tandai-cetak-ulang/`;
                          // Fire-and-forget -- jejak audit tidak boleh menggagalkan cetak.
                          apiClient.post(endpoint).catch(() => {});
                        } catch (error) {
                          notifyError('Cetak resi gagal', getPrintErrorMessage(error));
                        }
                      }}
                      className="w-full px-4 py-2.5 hover:bg-slate-50 text-left flex items-center gap-3 border-b border-slate-100 cursor-pointer disabled:opacity-50"
                    >
                      <Printer size={16} className="text-slate-600" />
                      <span>Cetak Resi</span>
                    </button>

                    {h.selectedSale?.tipe !== 'order' && (
                      <button
                        type="button"
                        disabled={h.sendingEmail}
                        onClick={() => {
                          h.setShowActionDropdown(false);
                          h.setEmailInput('');
                          h.setShowEmailModal(true);
                        }}
                        className="w-full px-4 py-2.5 hover:bg-slate-50 text-left flex items-center gap-3 border-b border-slate-100 cursor-pointer disabled:opacity-50"
                      >
                        <Mail size={16} className="text-slate-600" />
                        <span>Email Resi</span>
                      </button>
                    )}

                    <button
                      type="button"
                      onClick={() => {
                        h.setShowActionDropdown(false);
                        h.setWaInput(h.selectedSale?.pelanggan || '');
                        h.setShowWaModal(true);
                      }}
                      className="w-full px-4 py-2.5 hover:bg-slate-50 text-left flex items-center gap-3 border-b border-slate-100 cursor-pointer"
                    >
                      <Smartphone size={16} className="text-slate-600" />
                      <span>Kirim Resi (WA)</span>
                    </button>

                    <button
                      type="button"
                      disabled={
                        h.voiding || h.selectedSale?.status === 'VOID' ||
                        (h.selectedSale?.tipe === 'order' && h.selectedSale?.status_global === 'selesai') ||
                        (h.selectedSale?.tipe === 'pos' && !!h.selectedSale?.diambil_pada)
                      }
                      onClick={() => {
                        h.setShowActionDropdown(false);
                        if (h.isKasir) {
                          h.setShowVoidOtpModal(true);
                        } else {
                          h.setShowVoidModal(true);
                        }
                      }}
                      className="w-full px-4 py-2.5 hover:bg-rose-50 text-rose-600 text-left flex items-center gap-3 border-b border-slate-100 cursor-pointer disabled:opacity-50"
                    >
                      <XCircle size={16} className="text-rose-500" />
                      <span>
                        {h.selectedSale?.status === 'VOID'
                          ? (h.selectedSale?.tipe === 'order' ? 'Sudah Dibatalkan' : 'Telah Di-Void')
                          : h.selectedSale?.tipe === 'order' && h.selectedSale?.status_global === 'selesai'
                            ? 'Sudah Selesai — Gunakan Retur'
                            : h.selectedSale?.tipe === 'pos' && h.selectedSale?.diambil_pada
                              ? 'Sudah Diambil — Tidak Bisa Void'
                              : (h.selectedSale?.tipe === 'order' ? 'Batalkan Pesanan' : 'Refund/Void')}
                      </span>
                    </button>

                    {h.selectedSale?.tipe === 'order' && h.selectedSale?.status_global === 'selesai' && (
                      <button
                        type="button"
                        onClick={h.openReturModal}
                        className="w-full px-4 py-2.5 hover:bg-amber-50 text-amber-700 text-left flex items-center gap-3 border-b border-slate-100 cursor-pointer"
                      >
                        <XCircle size={16} className="text-amber-600" />
                        <span>Retur Pesanan</span>
                      </button>
                    )}

                    {h.selectedSale?.tipe === 'order' && h.selectedSale?.status_global === 'selesai' && (
                      <button
                        type="button"
                        onClick={h.openReorderModal}
                        className="w-full px-4 py-2.5 hover:bg-indigo-50 text-indigo-700 text-left flex items-center gap-3 border-b border-slate-100 cursor-pointer"
                      >
                        <RotateCcw size={16} className="text-indigo-600" />
                        <span>Reorder (Human Error)</span>
                      </button>
                    )}

                    {h.selectedSale?.tipe !== 'order' && (
                      <button
                        type="button"
                        onClick={() => {
                          h.setShowActionDropdown(false);
                          h.setShowSpkModal(true);
                        }}
                        className="w-full px-4 py-2.5 hover:bg-slate-50 text-left flex items-center gap-3 border-b border-slate-100 cursor-pointer"
                      >
                        <Factory size={16} className="text-slate-600" />
                        <span>Terbitkan SPK</span>
                      </button>
                    )}

                    <button
                      type="button"
                      onClick={() => {
                        h.setShowActionDropdown(false);
                        h.setShowLogsModal(true);
                      }}
                      className="w-full px-4 py-2.5 hover:bg-slate-50 text-left flex items-center gap-3 cursor-pointer"
                    >
                      <Eye size={16} className="text-slate-600" />
                      <span>Lihat Logs</span>
                    </button>
                  </div>
                )}
              </div>
            </div>

          </div>
        ) : (
          <div className="flex-[2] bg-white flex flex-col items-center justify-center p-8 text-slate-400 text-xs font-semibold">
            Pilih salah satu transaksi dari daftar sebelah kiri
          </div>
        )}
      </div>

      {/* POPUP MODAL: Filter Cara Pembayaran SS 3 */}
      {h.showPaymentFilterModal && (
        <PaymentFilterModal
          paymentFilter={h.paymentFilter}
          paymentOptions={paymentOptions}
          onSelect={(id) => { h.setPaymentFilter(id); h.setShowPaymentFilterModal(false); }}
          onClose={() => h.setShowPaymentFilterModal(false)}
        />
      )}

      {/* POPUP MODAL UI: Refund/Void Transaksi */}
      {h.showVoidModal && h.selectedSale && (
        <VoidOrderModal
          isOpen={h.showVoidModal}
          onClose={() => h.setShowVoidModal(false)}
          onConfirmVoid={h.handleConfirmVoid}
          rincianUrl={h.selectedSale.tipe === 'order'
            ? `/orders/${h.selectedSale.id}/rincian-stok/`
            : `/pos/sales/${h.selectedSale.id}/rincian-stok/`}
          rincianMode={h.selectedSale.tipe === 'order' ? 'batal' : 'void_pos'}
        />
      )}

      {h.showVoidOtpModal && h.selectedSale && (
        <VoidOrderOtpModal
          isOpen={h.showVoidOtpModal}
          onClose={() => h.setShowVoidOtpModal(false)}
          tipe={h.selectedSale.tipe === 'pos' ? 'pos' : 'order'}
          target={h.selectedSale}
          onVoided={() => {
            notifySuccess(
              'Berhasil',
              h.selectedSale.tipe === 'pos'
                ? `Transaksi ${h.selectedSale.nomor} berhasil di-void.`
                : `Pesanan ${h.selectedSale.nomor} berhasil dibatalkan.`
            );
            h.fetchSales();
          }}
        />
      )}

      {/* POPUP MODAL UI: Retur Pesanan (khusus Order berstatus Selesai — void
          biasa sengaja ditolak backend untuk order selesai, harus lewat sini) */}
      {h.showReturModal && h.selectedSale && (
        <PosReturModal
          selectedSale={h.selectedSale}
          returTanggal={h.returTanggal} setReturTanggal={h.setReturTanggal}
          returNominal={h.returNominal} setReturNominal={h.setReturNominal}
          returCatatan={h.returCatatan} setReturCatatan={h.setReturCatatan}
          returLangsungKonfirmasi={h.returLangsungKonfirmasi} setReturLangsungKonfirmasi={h.setReturLangsungKonfirmasi}
          processingRetur={h.processingRetur}
          onSubmit={h.handleConfirmRetur}
          onClose={() => h.setShowReturModal(false)}
        />
      )}

      {/* POPUP MODAL UI: Reorder akibat human error eksekusi staff (2026-09-24) --
          catatan alasan wajib, lalu SpkPublishModal yang sudah ada untuk terbitkan
          SPK produksi. Order baru dibuat lewat checkout-pos normal (harga 50%,
          stok/bahan terpotong otomatis via SPK, sama seperti order biasa). */}
      {h.showReorderModal && h.selectedSale && (
        <PosReorderModal
          selectedSale={h.selectedSale}
          reorderStaffId={h.reorderStaffId} setReorderStaffId={h.setReorderStaffId}
          reorderMetode={h.reorderMetode} setReorderMetode={h.setReorderMetode}
          reorderCatatan={h.reorderCatatan} setReorderCatatan={h.setReorderCatatan}
          daftarStaff={h.daftarStaff}
          onSubmit={h.handleReorderCatatanSubmit}
          onClose={() => h.setShowReorderModal(false)}
        />
      )}

      {h.showReorderSpkModal && h.selectedSale && (
        <SpkPublishModal
          judul="Terbitkan SPK Reorder"
          keterangan={`Order reorder dari ${h.selectedSale.nomor} akan diterbitkan ke divisi/staff berikut.`}
          onTerbitkan={h.handleReorderTerbitkan}
          // Reorder belum dibuat sebelum SPK diterbitkan, jadi aman dibatalkan.
          labelBatal="Batal"
          onClose={() => h.setShowReorderSpkModal(false)}
        />
      )}

      {/* POPUP MODAL UI: Konfirmasi Retur perlu OTP owner (kasir non-bypass) */}
      {h.showReturOtpModal && h.selectedSale && h.pendingReturId && (
        <ReturOrderOtpModal
          isOpen={h.showReturOtpModal}
          onClose={() => {
            h.setShowReturOtpModal(false);
            h.setPendingReturId(null);
          }}
          order={h.selectedSale}
          returId={h.pendingReturId}
          onConfirmed={() => {
            notifySuccess(
              'Berhasil',
              `Retur ${h.selectedSale.nomor} dikonfirmasi — stok sudah otomatis ditambahkan kembali.`
            );
            h.setPendingReturId(null);
            h.fetchSales();
          }}
        />
      )}

      {/* POPUP MODAL UI: Kirim Resi via Email */}
      {h.showEmailModal && h.selectedSale && (
        <EmailResiModal
          selectedSale={h.selectedSale}
          emailInput={h.emailInput} setEmailInput={h.setEmailInput}
          sendingEmail={h.sendingEmail}
          onSubmit={h.handleEmailResiSubmit}
          onClose={() => h.setShowEmailModal(false)}
        />
      )}

      {/* POPUP MODAL UI: Kirim Resi via WhatsApp */}
      {h.showWaModal && h.selectedSale && (
        <WaResiModal
          selectedSale={h.selectedSale}
          waInput={h.waInput} setWaInput={h.setWaInput}
          sendingWa={h.sendingWa}
          onSubmit={h.handleKirimResiWaSubmit}
          onClose={() => h.setShowWaModal(false)}
        />
      )}

      {/* POPUP MODAL UI: Log Aktivitas Transaksi */}
      {h.showLogsModal && h.selectedSale && (
        <TransaksiLogsModal
          selectedSale={h.selectedSale}
          onClose={() => h.setShowLogsModal(false)}
        />
      )}

      {h.orderDilunasi && (
        <PelunasanModal
          order={h.orderDilunasi}
          onClose={() => h.setOrderDilunasi(null)}
          onSelesai={() => { h.fetchSales(); }}
        />
      )}

      {h.showSpkModal && h.selectedSale && (
        <SpkPublishModal
          judul={`Terbitkan SPK — ${h.selectedSale.nomor}`}
          keterangan="Pilih divisi/tahap tujuan produksi untuk transaksi ini."
          onClose={() => h.setShowSpkModal(false)}
          onTerbitkan={async (payload) => {
            const res = await apiClient.post(`/pos/sales/${h.selectedSale.id}/terbitkan-spk/`, payload);
            notifySuccess('Berhasil', res.data?.message || 'SPK berhasil diterbitkan.');
            h.setShowSpkModal(false);
          }}
        />
      )}

      {/* Tersembunyi kecuali saat print (lihat ReceiptPrint.jsx), dipicu
          tombol "Cetak Resi" melalui PrintService. Halaman ini SELALU
          konteks riwayat transaksi (bukan alur checkout) -- setiap cetak
          dari sini otomatis "SALINAN" (UAT "Cetak ulang nota berfungsi
          dan ditandai sebagai salinan", 2026-09-22). */}
      <ReceiptPrint
        receipt={h.selectedSale ? { ...h.selectedSale, isReprint: true } : null}
        settings={businessSettings}
      />

    </div>
  );
}
