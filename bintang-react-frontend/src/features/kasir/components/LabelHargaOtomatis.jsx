const TEKS = {
  proses: ['Menghitung harga…', 'text-slate-400'],
  ok: ['Dihitung otomatis, periksa dulu', 'text-emerald-600'],
  ukuran: ['Ukuran tidak biasa, periksa satuannya (meter)', 'text-rose-600'],
  gagal: ['Belum bisa dihitung otomatis, pilih produknya', 'text-amber-600'],
};

export default function LabelHargaOtomatis({ status, ukuranAsal }) {
  const isi = TEKS[status];
  return (
    <>
      {isi && <p className={`mt-1 text-[9px] font-bold ${isi[1]}`}>{isi[0]}</p>}
      {ukuranAsal && (
        <p className="mt-1 text-[9px] font-bold text-amber-600">Ukuran diubah dari {ukuranAsal} ke meter, periksa dulu</p>
      )}
    </>
  );
}
