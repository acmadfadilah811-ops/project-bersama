import { X, Check } from 'lucide-react';

/** Popup filter "Cara Pembayaran" di Riwayat Transaksi (diekstrak dari
 * PosHistory.jsx 2026-12-09, murni pemindahan JSX tanpa perubahan perilaku). */
export default function PaymentFilterModal({ paymentFilter, paymentOptions, onSelect, onClose }) {
  return (
    <div className="fixed inset-0 z-[9999] flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm animate-fade-in">
      <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-sm overflow-hidden flex flex-col transform scale-100 transition-all duration-300">
        <div className="bg-[#0088FF] px-5 py-3.5 text-white flex items-center justify-between shadow-sm shrink-0">
          <h3 className="font-extrabold text-sm tracking-wide">Cara Pembayaran</h3>
          <button
            type="button"
            onClick={onClose}
            className="text-white/80 hover:text-white hover:bg-white/10 p-1 rounded-full transition-all cursor-pointer"
          >
            <X size={18} />
          </button>
        </div>

        <div className="p-3 space-y-1 max-h-[70vh] overflow-y-auto text-xs font-bold text-slate-800">
          {paymentOptions.map((opt) => {
            const isSelected = paymentFilter === opt.id;

            return (
              <button
                key={opt.id}
                type="button"
                onClick={() => onSelect(opt.id)}
                className={`w-full px-4 py-3 rounded-xl text-left flex items-center justify-between transition-all cursor-pointer ${
                  isSelected
                    ? 'bg-blue-50 text-blue-600 font-extrabold'
                    : 'hover:bg-slate-50 text-slate-800'
                }`}
              >
                <span>{opt.label}</span>
                {isSelected && <Check size={16} className="text-blue-600" />}
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
