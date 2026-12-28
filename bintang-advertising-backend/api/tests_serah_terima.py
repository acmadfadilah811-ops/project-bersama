"""Serah Terima Pekerjaan Antar Shift (2026-12-20, F1 approved).

Lihat koordinasi/Desain Serah Terima Pekerjaan Antar Shift.md. Cek inti:
- Progres 0% -> job pindah utuh ke B, tidak dipecah.
- Insentif per qty/m2 -> reuse bagi_ke_operator, prorata benar.
- Insentif flat -> dipecah manual sesuai progres_persen, total tidak berubah.
- Job 'diserahkan' TIDAK meneruskan pesanan (order tidak jadi 'ready').
- Terima tanpa clock-in, beda divisi, diri sendiri, titipan ganda -> ditolak.
- Tolak -> job tetap milik A. Clock-out ditolak kalau ada job belum dipilih.
"""
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from api.insentif_models import InsentifProduk, JenisInsentif
from api.models import Divisi, JobBoard, Order, OrderItem, Product, TahapProses
from api.serah_terima_models import SerahTerimaJob
from hr.models import Absensi

User = get_user_model()


class SerahTerimaJobTestBase(APITestCase):
    def setUp(self):
        self.divisi = Divisi.objects.create(nama='Divisi Serah Terima')
        self.divisi_lain = Divisi.objects.create(nama='Divisi Serah Terima Lain')
        self.tahap = TahapProses.objects.create(nama='Tahap Serah Terima', divisi=self.divisi, urutan=1)

        self.a = User.objects.create_user(username='a_shift', password='pw12345', role='staff', divisi=self.divisi)
        self.b = User.objects.create_user(username='b_shift', password='pw12345', role='staff', divisi=self.divisi)
        self.c_divisi_lain = User.objects.create_user(
            username='c_divisi_lain', password='pw12345', role='staff', divisi=self.divisi_lain,
        )
        self.spv = User.objects.create_user(username='spv_shift', password='pw12345', role='spv', divisi=self.divisi)

        today = timezone.localdate()
        for u in (self.a, self.b, self.c_divisi_lain, self.spv):
            Absensi.objects.create(staff=u, tanggal=today, jam_masuk=timezone.now())

        self.order = Order.objects.create(id='ORD-SERAH-1', nomor_wa='08133333333', nama='Pelanggan Serah')
        self.product = Product.objects.create(nama='Produk Serah Terima')
        self.item = OrderItem.objects.create(
            order=self.order, jenis_produk='Produk Serah Terima', product=self.product, qty=100, harga_jual=1000000,
        )
        self.job = JobBoard.objects.create(
            order_item=self.item, tahap=self.tahap, pic_staff=self.a, status_pekerjaan='dikerjakan',
            waktu_mulai=timezone.now(), insentif=20000,
        )

    def _login(self, user):
        self.client.force_authenticate(user=user)

    def _serahkan(self, job=None, ke=None, catatan='Progres sampai sini, file di folder bersama', progres=0, qty=None):
        self._login(self.a)
        data = {'ke_id': (ke or self.b).id, 'catatan': catatan, 'progres_persen': progres}
        if qty is not None:
            data['qty_selesai'] = str(qty)
        return self.client.post(reverse('serahkan_job', args=[(job or self.job).id]), data, secure=True)


class ProgresNolTests(SerahTerimaJobTestBase):
    def test_pindah_utuh_tanpa_pecah(self):
        res = self._serahkan(progres=0)
        self.assertEqual(res.status_code, 201, res.data)
        titipan_id = res.data['id']

        self._login(self.b)
        terima = self.client.post(reverse('serah-terima-terima', args=[titipan_id]), secure=True)
        self.assertEqual(terima.status_code, 200, terima.data)

        self.job.refresh_from_db()
        self.assertEqual(self.job.pic_staff_id, self.b.id)
        self.assertEqual(self.job.insentif, 20000)  # 100% ke B, tidak dipecah
        self.assertFalse(self.job.diserahkan)
        self.assertEqual(JobBoard.objects.filter(order_item=self.item).count(), 1)  # tidak ada job baru


