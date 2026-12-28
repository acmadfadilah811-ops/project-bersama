import { useCallback, useEffect, useState } from 'react';
import apiClient from '../../api/apiClient';
import { notifyApiError, notifySuccess } from '../../utils/notify';

export const EVENT_BERUBAH = 'bintang:serah-terima-berubah';

/** POST aksi serah terima; true bila berhasil. Semua daftar ikut dimuat ulang. */
export async function kirimAksi(url, body, pesanSukses) {
  try {
    await apiClient.post(url, body || {});
    notifySuccess('Berhasil', pesanSukses);
    window.dispatchEvent(new CustomEvent(EVENT_BERUBAH));
    return true;
  } catch (err) {
    notifyApiError(err, 'Gagal memproses serah terima.');
    return false;
  }
}

/** Jalankan `muatUlang` setiap ada aksi serah terima yang berhasil. */
export function useSaatSerahBerubah(muatUlang) {
  useEffect(() => {
    window.addEventListener(EVENT_BERUBAH, muatUlang);
    return () => window.removeEventListener(EVENT_BERUBAH, muatUlang);
  }, [muatUlang]);
}

/** Muat data GET, segarkan tiap menit dan setiap ada aksi serah terima. */
export function useDaftarSerah(url, awal) {
  const [data, setData] = useState(awal);

  const muat = useCallback(async () => {
    try {
      const res = await apiClient.get(url);
      setData(res.data);
    } catch {
      // Panel pendukung: gagal muat tidak boleh mengganggu layar kerja.
    }
  }, [url]);

  useEffect(() => {
    muat();
    const id = setInterval(muat, 60000);
    window.addEventListener(EVENT_BERUBAH, muat);
    return () => {
      clearInterval(id);
      window.removeEventListener(EVENT_BERUBAH, muat);
    };
  }, [muat]);

  return data;
}
