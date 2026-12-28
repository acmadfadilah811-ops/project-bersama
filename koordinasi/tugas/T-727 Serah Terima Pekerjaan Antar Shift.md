---
id: T-727
epik: "[[Agent Board]]"
status: review
agent: Claude
prioritas: tinggi
depends_on: []
created: 2026-12-20
---

# T-727 — Serah Terima Pekerjaan Antar Shift ("Serahkan ke Rekan")

## Scope

Implementasi [[Desain Serah Terima Pekerjaan Antar Shift]] (disetujui user 2026-12-20, F1 terpenuhi): model `SerahTerimaJob`, endpoint serahkan/terima/tolak/batalkan/alihkan, pembagian insentif (0% = pindah utuh; per qty/m² = reuse `split_job.bagi_ke_operator`; flat = set manual prorata), job `diserahkan` tidak meneruskan pesanan, validasi wajib-pilih saat Selesai Kerja (clock-out), notifikasi SPV 1 jam setelah shift B mulai.

## Konteks graph

Lihat ringkasan kondisi sekarang di §3 dokumen desain: `api/views/jobs.py` (`assign_staff`, `claim`, `bagi_operator`, `rekan_divisi`), `api/services/split_job.py`, `api/services/insentif_pekerjaan.py`, `api/insentif_models.py::InsentifPekerjaan`, `hr/views.py::ClockOutView`.

## Acceptance criteria

- [x] Model `SerahTerimaJob` + migration
- [x] Endpoint serahkan/terima/tolak/batalkan (job)
- [x] Endpoint alihkan (SPV/Kordiv, job yang sudah dipegang)
- [x] Pembagian insentif sesuai §6 desain (3 skenario + tes B3)
- [x] Job `diserahkan` tidak menggerakkan pesanan (tidak meneruskan tahap)
- [x] Clock-out ditolak bila ada job dipegang yang belum dipilih (serahkan/tetap pegang)
- [x] Notifikasi SPV 1 jam setelah shift B mulai (atau sejak titipan dibuat bila B sudah mulai kerja)
- [x] Authorization server-side (satu divisi, sudah Mulai Kerja, bukan diri sendiri)
- [ ] Tidak ada file melebihi 1000 baris
- [ ] `graphify update .` sudah dijalankan

## Hasil (2026-12-29)

**Backend:** model + migrasi `0195`, `services/serah_terima.py`, `views/serah_terima.py` (serahkan, terima, tolak, batalkan, alihkan, tetap pegang, keluar, tim), gerbang Selesai Kerja di `hr/views.py`, penolakan Teruskan untuk SPK `diserahkan`, riwayat pesanan, web push.

**Frontend:** `features/serah-terima/` (form Serahkan/Alihkan, panel Titipan dari Rekan, dialog Selesai Kerja, panel atasan).

**Perilaku yang perlu diketahui manager:**
- Server tidak punya penjadwal: notifikasi "belum direspons 1 jam" dan pembatalan otomatis (SPK batal/void) dijalankan saat ada yang membuka papan produksi / panel atasan.
- Progres > 0 tanpa aturan insentif per qty/m²: seluruh baris insentif dibagi menurut persen progres.
- Sesi foto StarFoto tidak bisa diserahkan lewat fitur ini (dan tidak menahan Selesai Kerja); Edit Foto hanya bisa diserahkan utuh (progres 0%).
- Belum dikerjakan: laporan produksi belum membedakan SPK `diserahkan` (pada pembagian menurut persen, qty tercatat di kedua SPK sehingga bisa terhitung dobel).

**Uji:** seluruh tes backend 2.284 (SQLite): 4 gagal; 2 diperbaiki (tes SPK POS di `hr/tests_staff_dashboard` kini memilih Tetap Pegang dulu sesuai K5, tes notifikasi tidak lagi bergantung jam), lalu `tests_serah_terima` + `tests_staff_dashboard` 26/26 lulus. 2 lainnya sudah gagal di `main` bersih (fa0a08d): `tests_machine_usage` (klik sejak servis) dan `tests_order_list_query` (N+1). Build Vite lulus. Uji browser lokal: tombol Serahkan, dialog Selesai Kerja, kirim titipan, Selesai Kerja sesudahnya. **Belum diuji di browser:** tombol Terima/Tolak dan panel atasan (terhenti di layar persetujuan lisensi); keduanya hanya teruji lewat API.

**Belum terpenuhi:** `graphify update .` (graphify tidak terpasang di mesin ini). Batas 1000 baris: file baru aman; `hr/views.py`, `api/views/orders.py`, `api/models.py` sudah di atas batas sebelum task ini (hanya ditambah beberapa baris).

## Catatan 2026-12-28 (penggabungan dengan T-729)
- `main` (bd5cc44) sudah ditarik; perubahan T-727 tetap belum di-commit. Cadangan sebelum tarik: `D:/marketing/backup-t727-20261228`.
- Migrasi dinomori ulang: `0195_serah_terima_job` (bergantung `0194_divisi_tambahan`).
- Aturan "satu divisi" ikut divisi tambahan lewat `split_job._operator_valid`. `tests_serah_terima` + `tests_divisi_tambahan` 25/25 lulus (SQLite). Status task tidak diubah.