class ProgresQtyTests(SerahTerimaJobTestBase):
    def setUp(self):
        super().setUp()
        # self.job dibuat dengan insentif=20000 literal di base setUp -- signal
        # JobBoard menjadikannya baris manual (lihat insentif_models.py). Buang
        # dulu supaya total job murni dari aturan per-qty di bawah (skenario
        # realistis: SPK per-qty TIDAK punya override manual).
        from api.services import insentif_pekerjaan
        insentif_pekerjaan.set_baris_manual(self.job, 0)
        InsentifProduk.objects.create(
            product=self.product, divisi=self.divisi, cara_hitung=InsentifProduk.CARA_QTY, nominal=200,
        )
        insentif_pekerjaan.terapkan_otomatis(self.job)  # job.insentif -> qty(100)*200 = 20000
        self.job.refresh_from_db()

    def test_prorata_qty_benar(self):
        res = self._serahkan(progres=40, qty=40)
        self.assertEqual(res.status_code, 201, res.data)
        titipan_id = res.data['id']

        self._login(self.b)
        terima = self.client.post(reverse('serah-terima-terima', args=[titipan_id]), secure=True)
        self.assertEqual(terima.status_code, 200, terima.data)

        self.job.refresh_from_db()
        self.assertTrue(self.job.diserahkan)
        self.assertEqual(self.job.status_pekerjaan, 'selesai')
        self.assertEqual(self.job.qty_dikerjakan, Decimal('40'))
        self.assertEqual(self.job.insentif, 8000)  # 40 * 200

        job_baru = JobBoard.objects.get(order_item=self.item, pic_staff=self.b)
        self.assertEqual(job_baru.status_pekerjaan, 'antrean')
        self.assertEqual(job_baru.qty_dikerjakan, Decimal('60'))
        self.assertEqual(job_baru.insentif, 12000)  # 60 * 200
        self.assertEqual(self.job.insentif + job_baru.insentif, 20000)

    def test_job_diserahkan_tidak_meneruskan_pesanan(self):
        """Job A 'selesai' (diserahkan) tidak boleh membuat order jadi 'ready'
        selama job_baru B masih aktif -- harus benar2 lewat alur normal."""
        res = self._serahkan(progres=40, qty=40)
        titipan_id = res.data['id']
        self._login(self.b)
        self.client.post(reverse('serah-terima-terima', args=[titipan_id]), secure=True)

        self.order.refresh_from_db()
        self.assertNotEqual(self.order.status_global, 'ready')

        # B menyelesaikan job_baru lewat alur normal -> BARU order jadi ready
        job_baru = JobBoard.objects.get(order_item=self.item, pic_staff=self.b)
        mulai = self.client.patch(
            reverse('job-detail', args=[job_baru.id]), {'status_pekerjaan': 'dikerjakan'}, secure=True,
        )
        self.assertEqual(mulai.status_code, 200, mulai.data)
        res2 = self.client.patch(
            reverse('job-detail', args=[job_baru.id]), {'status_pekerjaan': 'selesai'}, secure=True,
        )
        self.assertEqual(res2.status_code, 200, res2.data)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status_global, 'ready')


class ProgresFlatTests(SerahTerimaJobTestBase):
    def setUp(self):
        super().setUp()
        # Tidak ada InsentifProduk per qty/m2 -- tapi JenisInsentif aktif di
        # divisi ini membuat bisa_dibagi_qty() False (ada aturan dobel-risk).
        jenis = JenisInsentif.objects.create(nama='Insentif Flat Divisi', nominal_default=20000, aktif=True)
        jenis.divisi.set([self.divisi])

    def test_insentif_flat_dibagi_manual_sesuai_progres(self):
        from api.services.insentif_pekerjaan import bisa_dibagi_qty
        self.assertFalse(bisa_dibagi_qty(self.job))

        res = self._serahkan(progres=40)
        self.assertEqual(res.status_code, 201, res.data)
        titipan_id = res.data['id']

        self._login(self.b)
        terima = self.client.post(reverse('serah-terima-terima', args=[titipan_id]), secure=True)
        self.assertEqual(terima.status_code, 200, terima.data)

        self.job.refresh_from_db()
        self.assertTrue(self.job.diserahkan)
        self.assertEqual(self.job.insentif, 8000)  # 40% dari 20000

        job_baru = JobBoard.objects.get(order_item=self.item, pic_staff=self.b)
        self.assertEqual(job_baru.insentif, 12000)  # sisanya
        self.assertEqual(self.job.insentif + job_baru.insentif, 20000)  # total tidak berubah


