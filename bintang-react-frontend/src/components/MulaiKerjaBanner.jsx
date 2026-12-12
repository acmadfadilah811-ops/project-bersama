import { useState } from 'react';
import { Play } from 'lucide-react';
import apiClient from '../api/apiClient';

// Bilah "Mulai Kerja" untuk Manager (2026-12-12): aplikasi tidak dikunci,
// tetapi kehadiran tetap dicatat lewat tombol ini (syaratnya sudah absen di HR).
export default function MulaiKerjaBanner({ statusAbsenHr, onSelesai }) {
  const [proses, setProses] = useState(false);
  const [pesanGagal, setPesanGagal] = useState('');
  const belumAbsenHr = statusAbsenHr === 'belum' || statusAbsenHr === 'pulang';

  const mulaiKerja = async () => {
    setProses(true);
    setPesanGagal('');
    try {
      await apiClient.post('/hr/absensi/clock-in/', { catatan: '' });
      await onSelesai();
    } catch (err) {
      setPesanGagal(err.response?.data?.detail || 'Gagal Mulai Kerja.');
    } finally {
      setProses(false);
    }
  };

  return (
    <div className="mb-4 mx-auto flex flex-wrap items-center gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3">
      <p className="flex-1 min-w-[200px] text-xs text-amber-800">
        {pesanGagal
          || (belumAbsenHr
            ? 'Kehadiran belum tercatat. Absen masuk di aplikasi HR, lalu tekan Mulai Kerja.'
            : 'Kehadiran hari ini belum tercatat. Tekan Mulai Kerja.')}
      </p>
      <button
        type="button"
        onClick={mulaiKerja}
        disabled={proses}
        className="flex items-center gap-1.5 rounded-lg bg-emerald-500 px-4 py-2 text-xs font-bold text-white hover:bg-emerald-600 disabled:opacity-60 cursor-pointer"
      >
        <Play size={14} /> {proses ? 'Memproses…' : 'Mulai Kerja'}
      </button>
    </div>
  );
}
