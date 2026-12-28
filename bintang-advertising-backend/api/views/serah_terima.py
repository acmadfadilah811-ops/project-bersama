"""Serah terima SPK antar shift (2026-12-20, F1 approved). Lihat
koordinasi/Desain Serah Terima Pekerjaan Antar Shift.md dan
services/serah_terima.py (logika inti, termasuk pembagian insentif).
"""
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404

from ..models import CustomUser, JobBoard
from ..permissions import IsClockedIn, get_subordinate_divisi_ids
from ..serah_terima_models import SerahTerimaJob
from ..serializers import JobBoardSerializer
from ..services import serah_terima


class SerahTerimaJobSerializer(serializers.ModelSerializer):
    job_detail = JobBoardSerializer(source='job', read_only=True)
    dari_nama = serializers.ReadOnlyField(source='dari.username')
    ke_nama = serializers.ReadOnlyField(source='ke.username')

    class Meta:
        model = SerahTerimaJob
        fields = [
            'id', 'job', 'job_detail', 'dari', 'dari_nama', 'ke', 'ke_nama',
            'catatan', 'progres_persen', 'qty_selesai', 'status', 'alasan_tolak',
            'job_baru', 'dibuat_pada', 'direspon_pada',
        ]
        read_only_fields = ['id', 'status', 'alasan_tolak', 'job_baru', 'dibuat_pada', 'direspon_pada']


class SerahkanJobView(APIView):
    """POST /api/jobs/{id}/serahkan/ -- A menitipkan SPK ke B (satu divisi)."""
    permission_classes = [IsAuthenticated, IsClockedIn]

    def get(self, request, job_id=None):
        """Data formulir: daftar rekan, qty, insentif. Untuk pemegang SPK atau atasan."""
        job = get_object_or_404(JobBoard.objects.select_related('tahap'), pk=job_id)
        role = request.user.role
        boleh = (
            job.pic_staff_id == request.user.pk or role in ('manager', 'owner', 'admin')
            or (role in ('spv', 'kordiv') and job.tahap_id and job.tahap.divisi_id in get_subordinate_divisi_ids(request.user))
        )
        if not boleh:
            raise PermissionDenied('Anda tidak memegang SPK ini.')
        return Response(serah_terima.info_serah(job))

    def post(self, request, job_id=None):
        job = JobBoard.objects.select_related('tahap', 'tahap__divisi').filter(pk=job_id).first()
        if not job:
            return Response({'error': 'SPK tidak ditemukan.'}, status=404)
        try:
            ke = CustomUser.objects.get(pk=request.data.get('ke_id'))
        except (CustomUser.DoesNotExist, ValueError, TypeError):
            return Response({'error': 'Rekan tujuan tidak ditemukan.'}, status=404)
        titipan = serah_terima.ajukan(
            job, ke, request.user,
            catatan=request.data.get('catatan'),
            progres_persen=request.data.get('progres_persen', 0),
            qty_selesai=request.data.get('qty_selesai'),
        )
        return Response(SerahTerimaJobSerializer(titipan).data, status=201)


class TetapPegangJobView(APIView):
    """POST /api/jobs/{id}/tetap-pegang/ -- K5: staff memilih tetap
    memegang SPK ini alih-alih menyerahkan (dicek lagi besok)."""
    permission_classes = [IsAuthenticated, IsClockedIn]

    def post(self, request, job_id=None):
        job = JobBoard.objects.filter(pk=job_id).first()
        if not job:
            return Response({'error': 'SPK tidak ditemukan.'}, status=404)
        job = serah_terima.tetap_pegang(job, request.user, alasan=request.data.get('alasan'))
        return Response(JobBoardSerializer(job).data)