class ValidasiTests(SerahTerimaJobTestBase):
    def test_belum_clock_in_tidak_bisa_terima(self):
        res = self._serahkan(progres=0)
        titipan_id = res.data['id']
        Absensi.objects.filter(staff=self.b).delete()

        self._login(self.b)
        terima = self.client.post(reverse('serah-terima-terima', args=[titipan_id]), secure=True)
        self.assertEqual(terima.status_code, 403)
        self.job.refresh_from_db()
        self.assertEqual(self.job.pic_staff_id, self.a.id)

    def test_beda_divisi_ditolak(self):
        res = self._serahkan(ke=self.c_divisi_lain, progres=0)
        self.assertEqual(res.status_code, 400)
        self.assertFalse(SerahTerimaJob.objects.exists())

    def test_diri_sendiri_ditolak(self):
        res = self._serahkan(ke=self.a, progres=0)
        self.assertEqual(res.status_code, 400)

    def test_titipan_ganda_ditolak(self):
        self._serahkan(progres=0)
        res = self._serahkan(progres=0)
        self.assertEqual(res.status_code, 400)
        self.assertIn('menunggu', str(res.data))

    def test_catatan_wajib(self):
        res = self._serahkan(catatan='   ', progres=0)
        self.assertEqual(res.status_code, 400)

    def test_tolak_job_tetap_milik_a(self):
        res = self._serahkan(progres=0)
        titipan_id = res.data['id']
        self._login(self.b)
        tolak = self.client.post(reverse('serah-terima-tolak', args=[titipan_id]), {'alasan': 'Sedang sibuk'}, secure=True)
        self.assertEqual(tolak.status_code, 200)
        self.job.refresh_from_db()
        self.assertEqual(self.job.pic_staff_id, self.a.id)
        self.assertEqual(SerahTerimaJob.objects.get(pk=titipan_id).status, 'ditolak')

    def test_batalkan_hanya_pengirim(self):
        res = self._serahkan(progres=0)
        titipan_id = res.data['id']
        self._login(self.b)
        res2 = self.client.post(reverse('serah-terima-batalkan', args=[titipan_id]), secure=True)
        self.assertEqual(res2.status_code, 400)
        self._login(self.a)
        res3 = self.client.post(reverse('serah-terima-batalkan', args=[titipan_id]), secure=True)
        self.assertEqual(res3.status_code, 200)


class ClockOutGateTests(SerahTerimaJobTestBase):
    def test_clock_out_ditolak_jika_ada_job_belum_dipilih(self):
        self._login(self.a)
        res = self.client.post(reverse('clock_out'), secure=True)
        self.assertEqual(res.status_code, 400)
        self.assertIn('jobs_belum_dipilih', res.data)

    def test_clock_out_lolos_setelah_tetap_pegang(self):
        self._login(self.a)
        res = self.client.post(reverse('tetap_pegang_job', args=[self.job.id]), secure=True)
        self.assertEqual(res.status_code, 200)
        res2 = self.client.post(reverse('clock_out'), secure=True)
        self.assertEqual(res2.status_code, 200, res2.data)

    def test_clock_out_lolos_setelah_menyerahkan(self):
        self._serahkan(progres=0)
        self._login(self.a)
        res = self.client.post(reverse('clock_out'), secure=True)
        self.assertEqual(res.status_code, 200, res.data)


