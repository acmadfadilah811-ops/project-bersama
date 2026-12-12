"""Gerbang absensi HR (2026-09-29): staff wajib absen masuk di HR sebelum
bisa login/memakai Bintang. Panggilan ke HR di-mock (_tanya_hr)."""

from unittest import mock

from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from hr.models import Absensi

from .models import CustomUser

TANYA = 'api.services.absensi_hr_gate._tanya_hr'


def jawab(status):
    return {'applicable': True, 'status': status, 'jam_masuk': '08:00:00', 'jam_pulang': '17:00:00'}


@override_settings(ABSENSI_HR_GATE_AKTIF=True, SECURE_SSL_REDIRECT=False)
class GerbangAbsensiHRTest(APITestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.staff = CustomUser.objects.create_user(
            username='staff.absen', password='Rahasia123!', role='staff', hr_employee_id=501, email='staff.absen@uji.local',
        )
        self.owner = CustomUser.objects.create_user(username='owner.absen', password='Rahasia123!', role='owner', email='owner.absen@uji.local')

    def _login(self, username):
        return self.client.post('/api/auth/login/', {'email': f'{username}@uji.local', 'password': 'Rahasia123!'}, secure=True)

    def test_login_ditolak_kalau_belum_absen(self):
        with mock.patch(TANYA, return_value=jawab('belum')):
            res = self._login('staff.absen')
        self.assertEqual(res.status_code, 403)
        self.assertEqual(res.data['code'], 'belum_absen_hr')
        self.assertIn('belum absen masuk', res.data['detail'])

    def test_login_ditolak_kalau_sudah_pulang(self):
        with mock.patch(TANYA, return_value=jawab('pulang')):
            res = self._login('staff.absen')
        self.assertEqual(res.status_code, 403)
        self.assertEqual(res.data['status_absen'], 'pulang')

    def test_login_boleh_kalau_sudah_masuk(self):
        with mock.patch(TANYA, return_value=jawab('masuk')):
            res = self._login('staff.absen')
        self.assertEqual(res.status_code, 200)
        self.assertIn('access', res.data)

    def test_owner_bebas_tanpa_tanya_hr(self):
        with mock.patch(TANYA) as tanya:
            res = self._login('owner.absen')
        self.assertEqual(res.status_code, 200)
        tanya.assert_not_called()

    def test_manager_masuk_erp_tanpa_absen(self):
        CustomUser.objects.create_user(
            username='manager.absen', password='Rahasia123!', role='manager', email='manager.absen@uji.local',
        )
        with mock.patch(TANYA) as tanya:
            res = self._login('manager.absen')
            self.assertEqual(res.status_code, 200)
            me = self.client.get('/api/users/me/', HTTP_AUTHORIZATION=f"Bearer {res.data['access']}", secure=True)
        self.assertEqual(me.status_code, 200)
        tanya.assert_not_called()

    def test_token_lama_ditolak_setelah_absen_pulang(self):
        self.client.force_authenticate(user=None)
        with mock.patch(TANYA, return_value=jawab('masuk')):
            akses = self._login('staff.absen').data['access']
        cache.clear()
        with mock.patch(TANYA, return_value=jawab('pulang')):
            res = self.client.get('/api/users/me/', HTTP_AUTHORIZATION=f'Bearer {akses}', secure=True)
        self.assertEqual(res.status_code, 403)
        self.assertEqual(res.data['code'], 'belum_absen_hr')

    def test_logout_tetap_bisa_walau_terkunci(self):
        with mock.patch(TANYA, return_value=jawab('masuk')):
            data = self._login('staff.absen').data
        cache.clear()
        with mock.patch(TANYA, return_value=jawab('pulang')):
            res = self.client.post(
                '/api/auth/logout/', {'refresh': data['refresh']},
                HTTP_AUTHORIZATION=f"Bearer {data['access']}", secure=True,
            )
        self.assertNotEqual(res.status_code, 403)

    def test_hr_tidak_bisa_dihubungi_fail_open(self):
        with mock.patch(TANYA, return_value=None):
            res = self._login('staff.absen')
        self.assertEqual(res.status_code, 200)

    def test_akun_belum_terhubung_hr_ditolak(self):
        CustomUser.objects.create_user(username='kasir.lepas', password='Rahasia123!', role='kasir', email='kasir.lepas@uji.local')
        with mock.patch(TANYA) as tanya:
            res = self._login('kasir.lepas')
        self.assertEqual(res.status_code, 403)
        self.assertEqual(res.data['status_absen'], 'tidak_terhubung')
        tanya.assert_not_called()

    def test_dibuka_manajer_boleh_walau_belum_absen(self):
        Absensi.objects.create(staff=self.staff, tanggal=timezone.localdate(), workspace_unlocked=True)
        with mock.patch(TANYA, return_value=jawab('belum')):
            res = self._login('staff.absen')
        self.assertEqual(res.status_code, 200)

    def test_status_masuk_dicache_status_terkunci_tidak(self):
        with mock.patch(TANYA, return_value=jawab('belum')) as tanya:
            self._login('staff.absen')
            self._login('staff.absen')
        self.assertEqual(tanya.call_count, 2)


class GerbangMatiTest(APITestCase):
    """Saklar mati (default, dan selalu mati saat tes lain) -> perilaku lama."""

    def test_login_tanpa_tanya_hr(self):
        CustomUser.objects.create_user(username='staff.lama', password='Rahasia123!', role='staff', email='staff.lama@uji.local')
        with mock.patch(TANYA) as tanya:
            res = self.client.post(
                '/api/auth/login/', {'email': 'staff.lama@uji.local', 'password': 'Rahasia123!'}, secure=True,
            )
        self.assertEqual(res.status_code, 200)
        tanya.assert_not_called()


@override_settings(ABSENSI_HR_GATE_AKTIF=True, SECURE_SSL_REDIRECT=False)
class GerbangKasirTutupShiftTest(APITestCase):
    """Kasir yang sudah absen pulang tapi shiftnya terbuka hanya boleh menutup shift (2026-11-02)."""

    def setUp(self):
        from .models import SaldoKasHarian

        cache.clear()
        self.addCleanup(cache.clear)
        self.kasir = CustomUser.objects.create_user(
            username='kasir.absen', password='Rahasia123!', role='kasir', hr_employee_id=502, email='kasir.absen@uji.local',
        )
        self.shift = SaldoKasHarian.objects.create(
            kasir=self.kasir, shift='Shift Uji', kas_awal=100000, waktu_buka=timezone.now(),
        )

    def _login(self):
        return self.client.post('/api/auth/login/', {'email': 'kasir.absen@uji.local', 'password': 'Rahasia123!'}, secure=True)

    def test_kasir_belum_absen_tetap_ditolak(self):
        with mock.patch(TANYA, return_value=jawab('belum')):
            self.assertEqual(self._login().status_code, 403)

    def test_kasir_pulang_dengan_shift_terbuka_boleh_masuk_untuk_tutup_shift(self):
        with mock.patch(TANYA, return_value=jawab('pulang')):
            res = self._login()
            self.assertEqual(res.status_code, 200, res.content)
            auth = {'HTTP_AUTHORIZATION': f"Bearer {res.data['access']}"}
            self.assertEqual(self.client.get('/api/users/me/', secure=True, **auth).status_code, 200)
            # Transaksi baru ditolak dengan kode yang sama dengan gerbang biasa.
            tolak = self.client.post('/api/saldo-kas-harian/', {'shift': 'Lagi', 'kas_awal': 1}, format='json', secure=True, **auth)
            self.assertEqual(tolak.status_code, 403)
            self.assertEqual(tolak.data['code'], 'belum_absen_hr')
            tutup = self.client.post(
                f'/api/saldo-kas-harian/{self.shift.id}/close/', {'kas_akhir': 100000}, format='json', secure=True, **auth,
            )
            self.assertNotEqual(tutup.status_code, 403, tutup.content)

    def test_kasir_pulang_tanpa_shift_terbuka_terkunci(self):
        from django.utils import timezone as tz

        self.shift.waktu_tutup = tz.now()
        self.shift.save()
        with mock.patch(TANYA, return_value=jawab('pulang')):
            self.assertEqual(self._login().status_code, 403)

    def test_staff_biasa_pulang_tetap_terkunci_walau_ada_shift(self):
        staff = CustomUser.objects.create_user(
            username='staff.pulang', password='Rahasia123!', role='staff', hr_employee_id=503, email='staff.pulang@uji.local',
        )
        from .models import SaldoKasHarian

        SaldoKasHarian.objects.create(kasir=staff, shift='X', kas_awal=0, waktu_buka=timezone.now())
        with mock.patch(TANYA, return_value=jawab('pulang')):
            res = self.client.post('/api/auth/login/', {'email': 'staff.pulang@uji.local', 'password': 'Rahasia123!'}, secure=True)
        self.assertEqual(res.status_code, 403)