class AlihkanJobView(APIView):
    """POST /api/jobs/{id}/alihkan/ -- SPV/Kordiv mengalihkan job yang SUDAH
    dipegang staff ke staff lain satu divisi (A tidak sempat menyerahkan)."""
    permission_classes = [IsAuthenticated, IsClockedIn]

    def post(self, request, job_id=None):
        if request.user.role not in ('spv', 'kordiv', 'manager', 'owner', 'admin'):
            raise PermissionDenied('Hanya SPV/Koordinator Divisi (atau manajemen) yang dapat mengalihkan SPK.')
        job = JobBoard.objects.select_related('tahap', 'tahap__divisi').filter(pk=job_id).first()
        if not job:
            return Response({'error': 'SPK tidak ditemukan.'}, status=404)
        if request.user.role in ('spv', 'kordiv') and (
            not job.tahap_id or job.tahap.divisi_id not in get_subordinate_divisi_ids(request.user)
        ):
            raise PermissionDenied('Anda hanya dapat mengalihkan SPK dari divisi tim Anda sendiri.')
        try:
            ke = CustomUser.objects.get(pk=request.data.get('ke_id'))
        except (CustomUser.DoesNotExist, ValueError, TypeError):
            return Response({'error': 'Staff tujuan tidak ditemukan.'}, status=404)
        titipan = serah_terima.alihkan(
            job, ke, request.user, alasan=request.data.get('alasan'),
            progres_persen=request.data.get('progres_persen', 0), qty_selesai=request.data.get('qty_selesai'),
        )
        return Response(SerahTerimaJobSerializer(titipan).data, status=200)


class SerahTerimaViewSet(viewsets.GenericViewSet):
    """
    GET /api/serah-terima/ -- titipan `menunggu` untuk request.user (penerima).
    POST /api/serah-terima/{id}/terima/
    POST /api/serah-terima/{id}/tolak/      body: {"alasan": "..."}
    POST /api/serah-terima/{id}/batalkan/   (hanya pengirim)
    GET  /api/serah-terima/lewat-batas/     -- SPV/Kordiv: titipan > 1 jam sejak shift penerima mulai (K4)
    """
    permission_classes = [IsAuthenticated, IsClockedIn]
    serializer_class = SerahTerimaJobSerializer
    queryset = SerahTerimaJob.objects.select_related('job', 'job__tahap', 'dari', 'ke')

    def get_queryset(self):
        return serah_terima.titipan_menunggu_untuk(self.request.user)

    def list(self, request):
        serah_terima.batalkan_yang_basi()
        serah_terima.beritahu_lewat_batas()
        return Response(self.get_serializer(self.get_queryset(), many=True).data)

    @action(detail=True, methods=['post'])
    def terima(self, request, pk=None):
        titipan = get_object_or_404(SerahTerimaJob, pk=pk)
        titipan, _job, _job_baru = serah_terima.terima(titipan, request.user)
        return Response(SerahTerimaJobSerializer(titipan).data)

    @action(detail=True, methods=['post'])
    def tolak(self, request, pk=None):
        titipan = get_object_or_404(SerahTerimaJob, pk=pk)
        titipan = serah_terima.tolak(titipan, request.user, alasan=request.data.get('alasan', ''))
        return Response(SerahTerimaJobSerializer(titipan).data)

    @action(detail=True, methods=['post'])
    def batalkan(self, request, pk=None):
        titipan = get_object_or_404(SerahTerimaJob, pk=pk)
        titipan = serah_terima.batalkan(titipan, request.user)
        return Response(SerahTerimaJobSerializer(titipan).data)

    @action(detail=False, methods=['get'])
    def keluar(self, request):
        """Titipan saya yang masih menunggu."""
        serah_terima.batalkan_yang_basi()
        qs = self.queryset.filter(dari=request.user, status=SerahTerimaJob.Status.MENUNGGU)
        return Response(self.get_serializer(qs, many=True).data)

    def _cek_atasan(self, request):
        if request.user.role not in ('spv', 'kordiv', 'manager', 'owner', 'admin'):
            raise PermissionDenied('Hanya SPV/Koordinator Divisi (atau manajemen).')

    @action(detail=False, methods=['get'])
    def tim(self, request):
        self._cek_atasan(request)
        serah_terima.beritahu_lewat_batas()
        titipan, dipegang = serah_terima.untuk_tim(request.user)
        return Response({
            'titipan': self.get_serializer(titipan, many=True).data,
            'dipegang': [
                {
                    'id': j.id, 'tahap_nama': j.tahap.nama if j.tahap_id else '', 'pemegang': j.pic_staff.username,
                    'status_pekerjaan': j.status_pekerjaan, 'deadline': j.deadline,
                    'tetap_pegang_pada': j.dipilih_tetap_pegang_pada,
                }
                for j in dipegang
            ],
        })
