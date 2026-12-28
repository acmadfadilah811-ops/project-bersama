import { useState } from 'react';
import SerahkanModal from './SerahkanModal';
import { useDaftarSerah } from './useSerahTerima';

const KOSONG = { titipan: [], dipegang: [] };

/** Atasan: titipan menunggu/ditolak dan tombol Alihkan untuk SPK yang dipegang tim. */
export default function TimSerahTerimaPanel() {
  const data = useDaftarSerah('/serah-terima/tim/', KOSONG);
  const [alih, setAlih] = useState(null);

  if (!data.titipan.length && !data.dipegang.length) return null;

  return (
    <div className="bg-white rounded-lg border border-slate-200 p-3 shadow-sm space-y-2">
      <h3 className="text-xs font-bold text-slate-800">Serah Terima Antar Shift</h3>
      {data.titipan.map((t) => (
        <p key={t.id} className={`text-[11px] rounded px-2 py-1 ${t.status === 'ditolak' ? 'bg-rose-50 text-rose-700' : 'bg-amber-50 text-amber-800'}`}>
          SPK #{t.job}: {t.dari_nama} → {t.ke_nama}{' '}
          {t.status === 'ditolak' ? `ditolak (${t.alasan_tolak || 'tanpa alasan'})` : 'menunggu diterima'}
        </p>
      ))}
      <details>
        <summary className="text-[11px] font-bold text-indigo-600 cursor-pointer">SPK yang sedang dipegang tim ({data.dipegang.length})</summary>
        <div className="mt-1 max-h-72 overflow-y-auto divide-y divide-slate-100">
          {data.dipegang.map((j) => (
            <div key={j.id} className="flex items-center justify-between gap-2 py-1 text-[11px] text-slate-600">
              <span>
                <strong>{j.pemegang}</strong> · {j.tahap_nama} · #{j.id}
                {j.deadline ? ` · deadline ${j.deadline}` : ''}
                {j.tetap_pegang_pada ? ` · tetap dipegang ${new Date(j.tetap_pegang_pada).toLocaleDateString('id-ID')}` : ''}
              </span>
              <button type="button" onClick={() => setAlih(j)} className="px-2 py-0.5 rounded border border-slate-200 font-bold">Alihkan</button>
            </div>
          ))}
        </div>
      </details>
      {alih && (
        <SerahkanModal alihkan jobId={alih.id} judul={`${alih.tahap_nama} · #${alih.id} · ${alih.pemegang}`} onClose={() => setAlih(null)} />
      )}
    </div>
  );
}
