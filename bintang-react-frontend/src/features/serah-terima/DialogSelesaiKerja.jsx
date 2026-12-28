import { useEffect, useState } from 'react';
import apiClient from '../../api/apiClient';
import { todayISO } from '../../utils/date';
import { notifyApiError } from '../../utils/notify';
import SerahkanModal from './SerahkanModal';
import { EVENT_BERUBAH, kirimAksi } from './useSerahTerima';

export const EVENT_WAJIB_PILIH = 'bintang:serah-terima-wajib';

/** K5: saat Selesai Kerja ditolak, pilih per SPK -- serahkan atau tetap pegang. */
export default function DialogSelesaiKerja() {
  const [jobs, setJobs] = useState(null);
  const [alasan, setAlasan] = useState({});
  const [serahkan, setSerahkan] = useState(null);
  const [mengirim, setMengirim] = useState(false);

  useEffect(() => {
    const buka = (e) => setJobs(e.detail);
    window.addEventListener(EVENT_WAJIB_PILIH, buka);
    return () => window.removeEventListener(EVENT_WAJIB_PILIH, buka);
  }, []);

  // Sesudah menyerahkan, SPK itu dikeluarkan dari daftar.
  useEffect(() => {
    const segarkan = async () => {
      try {
        const res = await apiClient.get('/serah-terima/keluar/');
        const dititipkan = new Set(res.data.map((t) => t.job));
        setJobs((lama) => lama && lama.filter((j) => !dititipkan.has(j.id)));
      } catch {
        // daftar tetap; server menolak lagi bila masih ada yang belum dipilih
      }
    };
    window.addEventListener(EVENT_BERUBAH, segarkan);
    return () => window.removeEventListener(EVENT_BERUBAH, segarkan);
  }, []);

  if (!jobs) return null;

  const tetapPegang = async (id) => {
    if (await kirimAksi(`/jobs/${id}/tetap-pegang/`, { alasan: alasan[id] || '' }, 'SPK tetap Anda pegang.')) {
      setJobs((lama) => lama.filter((j) => j.id !== id));
    }
  };

  const selesaiKerja = async () => {
    setMengirim(true);
    try {
      await apiClient.post('/hr/absensi/clock-out/', { catatan: '' });
      window.location.reload();
    } catch (err) {
      if (!err.response?.data?.jobs_belum_dipilih) notifyApiError(err, 'Gagal Selesai Kerja.');
      setMengirim(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[60] bg-black/50 flex items-center justify-center p-4">
      <div className="bg-white rounded-xl shadow-2xl w-full max-w-md max-h-[90vh] overflow-y-auto p-5 space-y-3">
        <h2 className="font-bold text-base text-slate-900">Sebelum Selesai Kerja</h2>
        <p className="text-xs text-slate-500">Pilih untuk setiap SPK yang masih Anda pegang.</p>
        {jobs.map((job) => (
          <div key={job.id} className={`rounded-lg border p-2.5 text-[11px] space-y-1.5 ${job.deadline === todayISO() ? 'border-rose-300 bg-rose-50' : 'border-slate-200'}`}>
            <p className="font-bold text-slate-800">{job.nama_produk} · {job.tahap_nama} · #{job.id}</p>
            {job.deadline === todayISO() && <p className="font-bold text-rose-600">Deadline hari ini</p>}
            <input value={alasan[job.id] || ''} onChange={(e) => setAlasan((a) => ({ ...a, [job.id]: e.target.value }))}
              placeholder="Alasan tetap pegang (opsional)" className="w-full border border-slate-200 rounded px-2 py-1 bg-white" />
            <div className="flex gap-1.5">
              <button type="button" onClick={() => setSerahkan(job)} className="px-3 py-1 rounded bg-indigo-600 text-white font-bold">Serahkan ke Rekan</button>
              <button type="button" onClick={() => tetapPegang(job.id)} className="px-3 py-1 rounded bg-white border border-slate-300 font-bold text-slate-700">Tetap Pegang</button>
            </div>
          </div>
        ))}
        <div className="flex justify-end gap-2">
          <button type="button" onClick={() => setJobs(null)} className="px-3 py-2 text-xs border border-slate-200 rounded-lg">Nanti</button>
          <button type="button" disabled={jobs.length > 0 || mengirim} onClick={selesaiKerja}
            className="px-4 py-2 text-xs font-bold text-white bg-emerald-600 rounded-lg disabled:opacity-50">Selesai Kerja</button>
        </div>
      </div>
      {serahkan && (
        <SerahkanModal jobId={serahkan.id} judul={`${serahkan.nama_produk} · ${serahkan.tahap_nama}`} onClose={() => setSerahkan(null)} />
      )}
    </div>
  );
}
