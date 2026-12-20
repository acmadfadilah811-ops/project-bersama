"""Jembatan HR -> ERP untuk mengirim WhatsApp (CR-004, 2026-12-20): POST /api/bridge/hr-kirim-wa/."""
from unittest import mock

from rest_framework.test import APITestCase

URL = "/api/bridge/hr-kirim-wa/"
KUNCI = "kunci-uji-kirim-wa"
KLIEN = "api.views.hr_kirim_wa_bridge.whatsapp_client"


@mock.patch.dict("os.environ", {"HR_BRIDGE_API_KEY": KUNCI})
class HRKirimWATest(APITestCase):
    def _post(self, data, kunci=KUNCI):
        return self.client.post(URL, data, format="json", HTTP_X_API_KEY=kunci)

    def test_tanpa_kunci_atau_kunci_salah_ditolak(self):
        with mock.patch(KLIEN) as klien:
            self.assertEqual(self._post({"nomor": "6281234567890", "pesan": "halo"}, kunci="salah").status_code, 401)
            self.assertEqual(self.client.post(URL, {"nomor": "6281234567890", "pesan": "halo"}, format="json").status_code, 401)
        klien.send_text_message.assert_not_called()

    def test_kirim_berhasil(self):
        with mock.patch(KLIEN) as klien:
            klien.send_text_message.return_value = {"key": {"id": "x"}}
            res = self._post({"nomor": "+62 812-3456-7890", "pesan": "  Anda lupa absen  "})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {"terkirim": True})
        klien.send_text_message.assert_called_once_with("6281234567890", "Anda lupa absen")

    def test_nomor_atau_pesan_tidak_valid(self):
        with mock.patch(KLIEN) as klien:
            self.assertEqual(self._post({"nomor": "123", "pesan": "halo"}).status_code, 400)
            self.assertEqual(self._post({"nomor": "6281234567890", "pesan": " "}).status_code, 400)
            self.assertEqual(self._post({"nomor": "6281234567890", "pesan": "x" * 1001}).status_code, 400)
        klien.send_text_message.assert_not_called()

    def test_wa_offline_atau_error_dijawab_502(self):
        with mock.patch(KLIEN) as klien:
            klien.send_text_message.return_value = None
            self.assertEqual(self._post({"nomor": "6281234567890", "pesan": "halo"}).status_code, 502)
            klien.send_text_message.side_effect = RuntimeError("evolution mati")
            self.assertEqual(self._post({"nomor": "6281234567890", "pesan": "halo"}).status_code, 502)
