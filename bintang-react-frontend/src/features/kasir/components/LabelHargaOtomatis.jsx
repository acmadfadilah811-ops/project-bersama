const TEKS = {
  proses: ['Menghitung harga…', 'text-slate-400'],
  ok: ['Dihitung otomatis, periksa dulu', 'text-emerald-600'],
  ukuran: ['Ukuran sepertinya dalam cm, ubah ke meter dulu', 'text-rose-600'],
  gagal: ['Belum bisa dihitung otomatis, pilih produknya', 'text-amber-600'],
};

export default function LabelHargaOtomatis({ status }) {
  const isi = TEKS[status];
  if (!isi) return null;
  return <p className={`mt-1 text-[9px] font-bold ${isi[1]}`}>{isi[0]}</p>;
}
