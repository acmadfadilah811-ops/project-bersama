import { X, Mail, Send } from 'lucide-react';

/** Popup "Kirim Resi via Email" di Riwayat Transaksi. Diekstrak dari
 * PosHistory.jsx 2026-12-09, murni pemindahan JSX tanpa perubahan perilaku. */
export default function EmailResiModal({ selectedSale, emailInput, setEmailInput, sendingEmail, onSubmit, onClose }) {
  return (
    <div className="fixed inset-0 z-[9999] flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm animate-fade-in">
      <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-md overflow-hidden flex flex-col transform scale-100 transition-all duration-300">
        <div className="bg-[#0088FF] px-6 py-4 text-white flex items-center justify-between shadow-sm shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-white/20 flex items-center justify-center text-white shrink-0">
              <Mail size={20} />
            </div>
            <h3 className="font-extrabold text-base tracking-wide">Kirim Resi via Email</h3>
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
          <div>
            <label className="text-xs font-bold text-slate-600 block mb-2">
              Alamat Email Tujuan
            </label>
            <input
              type="email"
              placeholder="contoh: pelanggan@email.com"
              value={emailInput}
              onChange={(e) => setEmailInput(e.target.value)}
              className="w-full border border-slate-300 rounded-xl px-4 py-3 text-sm font-bold text-slate-900 focus:outline-none focus:border-blue-500 bg-slate-50 focus:bg-white transition-all"
              required
              autoFocus
            />
            <span className="text-[11px] text-slate-400 font-semibold block mt-1.5">
              Resi transaksi {selectedSale.nomor} akan dikirimkan ke email ini.
            </span>
          </div>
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
              disabled={sendingEmail}
              className="px-6 py-2.5 rounded-xl bg-[#0088FF] hover:bg-blue-600 text-white font-extrabold shadow-md shadow-blue-500/20 transition-all cursor-pointer flex items-center gap-2 disabled:opacity-50"
            >
              <Send size={15} />
              <span>{sendingEmail ? 'Mengirim...' : 'Kirim Resi'}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
