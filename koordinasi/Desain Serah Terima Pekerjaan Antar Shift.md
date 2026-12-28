---
tags: [koordinasi, desain, produksi, papan-kerja, insentif, shift]
created: 2026-12-20
status: disetujui
disetujui_oleh: Achmad Fadilah
disetujui_pada: 2026-12-20
---

# Desain: Serah Terima Pekerjaan Antar Shift ("Serahkan ke Rekan")

> **Disetujui 2026-12-20.** Boleh mulai koding mengikuti desain ini (Aturan Engineering F1 terpenuhi).

## 1. Tujuan
Dalam satu divisi ada karyawan dengan shift berbeda. Karyawan A yang shift-nya selesai bisa **menitipkan SPK yang belum selesai** ke rekan B di shift berikutnya: pekerjaan tidak menggantung, catatan progres ikut pindah, dan **insentif dibagi adil**.

## 2. Keputusan user (2026-12-20)
| # | Keputusan |
|---|---|
| K1 | Hanya ke rekan **satu divisi** (sama dengan aturan Klaim) |
| K2 | Penerima **wajib menekan Terima**; sebelum diterima, job tetap milik pengirim |
| K3 | **Insentif dibagi** antara pengirim dan penerima |
| K4 | Titipan belum diterima **1 jam setelah shift B mulai** → SPV/Kordiv diberi tahu |
| K5 | Saat Selesai Kerja, pemegang SPK **wajib memilih** per SPK: serahkan ke rekan / tetap pegang |

## 3. Kondisi sekarang (dicek di kode 2026-12-20)
- **Bagi Operator** (`POST /jobs/{id}/bagi-operator/`, `services/split_job.py`): staff yang job-nya `dikerjakan` memindahkan **sebagian qty** ke rekan satu divisi → job asal menyusut, `JobBoard` baru (tahap & sumber sama, `antrean`) untuk rekan; insentif per qty/m² diprorata (`insentif_pekerjaan.resinkron_qty`). **Ditolak** untuk insentif flat/persen (`bisa_dibagi_qty`).
- **Tugaskan Staff** (`assign-staff`) SPV/Kordiv hanya untuk job **tanpa** `pic_staff`.
- Insentif = baris `InsentifPekerjaan` per job; `JobBoard.insentif` = jumlahnya, dibaca timecard/slip gaji/kinerja HR **per `pic_staff` job**. Terkunci setelah job `selesai`.
- Semua aksi job butuh `IsClockedIn` (sudah Mulai Kerja).
- Belum ada: lepas/serahkan seluruh job oleh staff, catatan serah terima, konfirmasi penerima, pengingat saat Selesai Kerja.

**Prinsip:** pembagian insentif = **memecah job** (pola Bagi Operator), karena laporan gaji membaca insentif per pemegang job. Tidak ada tabel insentif kedua.

## 4. Data baru (usulan)
**SerahTerimaJob**
- `job` (FK JobBoard asal), `dari` (FK user), `ke` (FK user), `catatan` (wajib), `progres_persen` (0–100), `qty_selesai` (opsional, untuk insentif per qty)
- `status`: `menunggu` → `diterima` | `ditolak` | `dibatalkan` | `kedaluwarsa`
- `dibuat_pada`, `direspon_pada`, `alasan_tolak`, `job_baru` (FK JobBoard hasil pecahan, bila ada)
- Satu job hanya boleh punya **satu** serah terima `menunggu`.

**JobBoard**: tambah `diserahkan` (bool) — job bagian pengirim yang ditutup karena serah terima. Job ini **tidak** menggerakkan pesanan ke tahap berikutnya (lihat §7).

## 5. Alur
```
A (job antrean/dikerjakan) ──► Serahkan ke Rekan: pilih B (satu divisi), catatan, progres %
                                   │  SerahTerimaJob = menunggu, job tetap milik A
B (sudah Mulai Kerja) ── Titipan dari Rekan ──┬─ Terima ─► §6 pembagian, job pindah/terpecah
                                              └─ Tolak (alasan) ─► kembali ke A, SPV diberi tahu
Belum direspons 1 jam setelah B Mulai Kerja ─► SPV/Kordiv diberi tahu (bisa Alihkan); titipan tetap menunggu
A boleh Batalkan selama masih menunggu.
```
**Wajib memilih saat Selesai Kerja (K5):** bila A masih memegang job `antrean`/`dikerjakan`, Selesai Kerja **ditolak** sampai setiap SPK diberi pilihan: *Serahkan ke rekan* (membuat titipan) atau *Tetap pegang* (lanjut shift A berikutnya, alasan singkat opsional). Job ber-deadline hari ini ditandai merah. Validasi di API `clock-out` (bukan hanya dialog di UI).

**Kapan "shift B mulai" (K4):** jam **Mulai Kerja** B hari itu (`Absensi.jam_masuk`, sumber yang sama dengan absensi). Notifikasi SPV = 1 jam setelahnya bila titipan masih `menunggu`. Bila titipan dibuat setelah B sudah Mulai Kerja, hitungan 1 jam dimulai dari waktu titipan dibuat. Bila B tidak Mulai Kerja hari itu (libur/izin), SPV diberi tahu saat batas absen hari itu lewat.

