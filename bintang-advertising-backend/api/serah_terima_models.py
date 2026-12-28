"""Serah terima SPK antar shift ("Serahkan ke Rekan") (2026-12-20, F1 approved).

Karyawan A (shift selesai) menitipkan SPK yang belum selesai ke rekan B
(satu divisi, shift lain). B wajib menekan Terima -- sebelum itu job tetap
milik A. Insentif dibagi lewat `services/serah_terima.py`: progres 0% job
pindah utuh, insentif per qty/m2 reuse `split_job.bagi_ke_operator`, flat
di-set manual prorata. Job bagian A yang ditutup (`JobBoard.diserahkan`)
TIDAK meneruskan pesanan -- lihat JobBoard.diserahkan & pemakaiannya di
services/spk.py / views/jobs.py. Dipisah dari JobBoard (X2: model besar
tidak diberi kolom baru, kecuali flag `diserahkan` yang ditambah langsung
di JobBoard karena dibaca luas oleh kode alur pesanan).
"""
from django.conf import settings
from django.db import models


class SerahTerimaJob(models.Model):
    class Status(models.TextChoices):
        MENUNGGU = 'menunggu', 'Menunggu diterima'
        DITERIMA = 'diterima', 'Diterima'
        DITOLAK = 'ditolak', 'Ditolak'
        DIBATALKAN = 'dibatalkan', 'Dibatalkan'

    job = models.ForeignKey('JobBoard', on_delete=models.CASCADE, related_name='serah_terima')
    dari = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='serah_terima_dikirim')
    ke = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='serah_terima_diterima')
    catatan = models.TextField(help_text='Progres, lokasi file, kendala -- wajib diisi A')
    # Progres saat diserahkan (0-100). Dasar pembagian insentif (lihat
    # services/serah_terima.py::bagi_insentif) -- 0 = job pindah utuh ke B.
    progres_persen = models.PositiveSmallIntegerField(default=0)
    # Qty yang sudah selesai dikerjakan A, kalau insentif job per qty/m2
    # (dipakai split_job.bagi_ke_operator alih-alih prorata manual).
    qty_selesai = models.DecimalField(max_digits=12, decimal_places=4, null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.MENUNGGU, db_index=True)
    alasan_tolak = models.TextField(blank=True, default='')
    # Job baru milik B hasil pemecahan (progres > 0, insentif per qty/m2
    # ATAU flat yang diprorata) -- kosong kalau job dipindah utuh (progres 0).
    job_baru = models.ForeignKey('JobBoard', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    dibuat_pada = models.DateTimeField(auto_now_add=True)
    direspon_pada = models.DateTimeField(null=True, blank=True)
    # K4: diisi sekali saat SPV/Kordiv sudah diberi tahu titipan belum direspons.
    spv_diberi_tahu_pada = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-dibuat_pada']
        constraints = [
            # Satu job hanya boleh punya SATU titipan yang masih menunggu
            # (desain §4: harus dibatalkan dulu sebelum menitipkan ulang).
            models.UniqueConstraint(
                fields=['job'], condition=models.Q(status='menunggu'),
                name='uniq_serah_terima_menunggu_per_job',
            ),
        ]

    def __str__(self):
        return f'{self.job_id}: {self.dari_id} -> {self.ke_id} ({self.status})'
