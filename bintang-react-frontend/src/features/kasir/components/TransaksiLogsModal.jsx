import { X, FileText } from 'lucide-react';

/** Popup "Log Aktivitas Transaksi" di Riwayat Transaksi. Diekstrak dari
 * PosHistory.jsx 2026-12-09, murni pemindahan JSX tanpa perubahan perilaku. */
export default function TransaksiLogsModal({ selectedSale, onClose }) {
  return (
    <div className="fixed inset-0 z-[9999] flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm animate-fade-in">
      <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-lg overflow-hidden flex flex-col transform scale-100 transition-all duration-300">
        <div className="bg-slate-800 px-6 py-4 text-white flex items-center justify-between shadow-sm shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-white/10 flex items-center justify-center text-white shrink-0">
              <FileText size={20} />
            </div>
            <div>
              <h3 className="font-extrabold text-base tracking-wide">Log Aktivitas Transaksi</h3>
              <p className="text-xs text-slate-300 font-mono">{selectedSale.nomor}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="text-white/80 hover:text-white hover:bg-white/10 p-1.5 rounded-full transition-all cursor-pointer"
          >
            <X size={20} />
          </button>
        </div>
        <div className="p-6 space-y-4 bg-slate-50 max-h-[60vh] overflow-y-auto text-xs">
          <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm space-y-2">
            <div className="flex justify-between items-center border-b border-slate-100 pb-2">
              <span className="text-slate-500 font-bold">Waktu Transaksi</span>
              <span className="font-bold text-slate-900">{selectedSale.date_str}</span>
            </div>
            <div className="flex justify-between items-center border-b border-slate-100 pb-2">
              <span className="text-slate-500 font-bold">Kasir</span>
              <span className="font-bold text-slate-900">{selectedSale.kasir_name}</span>
            </div>
            <div className="flex justify-between items-center border-b border-slate-100 pb-2">
              <span className="text-slate-500 font-bold">Pelanggan</span>
              <span className="font-bold text-slate-900">{selectedSale.pelanggan_name || '-'}</span>
            </div>
            <div className="flex justify-between items-center border-b border-slate-100 pb-2">
              <span className="text-slate-500 font-bold">Metode Pembayaran</span>
              <span className="font-bold text-slate-900">{selectedSale.metode_bayar}</span>
            </div>
            <div className="flex justify-between items-center border-b border-slate-100 pb-2">
              <span className="text-slate-500 font-bold">Status Transaksi</span>
              <span className={`font-bold px-2 py-0.5 rounded text-[11px] ${
                selectedSale.status === 'VOID' ? 'bg-rose-100 text-rose-700' : 'bg-emerald-100 text-emerald-700'
              }`}>
                {selectedSale.status}
              </span>
            </div>
            <div className="flex justify-between items-center pt-1">
              <span className="text-slate-500 font-bold">Total Nilai</span>
              <span className="font-black text-slate-900 text-sm">Rp {Math.round(selectedSale.total).toLocaleString('id-ID')}</span>
            </div>
          </div>

          <div className="space-y-2">
            <span className="font-extrabold text-slate-700 block text-xs">Riwayat Aktivitas:</span>
            <div className="space-y-2">
              <div className="flex items-start gap-3 p-3 bg-white rounded-xl border border-slate-200">
                <div className="w-2 h-2 rounded-full bg-emerald-500 mt-1.5 shrink-0"></div>
                <div>
                  <p className="font-bold text-slate-800">Transaksi Berhasil Dibuat</p>
                  <p className="text-[11px] text-slate-500 mt-0.5">Dibuat oleh {selectedSale.kasir_name} pada {selectedSale.date_str}</p>
                </div>
              </div>
              {selectedSale.status === 'VOID' && (
                <div className="flex items-start gap-3 p-3 bg-rose-50 rounded-xl border border-rose-200">
                  <div className="w-2 h-2 rounded-full bg-rose-500 mt-1.5 shrink-0"></div>
                  <div>
                    <p className="font-bold text-rose-800">Transaksi Di-Void / Refund</p>
                    <p className="text-[11px] text-rose-600 mt-0.5">Status transaksi diubah menjadi VOID</p>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
        <div className="p-4 bg-white border-t border-slate-200 flex justify-end">
          <button
            type="button"
            onClick={onClose}
            className="px-6 py-2 rounded-xl bg-slate-800 hover:bg-slate-900 text-white font-extrabold text-xs transition-all cursor-pointer"
          >
            Tutup
          </button>
        </div>
      </div>
    </div>
  );
}
