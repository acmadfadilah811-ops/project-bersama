"""Divisi tambahan (2026-12-28): satu staff bisa mengerjakan pekerjaan beberapa divisi."""
from django.utils import timezone

from hr.models import Absensi

from .models import Divisi, JobBoard, Order, OrderItem, UnitBisnis
from .starfoto_models import PesananFoto
from .tests_starfoto import _Dasar


class DivisiTambahanTests(_Dasar):
    def _rangkap(self, user, *tahap):
        user.divisi_tambahan.set([t.divisi for t in tahap])

    def _job_edit(self):
        order = Order.objects.create(nama='Uji', nomor_wa='081200000000')
        item = OrderItem.objects.create(order=order, jenis_produk='Edit foto', qty=1)
        return JobBoard.objects.create(order_item=item, tahap=self.t_edit, status_pekerjaan='antrean')

    def test_tanpa_divisi_tambahan_tidak_bisa_klaim_divisi_lain(self):
        job = self._job_edit()
        self.client.force_authenticate(self.foto)
        self.assertEqual(self.client.post(f'/api/jobs/{job.id}/claim/').status_code, 404)

    def test_fotografer_rangkap_bisa_melihat_dan_klaim_edit(self):
        self._rangkap(self.foto, self.t_edit, self.t_cetak)
        job = self._job_edit()
        self.client.force_authenticate(self.foto)
        res = self.client.post(f'/api/jobs/{job.id}/claim/')
        self.assertEqual(res.status_code, 200, res.content)
        job.refresh_from_db()
        self.assertEqual(job.pic_staff_id, self.foto.id)

    def test_menu_edit_mengikuti_divisi_tambahan(self):
        self.client.force_authenticate(self.foto)
        data = self.client.get('/api/starfoto/pengaturan/').json()
        self.assertFalse(data['menu_edit_foto'])
        self._rangkap(self.foto, self.t_edit)
        data = self.client.get('/api/starfoto/pengaturan/').json()
        self.assertTrue(data['menu_edit_foto'])
        self.assertTrue(data['menu_sesi_foto'])

    def test_editor_rangkap_bisa_ditunjuk_sebagai_fotografer(self):
        self._rangkap(self.editor, self.t_sesi)
        res = self._checkout(fotografer_id=self.editor.id)
        self.assertEqual(res.status_code, 201, res.content)
        sesi = PesananFoto.objects.get(order_id=res.json()['id']).sesi.get()
        self.assertEqual(sesi.fotografer_id, self.editor.id)

    def test_rekan_divisi_menyertakan_perangkap(self):
        self._rangkap(self.foto, self.t_edit)
        job = self._job_edit()
        job.pic_staff = self.editor
        job.save()
        self.client.force_authenticate(self.editor)
        nama = [r['username'] for r in self.client.get(f'/api/jobs/{job.id}/rekan-divisi/').json()]
        self.assertIn(self.foto.username, nama)

    def test_akun_login_menerima_divisi_tambahannya(self):
        self._rangkap(self.foto, self.t_edit)
        self.client.force_authenticate(self.foto)
        self.assertEqual(self.client.get('/api/users/me/').json()['divisi_tambahan'], [self.t_edit.divisi_id])

    def test_staff_tidak_bisa_menambah_divisinya_sendiri(self):
        self.client.force_authenticate(self.foto)
        res = self.client.patch('/api/users/me/', {'divisi_tambahan': [self.t_edit.divisi_id]}, format='json')
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(list(self.foto.divisi_tambahan.all()), [])

    def test_admin_mengatur_dan_mengosongkan_lewat_formdata(self):
        from django.contrib.auth import get_user_model
        admin = get_user_model().objects.create_user(username='adm', password='x', role='admin')
        self.client.force_authenticate(admin)
        url = f'/api/users/{self.foto.id}/'
        res = self.client.patch(url, {
            'divisi_tambahan': [self.t_edit.divisi_id, self.t_cetak.divisi_id, self.t_sesi.divisi_id],
        }, format='multipart')
        self.assertEqual(res.status_code, 200, res.content)
        # Divisi utama tidak disimpan ganda sebagai tambahan.
        self.assertEqual(sorted(res.json()['divisi_tambahan']), sorted([self.t_edit.divisi_id, self.t_cetak.divisi_id]))
        res = self.client.patch(url, {'status_karyawan': 'aktif'}, format='multipart')
        self.assertEqual(len(res.json()['divisi_tambahan']), 2)
        res = self.client.patch(url, {'divisi_tambahan': ''}, format='multipart')
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(res.json()['divisi_tambahan'], [])

    def test_divisi_unit_bisnis_lain_ditolak(self):
        from django.contrib.auth import get_user_model
        admin = get_user_model().objects.create_user(username='adm', password='x', role='admin')
        self.foto.unit_bisnis = self.unit
        self.foto.save()
        adv = UnitBisnis.objects.create(nama='Unit Lain')
        div = Divisi.objects.create(nama='Cetak Lain', unit_bisnis=adv)
        self.client.force_authenticate(admin)
        res = self.client.patch(f'/api/users/{self.foto.id}/', {'divisi_tambahan': [div.id]}, format='json')
        self.assertEqual(res.status_code, 400, res.content)
