import { X, RotateCcw } from 'lucide-react';

/** Popup "Reorder — Human Error" di Riwayat Transaksi (2026-09-24): catatan
 * alasan wajib, lalu lanjut ke SpkPublishModal untuk terbitkan SPK produksi.
 * Diekstrak dari PosHistory.jsx 2026-12-09, murni pemindahan JSX tanpa
 * perubahan perilaku. */
export default function PosReorderModal({
  selectedSale,
  reorderStaffId, setReorderStaffId,
  reorderMetode, setReorderMetode,
  reorderCatatan, setReorderCatatan,
  daftarStaff,
  onSubmit, onClose,
}) {
  return (
    <div className="fixed inset-0 z-[9999] flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm animate-fade-in">
      <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-md overflow-hidden flex flex-col transform scale-100 transition-all duration-300">
        <div className="bg-indigo-600 px-6 py-4 text-white flex items-center justify-between shadow-sm shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-white/20 flex items-center justify-center text-white shrink-0">
              <RotateCcw size={20} />
            </div>
            <h3 className="font-extrabold text-base tracking-wide">Reorder — Human Error</h3>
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
            Untuk kesalahan eksekusi staff (bukan salah sistem/pelanggan) pada pesanan {selectedSale.nomor}.
            Pesanan pengganti dibuat dengan item yang sama. Pelanggan tetap membayar nota awalnya; 50% harga
            nota awal ditanggung staff yang melakukan kesalahan, dan nota reorder tidak dikirim ke pelanggan.
          </p>
          <div>
            <label className="text-xs font-bold text-slate-600 block mb-2">Staff yang Bertanggung Jawab (wajib)</label>
            <select
              value={reorderStaffId}
              onChange={(e) => setReorderStaffId(e.target.value)}
              required
              className="w-full border border-slate-300 rounded-xl px-4 py-2.5 text-sm font-semibold text-slate-900 focus:outline-none focus:border-indigo-500 bg-slate-50 focus:bg-white"
            >
              <option value="">Pilih staff</option>
              {daftarStaff.map((st) => (
                <option key={st.id} value={st.id}>{st.nama}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="text-xs font-bold text-slate-600 block mb-2">Cara Bayar Tanggungan 50%</label>
            <div className="grid grid-cols-2 gap-2">
              {[
                ['tunai', 'Tunai di kasir', 'Staff membayar sekarang'],
                ['potong_gaji', 'Potong gaji', 'Dipotong di slip gaji akhir bulan'],
              ].map(([nilai, judul, ket]) => (
                <label
                  key={nilai}
                  className={`border rounded-xl px-3 py-2 cursor-pointer ${reorderMetode === nilai ? 'border-indigo-500 bg-indigo-50' : 'border-slate-300'}`}
                >
                  <input type="radio" className="mr-2" checked={reorderMetode === nilai} onChange={() => setReorderMetode(nilai)} />
                  <span className="font-bold text-slate-800">{judul}</span>
                  <span className="block text-[10px] text-slate-500 font-medium mt-0.5">{ket}</span>
                </label>
              ))}
            </div>
          </div>
          <div>
            <label className="text-xs font-bold text-slate-600 block mb-2">Catatan Alasan Reorder (wajib)</label>
            <textarea
              value={reorderCatatan}
              onChange={(e) => setReorderCatatan(e.target.value)}
              rows={3}
              placeholder="Contoh: salah potong ukuran saat cetak, staff eksekusi keliru..."
              className="w-full border border-slate-300 rounded-xl px-4 py-3 text-sm font-semibold text-slate-900 focus:outline-none focus:border-indigo-500 bg-slate-50 focus:bg-white transition-all resize-none"
              required
            />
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
              disabled={!reorderCatatan.trim() || !reorderStaffId}
              className="px-6 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-extrabold shadow-md shadow-indigo-500/20 transition-all cursor-pointer disabled:opacity-50"
            >
              Lanjut: Pilih Tujuan SPK
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
