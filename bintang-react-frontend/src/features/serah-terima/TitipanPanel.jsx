import { useState } from 'react';
import { kirimAksi, useDaftarSerah } from './useSerahTerima';

/** Titipan dari rekan (Terima/Tolak) dan titipan saya yang masih menunggu. */
export default function TitipanPanel() {
  const masuk = useDaftarSerah('/serah-terima/', []);
  const keluar = useDaftarSerah('/serah-terima/keluar/', []);
  const [tolakId, setTolakId] = useState(null);
  const [alasan, setAlasan] = useState('');

  if (!masuk?.length && !keluar?.length) return null;

  const tolak = async (id) => {
    if (await kirimAksi(`/serah-terima/${id}/tolak/`, { alasan }, 'Titipan ditolak.')) {
      setTolakId(null);
      setAlasan('');
    }
  };

  return (
    <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 space-y-2">
      {masuk.length > 0 && <h3 className="text-xs font-bold text-amber-900">Titipan dari Rekan ({masuk.length})</h3>}
      {masuk.map((t) => (
        <div key={t.id} className="bg-white rounded-lg border border-amber-100 p-2.5 text-[11px] text-slate-600 space-y-1">
          <p className="font-bold text-slate-800">
            {t.job_detail?.nama_produk} · {t.job_detail?.tahap_nama} · SPK #{t.job}
          </p>
          <p>Dari <strong>{t.dari_nama}</strong>, progres {t.progres_persen}%{t.job_detail?.deadline ? `, deadline ${t.job_detail.deadline}` : ''}</p>
          <p className="whitespace-pre-wrap">{t.catatan}</p>
          {tolakId === t.id ? (
            <div className="flex gap-1.5">
              <input autoFocus value={alasan} onChange={(e) => setAlasan(e.target.value)} placeholder="Alasan menolak"
                className="flex-1 border border-slate-200 rounded px-2 py-1" />
              <button type="button" disabled={!alasan.trim()} onClick={() => tolak(t.id)} className="px-2 py-1 rounded bg-rose-600 text-white font-bold disabled:opacity-50">Kirim</button>
              <button type="button" onClick={() => setTolakId(null)} className="px-2 py-1 rounded border border-slate-200">Batal</button>
            </div>
          ) : (
            <div className="flex gap-1.5">
              <button type="button" onClick={() => kirimAksi(`/serah-terima/${t.id}/terima/`, {}, 'Titipan diterima.')}
                className="px-3 py-1 rounded bg-emerald-600 text-white font-bold">Terima</button>
              <button type="button" onClick={() => { setTolakId(t.id); setAlasan(''); }}
                className="px-3 py-1 rounded bg-white border border-rose-200 text-rose-600 font-bold">Tolak</button>
            </div>
          )}
        </div>
      ))}
      {keluar.map((t) => (
        <div key={t.id} className="flex items-center justify-between gap-2 text-[11px] text-slate-600">
          <span>SPK #{t.job} menunggu diterima <strong>{t.ke_nama}</strong></span>
          <button type="button" onClick={() => kirimAksi(`/serah-terima/${t.id}/batalkan/`, {}, 'Titipan dibatalkan.')}
            className="px-2 py-0.5 rounded bg-white border border-slate-200 font-bold">Batalkan</button>
        </div>
      ))}
    </div>
  );
}