class AlihkanTests(SerahTerimaJobTestBase):
    def test_spv_mengalihkan_job_dipegang(self):
        self._login(self.spv)
        res = self.client.post(
            reverse('alihkan_job', args=[self.job.id]), {'ke_id': self.b.id, 'alasan': 'A sakit mendadak'}, secure=True,
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.job.refresh_from_db()
        self.assertEqual(self.job.pic_staff_id, self.b.id)

    def test_staff_biasa_tidak_bisa_alihkan(self):
        self._login(self.b)
        res = self.client.post(
            reverse('alihkan_job', args=[self.job.id]), {'ke_id': self.b.id, 'alasan': 'Coba-coba'}, secure=True,
        )
        self.assertEqual(res.status_code, 403)


class TambahanTests(SerahTerimaJobTestBase):
    def _terima(self, titipan_id):
        self._login(self.b)
        return self.client.post(reverse('serah-terima-terima', args=[titipan_id]), secure=True)

    def test_tanpa_aturan_qty_dibagi_sesuai_progres(self):
        # Hanya insentif manual (tanpa aturan per qty): A 40% + B 60% = total tetap.
        self.assertEqual(self._terima(self._serahkan(progres=40).data['id']).status_code, 200)
        self.job.refresh_from_db()
        job_baru = JobBoard.objects.get(order_item=self.item, pic_staff=self.b)
        self.assertEqual((self.job.insentif, job_baru.insentif), (8000, 12000))

    def test_job_diserahkan_tidak_bisa_diteruskan(self):
        self._terima(self._serahkan(progres=40).data['id'])
        self._login(self.a)
        res = self.client.post(reverse('forward_job', args=[self.job.id]), {'aksi': 'selesai'}, secure=True)
        self.assertEqual(res.status_code, 400)

    def test_spk_batal_titipan_ikut_dibatalkan(self):
        titipan_id = self._serahkan(progres=0).data['id']
        JobBoard.objects.filter(pk=self.job.pk).update(status_pekerjaan='batal')
        self._login(self.b)
        res = self.client.get(reverse('serah-terima-list'), secure=True)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(SerahTerimaJob.objects.get(pk=titipan_id).status, 'dibatalkan')

    def test_spk_gagal_tidak_bisa_diserahkan(self):
        JobBoard.objects.filter(pk=self.job.pk).update(status_pekerjaan='gagal')
        self.assertEqual(self._serahkan(progres=0).status_code, 400)

    def test_riwayat_pesanan_tercatat(self):
        self._terima(self._serahkan(progres=0).data['id'])
        self.assertEqual(
            sorted(self.order.activity_logs.filter(tindakan__startswith='SERAH').values_list('tindakan', flat=True)),
            ['SERAH_AJUKAN', 'SERAH_TERIMA'],
        )

    @patch('api.services.serah_terima.BATAS_NOTIFIKASI_SPV_JAM', 0)
    @patch('api.services.serah_terima.kirim_ke_user')
    def test_spv_diberi_tahu_sekali_setelah_lewat_batas(self, kirim):
        titipan_id = self._serahkan(progres=0).data['id']
        kirim.reset_mock()
        self._login(self.b)
        self.client.get(reverse('serah-terima-list'), secure=True)
        self.client.get(reverse('serah-terima-list'), secure=True)
        self.assertEqual(kirim.call_count, 1)
        self.assertEqual(kirim.call_args[0][0], [self.spv])

    def test_formulir_dan_papan_tim(self):
        self._login(self.a)
        res = self.client.get(reverse('serahkan_job', args=[self.job.id]), secure=True)
        self.assertEqual([r['id'] for r in res.data['rekan']], [self.b.id])
        self.assertEqual(self.client.get(reverse('serah-terima-tim'), secure=True).status_code, 403)
        self._login(self.c_divisi_lain)
        self.assertEqual(self.client.get(reverse('serahkan_job', args=[self.job.id]), secure=True).status_code, 403)
        self.b.atasan = self.spv
        self.b.save()
        User.objects.filter(pk=self.a.pk).update(atasan=self.spv)
        self._login(self.spv)
        res = self.client.get(reverse('serah-terima-tim'), secure=True)
        self.assertEqual([j['id'] for j in res.data['dipegang']], [self.job.id])

    def test_penolakan_lama_hilang_setelah_ada_titipan_baru(self):
        titipan_id = self._serahkan(progres=0).data['id']
        self._login(self.b)
        self.client.post(reverse('serah-terima-tolak', args=[titipan_id]), {'alasan': 'sibuk'}, secure=True)
        User.objects.filter(pk__in=[self.a.pk, self.b.pk]).update(atasan=self.spv)
        self._login(self.spv)
        url = reverse('serah-terima-tim')
        self.assertEqual(len(self.client.get(url, secure=True).data['titipan']), 1)
        for ke in (self.b, self.a):  # dialihkan lalu dikembalikan ke pengirim awal
            self.client.post(reverse('alihkan_job', args=[self.job.id]), {'ke_id': ke.id, 'alasan': 'x'}, secure=True)
        self.assertEqual(self.client.get(url, secure=True).data['titipan'], [])
