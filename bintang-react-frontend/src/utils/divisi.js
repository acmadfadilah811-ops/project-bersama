// Divisi tambahan (2026-12-28): satu staff bisa mengerjakan beberapa divisi.
// `divisi` = divisi utama; `divisi_tambahan` = daftar id divisi lain.
export const divisiKerja = (orang) =>
  [orang?.divisi, ...(orang?.divisi_tambahan || [])].filter(Boolean);

export const anggotaDivisi = (orang, divisiId) => divisiKerja(orang).includes(divisiId);
