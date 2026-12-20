"""POST /api/bridge/hr-kirim-wa/ -- HR meminta ERP mengirim satu pesan WhatsApp lewat bot WA yang sudah ada (2026-12-20).

Dipakai HR untuk notifikasi lupa absen (CR-004). Body: {"nomor": "6281234567890", "pesan": "..."}.
Auth X-Api-Key = HR_BRIDGE_API_KEY (sama dengan jembatan HR lain). Pesan hanya diteruskan; ERP tidak menyimpan apa pun.
Jawaban 200 = Evolution API menerima pesan; 502 = WA offline/ditolak, HR mencatat bahwa WA belum terkirim.
"""
import re

from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from ..whatsapp_client import whatsapp_client
from .hr_bridge import HRBridgeThrottle, _cek_hr_bridge_api_key

MAKS_PESAN = 1000


class HRBridgeKirimWAView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [HRBridgeThrottle]

    def post(self, request, *args, **kwargs):
        auth_error = _cek_hr_bridge_api_key(request)
        if auth_error:
            return auth_error

        nomor = re.sub(r"\D", "", str(request.data.get("nomor") or ""))
        pesan = str(request.data.get("pesan") or "").strip()
        if not (10 <= len(nomor) <= 15):
            return Response({"error": "Nomor WA tidak valid."}, status=status.HTTP_400_BAD_REQUEST)
        if not pesan or len(pesan) > MAKS_PESAN:
            return Response(
                {"error": f"Pesan wajib diisi dan paling banyak {MAKS_PESAN} karakter."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            hasil = whatsapp_client.send_text_message(nomor, pesan)
        except Exception:  # noqa: BLE001 - Evolution API bisa mati; HR hanya perlu tahu gagal
            hasil = None
        if not hasil:
            return Response({"error": "WhatsApp tidak terkirim."}, status=status.HTTP_502_BAD_GATEWAY)
        return Response({"terkirim": True})