**SPV/Kordiv — Alihkan** (A tidak sempat menyerahkan: sakit/lupa): perluasan `assign-staff` untuk job yang sudah punya pemegang, **alasan wajib**, staff tujuan satu divisi. Pembagian insentif mengikuti §6 dengan progres yang diisi SPV.

## 6. Pembagian insentif (inti F1)
Contoh insentif job Rp 20.000.

| Kondisi saat B menekan Terima | Yang terjadi | Insentif |
|---|---|---|
| **Progres 0%** (belum dikerjakan) | `pic_staff` job dipindah ke B, tidak dipecah | 100% B (Rp 20.000) |
| **Sebagian, insentif per qty/m²** (mis. 40 dari 100 pcs) | Pakai **Bagi Operator** yang ada: job A = 40 pcs ditutup `diserahkan`, job baru B = 60 pcs | Prorata otomatis: A Rp 8.000, B Rp 12.000 |
| **Sebagian, insentif flat/persen** (mis. progres 40%) | Job A ditutup `diserahkan`; job baru B untuk sisa pekerjaan | Baris insentif di-set manual sesuai progres: A 40% = Rp 8.000, B 60% = Rp 12.000. Total tetap Rp 20.000 |

Aturan:
- **Total insentif tidak berubah**; hanya dibagi. Pembulatan: sisa rupiah masuk ke B.
- Progres % diisi **A**, terlihat oleh **B** sebelum Terima. Menekan Terima = **B setuju** dengan angka itu. Tidak setuju → **Tolak** dengan alasan → SPV/Kordiv menetapkan progres lalu Alihkan.
- Pembagian terjadi **saat Terima** (sebelum job selesai), jadi tidak melanggar kunci insentif setelah `selesai`.
- Owner/Manager tetap bisa mengoreksi nominal lewat fitur edit insentif yang ada **selama job belum selesai**.

## 7. Edge case
| Kasus | Penanganan |
|---|---|
| Job A ditutup `diserahkan` | **Tidak** dihitung sebagai tahap selesai: tidak meneruskan pesanan, tidak memicu Siap Diambil. Hanya job B yang menggerakkan pesanan |
| B belum Mulai Kerja | Tidak bisa Terima (`IsClockedIn`); titipan tetap menunggu |
| B beda divisi / bukan staff | Ditolak di API |
| Menyerahkan ke diri sendiri | Ditolak |
| Dua serah terima untuk job yang sama | Ditolak; harus batalkan yang lama |
| A pulang sebelum B menerima | Boleh (pilihan *Serahkan* sudah memenuhi K5). Job tetap tercatat milik A sampai diterima |
| Selesai Kerja dengan SPK yang belum dipilih | Ditolak API dengan daftar SPK yang belum dipilih |
| "Tetap pegang" berulang tanpa progres | Terlihat di Ringkasan Tim (SPK dipegang > 1 shift) untuk SPV |
| Job dengan pemakaian mesin/bahan yang sudah dicatat A | Tetap di job A (riwayat tidak pindah); B mencatat pemakaiannya sendiri |
| Job `gagal` / kendala mesin | Tidak bisa diserahkan; tandai Gagal dulu (aturan yang ada) |
| Pesanan di-void saat titipan menunggu | Titipan otomatis `dibatalkan` |
| Komplain hasil | Log pesanan mencatat siapa menyerahkan, ke siapa, kapan, catatan, progres |

## 8. Layar
- **Kartu SPK (Pekerjaan Saya):** tombol *Serahkan ke Rekan* → modal: pilih rekan (endpoint `rekan-divisi` yang ada), catatan wajib, progres % (atau qty selesai untuk insentif per qty), pratinjau pembagian insentif.
- **Papan Kerja B:** bagian **Titipan dari Rekan** (badge jumlah) → detail catatan + pembagian insentif → *Terima* / *Tolak*.
- **Dialog Selesai Kerja:** daftar job yang masih dipegang + tombol serahkan.
- **Ringkasan Tim (SPV/Kordiv):** titipan menunggu/kedaluwarsa + tombol *Alihkan*.

## 9. Tes wajib (B3)
- Progres 0% → pindah utuh, insentif 100% B, tidak ada job baru.
- Per qty → hasil sama dengan Bagi Operator (prorata, tidak dobel).
- Flat 40% → A 8.000 + B 12.000 = 20.000; pembulatan ke B.
- Job `diserahkan` tidak meneruskan pesanan / tidak memicu Siap Diambil.
- Terima tanpa Mulai Kerja, beda divisi, diri sendiri, serah terima ganda → ditolak.
- Tolak → job tetap milik A, SPV dinotifikasi.
- Notifikasi SPV tepat 1 jam setelah B Mulai Kerja (dan dari waktu titipan bila dibuat belakangan); B libur → saat batas absen lewat.
- Selesai Kerja ditolak bila ada SPK dipegang yang belum dipilih; lolos setelah semua dipilih.
- Slip gaji/timecard membaca insentif A dan B sesuai pembagian.
- Tes `split_job` & insentif yang ada tetap lulus.

## 10. Pertanyaan terbuka
Tidak ada (K1–K5 sudah diputuskan user 2026-12-20). Siap ditinjau untuk persetujuan F1.
