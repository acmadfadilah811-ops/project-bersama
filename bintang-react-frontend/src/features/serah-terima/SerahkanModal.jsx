import { useEffect, useState } from 'react';
import { Loader2, X } from 'lucide-react';
import apiClient from '../../api/apiClient';
import { notifyApiError } from '../../utils/notify';
import { kirimAksi } from './useSerahTerima';

const KELAS_INPUT = 'w-full text-sm border border-slate-200 rounded-lg px-3 py-2 focus:outline-none focus:ring-2 focus:ring-indigo-500';
const rupiah = (n) => `Rp${Number(n || 0).toLocaleString('id-ID')}`;

/** Form "Serahkan ke Rekan" (staff) dan "Alihkan" (atasan, alihkan=true). */
export default function SerahkanModal({ jobId, judul, alihkan = false, onClose }) {
  const [info, setInfo] = useState(null);
  const [keId, setKeId] = useState('');
  const [catatan, setCatatan] = useState('');
  const [progres, setProgres] = useState('0');
  const [qty, setQty] = useState('');
  const [menyimpan, setMenyimpan] = useState(false);

  useEffect(() => {
    let aktif = true;
    apiClient
      .get(`/jobs/${jobId}/serahkan/`)
      .then((res) => { if (aktif) setInfo(res.data); })
      .catch((err) => { notifyApiError(err, 'Gagal memuat data SPK.'); onClose(); });
    return () => { aktif = false; };
  }, [jobId]); // eslint-disable-line react-hooks/exhaustive-deps

  const qtyTotal = Number(info?.qty || 0);
  const qtySelesai = Number(String(qty).replace(',', '.') || 0);
  const pakaiQty = Boolean(info?.pakai_qty && info?.boleh_progres);
  // Progres dari qty dibulatkan ke bawah; dipakai server hanya sebagai catatan bila insentifnya per qty.
  const persen = pakaiQty
    ? (qtySelesai > 0 && qtyTotal > 0 ? Math.min(99, Math.max(1, Math.floor((qtySelesai / qtyTotal) * 100))) : 0)
    : Math.floor(Number(progres || 0));
  const porsi = pakaiQty ? (qtyTotal ? qtySelesai / qtyTotal : 0) : persen / 100;
  const bagianSendiri = Math.floor((info?.insentif || 0) * Math.min(1, Math.max(0, porsi)));

  const kirim = async (e) => {
    e.preventDefault();
    setMenyimpan(true);
    const body = { ke_id: keId, progres_persen: persen };
    if (pakaiQty && qtySelesai > 0) body.qty_selesai = qtySelesai;
    body[alihkan ? 'alasan' : 'catatan'] = catatan;
    const ok = await kirimAksi(
      `/jobs/${jobId}/${alihkan ? 'alihkan' : 'serahkan'}/`,
      body,
      alihkan ? 'SPK dialihkan.' : 'Titipan dikirim, menunggu rekan menerima.',
    );
    setMenyimpan(false);
    if (ok) onClose();
  };

  return (
    <div className="fixed inset-0 z-[70] bg-black/50 flex items-center justify-center p-4" onClick={(e) => e.stopPropagation()}>
      <form onSubmit={kirim} className="bg-white rounded-xl shadow-2xl w-full max-w-md max-h-[90vh] overflow-y-auto p-5 space-y-3">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 className="font-bold text-base text-slate-900">{alihkan ? 'Alihkan SPK' : 'Serahkan ke Rekan'}</h2>
            <p className="text-xs text-slate-500">{judul}</p>
          </div>
          <button type="button" onClick={onClose} aria-label="Tutup" className="text-slate-400 hover:text-slate-600"><X size={18} /></button>
        </div>
        {!info ? (
          <div className="py-8 flex justify-center text-slate-400"><Loader2 size={20} className="animate-spin" /></div>
        ) : (
          <>
            <label className="block text-xs font-bold text-slate-700">
              Rekan tujuan *
              <select required value={keId} onChange={(e) => setKeId(e.target.value)} className={KELAS_INPUT}>
                <option value="">-- Pilih rekan satu divisi --</option>
                {info.rekan.map((r) => <option key={r.id} value={r.id}>{r.username}</option>)}
              </select>
            </label>
            {info.boleh_progres && (pakaiQty ? (
              <label className="block text-xs font-bold text-slate-700">
                Qty yang sudah selesai (dari {qtyTotal}); kosongkan bila belum dikerjakan
                <input type="text" inputMode="decimal" value={qty} onChange={(e) => setQty(e.target.value)} className={KELAS_INPUT} />
              </label>
            ) : (
              <label className="block text-xs font-bold text-slate-700">
                Progres yang sudah selesai (%)
                <input type="number" min="0" max="99" value={progres} onChange={(e) => setProgres(e.target.value)} className={KELAS_INPUT} />
              </label>
            ))}
            {info.insentif > 0 && (
              <p className="text-[11px] text-slate-500 bg-slate-50 rounded-lg p-2">
                Perkiraan insentif: pemegang sekarang {rupiah(bagianSendiri)}, penerima {rupiah(info.insentif - bagianSendiri)}.
              </p>
            )}
            <label className="block text-xs font-bold text-slate-700">
              {alihkan ? 'Alasan *' : 'Catatan untuk rekan *'}
              <textarea required rows={3} value={catatan} onChange={(e) => setCatatan(e.target.value)} className={KELAS_INPUT}
                placeholder={alihkan ? 'Contoh: sakit mendadak' : 'Sampai di mana, file ada di mana'} />
            </label>
            <button type="submit" disabled={menyimpan} className="w-full py-2 text-sm font-bold text-white bg-indigo-600 hover:bg-indigo-500 rounded-lg disabled:opacity-50">
              {menyimpan ? 'Mengirim...' : alihkan ? 'Alihkan' : 'Kirim Titipan'}
            </button>
          </>
        )}
      </form>
    </div>
  );
}
