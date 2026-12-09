import { X, XCircle } from 'lucide-react';

/** Popup "Retur Pesanan" di Riwayat Transaksi -- khusus Order berstatus
 * Selesai (void biasa sengaja ditolak backend untuk order selesai, harus
 * lewat sini). Diekstrak dari PosHistory.jsx 2026-12-09, murni pemindahan
 * JSX tanpa perubahan perilaku. */
export default function PosReturModal({
  selectedSale,
  returTanggal, setReturTanggal,
  returNominal, setReturNominal,
  returCatatan, setReturCatatan,
  returLangsungKonfirmasi, setReturLangsungKonfirmasi,
  processingRetur,
  onSubmit, onClose,
}) {
  return (
    <div className="fixed inset-0 z-[9999] flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm animate-fade-in">
      <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-md overflow-hidden flex flex-col transform scale-100 transition-all duration-300">
        <div className="bg-amber-600 px-6 py-4 text-white flex items-center justify-between shadow-sm shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-white/20 flex items-center justify-center text-white shrink-0">
              <XCircle size={20} />
            </div>
            <h3 className="font-extrabold text-base tracking-wide">Retur Pesanan</h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="text-white/80 hover:text-white hover:bg-white/10 p-1.5 rounded-full transition-all cursor-pointer"
          >
            <X size={20} />
          </button>
        </div>
        <form onSubmit={onSubmit} className="p-6 space-y-5 bg-white text-xs font-semibold text-slate-700">
          <p className="text-[11px] text-slate-500 font-semibold -mt-1">
            Pesanan {selectedSale.nomor} sudah berstatus Selesai — pembatalan langsung tidak diizinkan,
            pengajuan pengembalian ini akan tercatat dengan status "Tunda" untuk ditindaklanjuti.
          </p>
          <div>
            <label className="text-xs font-bold text-slate-600 block mb-2">Tanggal Pengembalian</label>
            <input
              type="date"
              value={returTanggal}
              onChange={(e) => setReturTanggal(e.target.value)}
              className="w-full border border-slate-300 rounded-xl px-4 py-3 text-sm font-bold text-slate-900 focus:outline-none focus:border-amber-500 bg-slate-50 focus:bg-white transition-all"
              required
            />
          </div>
          <div>
            <label className="text-xs font-bold text-slate-600 block mb-2">Nominal Refund (Rp)</label>
            <input
              type="number"
              min="0"
              value={returNominal}
              onChange={(e) => setReturNominal(e.target.value)}
              className="w-full border border-slate-300 rounded-xl px-4 py-3 text-sm font-bold text-slate-900 focus:outline-none focus:border-amber-500 bg-slate-50 focus:bg-white transition-all"
              required
            />
          </div>
          <div>
            <label className="text-xs font-bold text-slate-600 block mb-2">Catatan</label>
            <textarea
              value={returCatatan}
              onChange={(e) => setReturCatatan(e.target.value)}
              rows={3}
              placeholder="Alasan pengembalian..."
              className="w-full border border-slate-300 rounded-xl px-4 py-3 text-sm font-semibold text-slate-900 focus:outline-none focus:border-amber-500 bg-slate-50 focus:bg-white transition-all resize-none"
              required
            />
          </div>
          <label className="flex items-start gap-2.5 p-3 rounded-xl border border-slate-200 bg-slate-50 cursor-pointer">
            <input
              type="checkbox"
              checked={returLangsungKonfirmasi}
              onChange={(e) => setReturLangsungKonfirmasi(e.target.checked)}
              className="mt-0.5 cursor-pointer"
            />
            <span className="text-[11px] font-semibold text-slate-600">
              Barang sudah diterima kembali sekarang — langsung konfirmasi
              (stok otomatis ditambahkan kembali). Kalau belum yakin barangnya
              sudah kembali secara fisik, biarkan tidak dicentang (status Tunda,
              stok baru bertambah setelah dikonfirmasi belakangan).
            </span>
          </label>
          <div className="flex items-center justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="px-5 py-2.5 rounded-xl border border-slate-300 text-slate-600 hover:bg-slate-50 font-bold transition-all cursor-pointer"
            >
              Batal
            </button>
            <button
              type="submit"
              disabled={processingRetur}
              className="px-6 py-2.5 rounded-xl bg-amber-600 hover:bg-amber-700 text-white font-extrabold shadow-md shadow-amber-500/20 transition-all cursor-pointer disabled:opacity-50"
            >
              {processingRetur ? 'Memproses...' : returLangsungKonfirmasi ? 'Ajukan & Konfirmasi Retur' : 'Ajukan Retur'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
