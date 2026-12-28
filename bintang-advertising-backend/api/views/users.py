from rest_framework import viewsets, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action

import calendar
import logging
from django.utils import timezone

from ..models import CustomUser, Divisi, UnitBisnis, ShiftTiming, JobBoard
from ..serializers import CustomUserSerializer, DivisiSerializer, UnitBisnisSerializer, ShiftTimingSerializer
from ..permissions import (
    IsOwnerOrManager, IsOwnerManagerAdminOrReadOnly,
    IsOwnerManagerAdminOrSupervisorReadOnly, get_subordinate_user_ids, scoped_by_unit_bisnis,
)
from users.models import SecurityAuditLog
from users.password_rules import cek_sandi_baru
from users.views import buka_kunci_login

logger = logging.getLogger(__name__)


class CustomUserViewSet(viewsets.ModelViewSet):
    queryset = CustomUser.objects.all()
    serializer_class = CustomUserSerializer
    
    def get_permissions(self):
        if self.action in ('me', 'opsi_staff'):
            return [IsAuthenticated()]
        return [IsAuthenticated(), IsOwnerManagerAdminOrSupervisorReadOnly()]

    def check_permissions(self, request):
        super().check_permissions(request)
        # Proteksi hak akses: Staff tidak boleh mengubah data karyawan lain
        # Hanya Owner, Manager, atau Admin yang dapat memodifikasi model karyawan secara umum
        if request.method not in ['GET', 'HEAD', 'OPTIONS']:
            if self.action != 'me':
                if not (request.user and getattr(request.user, 'role', '') in ['owner', 'manager', 'admin']):
                    self.permission_denied(request, message="Hanya Owner, Manager, atau Admin yang dapat memodifikasi data karyawan.")


    def _guard_role_change(self, request, target):
        requested_role = request.data.get('role')
        if requested_role is not None and request.user.role != 'owner':
            return Response({'error': 'Hanya Owner yang dapat mengubah role.'}, status=403)
        if target.role in ('owner', 'manager') and request.user.role != 'owner':
            return Response({'error': 'Hanya Owner yang dapat mengubah akun Owner/Manager.'}, status=403)
        return None

    def update(self, request, *args, **kwargs):
        denied = self._guard_role_change(request, self.get_object())
        return denied or super().update(request, *args, **kwargs)

    def partial_update(self, request, *args, **kwargs):
        denied = self._guard_role_change(request, self.get_object())
        return denied or super().partial_update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        denied = self._guard_role_change(request, self.get_object())
        return denied or super().destroy(request, *args, **kwargs)

    @action(detail=False, methods=['get'], url_path='opsi-staff')
    def opsi_staff(self, request):
        """Daftar staff ringkas (id + nama saja) untuk dropdown pemilihan
        staff di luar direktori HR -- dipakai form Kas Masuk/Keluar
        (TambahTransaksiModal, Pendapatan/Pengeluaran). /users/ biasa
        (IsOwnerManagerAdminOrSupervisorReadOnly) sengaja menolak kasir/
        admin_finance/spv_finance karena membawa data HR lengkap (no_hp,
        alamat, kontrak, BPJS, dst) -- tapi form itu cuma butuh nama untuk
        dipilih, jadi dropdown-nya selalu kosong untuk role itu (dilaporkan
        2026-12-09). Endpoint ini sengaja TIDAK memakai CustomUserSerializer
        supaya data HR tidak ikut terbawa ke role yang tidak berhak."""
        role = getattr(request.user, 'role', '')
        if role not in (
            'owner', 'manager', 'admin', 'kasir', 'admin_finance', 'spv_finance', 'spv', 'kordiv',
        ):
            return Response([], status=status.HTTP_403_FORBIDDEN)
        qs = CustomUser.objects.filter(is_active=True, diarsipkan=False).order_by('username')
        data = [
            {'id': u.id, 'username': u.username, 'nama_lengkap': u.get_full_name() or u.username}
            for u in qs
        ]
        return Response(data)

    @action(detail=True, methods=['post'], url_path='arsip')
    def arsip(self, request, pk=None):
        """Arsipkan/kembalikan akun nonaktif dari daftar Manajemen Karyawan.
        Body: {"arsip": true|false}. Hanya akun nonaktif yang bisa diarsipkan
        (2026-10-14)."""
        target = self.get_object()
        denied = self._guard_role_change(request, target)
        if denied:
            return denied
        arsip = bool(request.data.get('arsip', True))
        if arsip and target.is_active:
            return Response({'error': 'Hanya akun nonaktif yang bisa diarsipkan.'}, status=status.HTTP_400_BAD_REQUEST)
        target.diarsipkan = arsip
        target.save(update_fields=['diarsipkan'])
        return Response(self.get_serializer(target).data)

    @action(detail=True, methods=['post'], url_path='putar-foto')
    def putar_foto(self, request, pk=None):
        """Putar manual foto profil karyawan 90/180/270 derajat -- untuk
        merapikan foto yang sudah tersimpan miring/terbalik di pixel-nya
        sendiri (bukan cuma tag EXIF yang salah, lihat
        services/foto_profil_orientasi.py). Body: {"derajat": 90|180|270}."""
        target = self.get_object()
        try:
            derajat = int(request.data.get('derajat'))
        except (TypeError, ValueError):
            return Response({'error': 'Derajat putar wajib diisi (90, 180, atau 270).'}, status=status.HTTP_400_BAD_REQUEST)
        from ..services.foto_profil_orientasi import putar_foto_profil
        try:
            putar_foto_profil(target, derajat)
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(target).data)

    def get_queryset(self):
        queryset = CustomUser.objects.prefetch_related('divisi_tambahan')
        role = self.request.query_params.get('role')
        if role:
            queryset = queryset.filter(role=role)
        # SPV/Kordiv cuma boleh baca (lihat get_permissions) DAN cuma boleh
        # lihat bawahannya sendiri (rekursif) -- bukan seluruh direktori
        # karyawan. owner/manager/admin tidak difilter (lihat direktori penuh).
        requester_role = getattr(self.request.user, 'role', None)
        if requester_role in ('spv', 'kordiv'):
            queryset = queryset.filter(id__in=get_subordinate_user_ids(self.request.user))
        return queryset

    @action(detail=False, methods=['get', 'patch'], url_path='me')
    def me(self, request):
        user = request.user
        if request.method == 'GET':
            serializer = self.get_serializer(user)
            return Response(serializer.data)
        elif request.method == 'PATCH':
            # Proteksi field HR/Admin agar tidak bisa diubah oleh staff secara mandiri
            if hasattr(request.data, '_mutable'):
                data = request.data.copy()
            elif isinstance(request.data, dict):
                data = request.data.copy()
            else:
                data = dict(request.data)

            if request.user.role != 'owner':
                # unit_bisnis/atasan/posisi WAJIB ikut dilindungi: unit_bisnis menentukan
                # data & divisi yang boleh dilihat/diterbitkan SPK-nya (kasir bisa
                # menghapus unitnya sendiri dan menembus pembatasan), atasan menentukan
                # cakupan SPV/Kordiv. Ditemukan 2026-09-21: dulu hanya `divisi` yang dijaga.
                hr_fields = [
                    'username', 'email', 'role', 'divisi', 'divisi_tambahan', 'unit_bisnis', 'atasan', 'posisi',
                    'status_karyawan', 'jenis_kontrak', 'kontrak_mulai', 'kontrak_selesai',
                    'no_kpj', 'bpjs_kes', 'file_pkwt', 'nip'
                ]
                for field in hr_fields:
                    if field in data:
                        data.pop(field)

            serializer = self.get_serializer(user, data=data, partial=True)
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data)
            return Response(serializer.errors, status=400)

    @action(detail=True, methods=['post'], url_path='buka-kunci')
    def buka_kunci(self, request, pk=None):
        """Membuka lebih awal kunci login sementara (akibat terlalu banyak gagal login)."""
        if request.user.role not in ['owner', 'manager']:
            return Response({'error': 'Hanya Owner atau Manager yang dapat membuka kunci akun.'}, status=status.HTTP_403_FORBIDDEN)
        target = self.get_object()
        if request.user.role == 'manager' and target.role in ['owner', 'manager']:
            return Response({'error': 'Manager tidak boleh membuka kunci akun Owner atau Manager.'}, status=status.HTTP_403_FORBIDDEN)
        buka_kunci_login(target.username)
        # Sejak login memakai email (2026-10-12) hitungan gagal dicatat per email.
        if target.email:
            buka_kunci_login(target.email.strip().lower())
        logger.warning('Kunci login %s dibuka oleh %s', target.username, request.user.username)
        return Response({'message': f'Kunci login untuk {target.username} dibuka.'})

    @action(detail=True, methods=['post'], url_path='reset-password')
    def reset_password(self, request, pk=None):
        # Hanya Owner atau Manager yang boleh mereset password
        if request.user.role not in ['owner', 'manager']:
            return Response({'error': 'Hanya Owner atau Manager yang dapat mereset password.'}, status=status.HTTP_403_FORBIDDEN)
        
        user_to_reset = self.get_object()
        
        # Manager tidak boleh mereset password Owner atau Manager lain
        if request.user.role == 'manager' and user_to_reset.role in ['owner', 'manager']:
            return Response({'error': 'Manager tidak boleh mereset password Owner atau Manager.'}, status=status.HTTP_403_FORBIDDEN)
            
        new_password = request.data.get('new_password')
        if not new_password:
            return Response({'error': 'Password baru wajib diisi.'}, status=status.HTTP_400_BAD_REQUEST)
            
        kurang = cek_sandi_baru(new_password, user_to_reset)
        if kurang:
            return Response({'error': " ".join(kurang)}, status=status.HTTP_400_BAD_REQUEST)
            
        user_to_reset.set_password(new_password)
        user_to_reset.save()
        
        # Catat audit log
        SecurityAuditLog.objects.create(
            user=request.user,
            username_input=request.user.username,
            event="PASSWORD_CHANGED",
            ip_address=request.META.get("HTTP_X_FORWARDED_FOR", request.META.get("REMOTE_ADDR", "")).split(",")[0].strip(),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
            keterangan=f"Reset password untuk user {user_to_reset.username} oleh {request.user.role}",
            berhasil=True,
        )
        
        return Response({'message': f'Password untuk {user_to_reset.username} berhasil diubah.'}, status=status.HTTP_200_OK)


class CreateUserView(APIView):
    permission_classes = [IsOwnerOrManager]

    def post(self, request):
        username = request.data.get('username', '').strip()
        password = request.data.get('password', '').strip()
        email = str(request.data.get('email') or '').strip().lower()
        role     = request.data.get('role', 'staff')
        if role in ('owner', 'manager') and request.user.role != 'owner':
            return Response({'error': 'Hanya Owner yang dapat membuat akun Owner/Manager.'}, status=403)
        no_hp    = request.data.get('no_hp', '')
        divisi   = request.data.get('divisi', None)
        unit_bisnis = request.data.get('unit_bisnis', None)
        posisi   = request.data.get('posisi', '')
        atasan   = request.data.get('atasan', None)
        first_name = request.data.get('first_name', '')

        # Validasi field wajib
        if not username or not password:
            return Response(
                {'error': 'Username dan password wajib diisi.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Login ERP memakai email (2026-10-12): wajib diisi & unik.
        if '@' not in email:
            return Response({'error': 'Email wajib diisi karena dipakai untuk login.'},
                            status=status.HTTP_400_BAD_REQUEST)
        if CustomUser.objects.filter(email__iexact=email, is_active=True).exists():
            return Response({'error': f'Email "{email}" sudah dipakai akun lain.'},
                            status=status.HTTP_400_BAD_REQUEST)

        # Cek duplikat username
        if CustomUser.objects.filter(username=username).exists():
            return Response(
                {'error': f'Username "{username}" sudah digunakan.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Buat user baru
        user = CustomUser(
            username=username,
            email=email,
            role=role,
            no_hp=no_hp,
            first_name=first_name,
            posisi=posisi,
        )
        if divisi:
            try:
                user.divisi = Divisi.objects.get(pk=divisi)
            except Divisi.DoesNotExist:
                pass
        if unit_bisnis:
            try:
                user.unit_bisnis = UnitBisnis.objects.get(pk=unit_bisnis)
            except UnitBisnis.DoesNotExist:
                pass
        if atasan:
            try:
                user.atasan = CustomUser.objects.get(pk=atasan)
            except CustomUser.DoesNotExist:
                pass

        user.set_password(password)  # Hash password dengan benar
        user.save()

        return Response(
            {
                'message': f'Akun "{username}" berhasil dibuat.',
                'id': user.id,
                'username': user.username,
                'role': user.role,
            },
            status=status.HTTP_201_CREATED
        )


class DivisiViewSet(viewsets.ModelViewSet):
    queryset = Divisi.objects.select_related('unit_bisnis').all()
    serializer_class = DivisiSerializer
    permission_classes = [IsOwnerManagerAdminOrReadOnly]

    def get_queryset(self):
        qs = super().get_queryset()
        # Kasir yang punya unit bisnis hanya melihat divisi unitnya (+ divisi umum
        # tanpa unit) -- dropdown Terbitkan SPK jadi sesuai, dan penegakannya
        # yang sebenarnya ada di spk.resolve_tahap(). Role lain tidak berubah.
        if getattr(self.request.user, 'role', None) == 'kasir':
            qs = scoped_by_unit_bisnis(qs, self.request.user, field='unit_bisnis')
        return qs


class UnitBisnisViewSet(viewsets.ModelViewSet):
    queryset = UnitBisnis.objects.all().order_by('nama')
    serializer_class = UnitBisnisSerializer
    # Read-only untuk semua role (staff/kasir perlu baca daftar unit buat
    # dropdown form Customer) -- create/edit/delete tetap owner/manager/admin.
    permission_classes = [IsOwnerManagerAdminOrReadOnly]


class ShiftTimingViewSet(viewsets.ReadOnlyModelViewSet):
    """Shift kerja: dibaca dari HR (sumber tunggal), ERP hanya melihat (2026-10-19).
    Bila HR tidak terjangkau dan belum ada salinan, dipakai data lokal lama sebagai cadangan."""
    queryset = ShiftTiming.objects.all()
    serializer_class = ShiftTimingSerializer
    permission_classes = [IsOwnerManagerAdminOrReadOnly]

    def list(self, request, *args, **kwargs):
        from ..services.hr_shift import ambil_shift_hr

        data = ambil_shift_hr()
        if data is not None:
            return Response([{**s, 'sumber': 'hr'} for s in data])
        lokal = ShiftTimingSerializer(self.get_queryset(), many=True).data
        return Response([{**s, 'hari': [], 'sumber': 'lokal'} for s in lokal])


class StaffPerformanceReportView(APIView):
    """
    GET /api/reports/staff-performance/
    Mengembalikan statistik kinerja masing-masing staff:
    - Jumlah job diselesaikan, sedang berjalan, gagal, dll.
    - Total insentif yang diperoleh.
    - Rata-rata durasi penyelesaian tugas (menit).
    """
    permission_classes = [IsOwnerOrManager]

    def get(self, request):
        
        time_range = request.query_params.get('range', 'bulan_ini')
        now = timezone.localtime(timezone.now())
        
        # Default rentang waktu
        start = None
        end = None
        
        if time_range == 'hari_ini':
            start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            end = now.replace(hour=23, minute=59, second=59, microsecond=999999)
        elif time_range == 'tujuh_hari':
            start = (now - timezone.timedelta(days=6)).replace(hour=0, minute=0, second=0, microsecond=0)
            end = now.replace(hour=23, minute=59, second=59, microsecond=999999)
        elif time_range == 'bulan_ini':
            start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            _, last_day = calendar.monthrange(now.year, now.month)
            end = now.replace(day=last_day, hour=23, minute=59, second=59, microsecond=999999)
        elif time_range == 'bulan_lalu':
            year = now.year
            month = now.month - 1
            if month <= 0:
                month = 12
                year -= 1
            start = now.replace(year=year, month=month, day=1, hour=0, minute=0, second=0, microsecond=0)
            _, last_day = calendar.monthrange(year, month)
            end = now.replace(year=year, month=month, day=last_day, hour=23, minute=59, second=59, microsecond=999999)

        # Staff & kordiv aktif (kordiv ikut mengerjakan SPK), bisa disaring per unit bisnis
        # (?unit_bisnis=<id|none>) -- 2026-10-17. Dulu hanya role 'staff', akun nonaktif ikut.
        from ..permissions import filter_param_unit_bisnis
        staff_members = CustomUser.objects.filter(role__in=['staff', 'kordiv'], is_active=True).select_related(
            'divisi', 'unit_bisnis',
        ).prefetch_related('my_tasks', 'absensi')
        staff_members = filter_param_unit_bisnis(staff_members, request)
        
        from hr.models import DailyAttendanceSession
        if start and end:
            sessions = DailyAttendanceSession.objects.filter(tanggal__gte=start.date(), tanggal__lte=end.date())
        else:
            sessions = DailyAttendanceSession.objects.all()
        session_map = {s.tanggal: s.batas_maksimal for s in sessions}

        report_data = []
        for staff in staff_members:
            jobs = list(staff.my_tasks.all())
            
            # Saring berdasarkan rentang waktu jika diset
            if start and end:
                completed_jobs = [j for j in jobs if j.status_pekerjaan == 'selesai' and j.waktu_selesai and start <= j.waktu_selesai <= end]
                failed_jobs = [j for j in jobs if j.status_pekerjaan in ['gagal', 'batal'] and j.waktu_selesai and start <= j.waktu_selesai <= end]
            else:
                completed_jobs = [j for j in jobs if j.status_pekerjaan == 'selesai']
                failed_jobs = [j for j in jobs if j.status_pekerjaan in ['gagal', 'batal']]
                
            active_jobs = [j for j in jobs if j.status_pekerjaan == 'dikerjakan']
            pending_jobs = [j for j in jobs if j.status_pekerjaan == 'antrean']
            constraint_jobs = [j for j in jobs if j.status_pekerjaan == 'kendala']

            total_jobs = len(completed_jobs) + len(failed_jobs) + len(active_jobs) + len(pending_jobs) + len(constraint_jobs)
            total_insentif = sum(j.insentif for j in completed_jobs)
            
            # Rata-rata durasi pengerjaan job selesai (menit)
            durations = []
            for j in completed_jobs:
                if j.waktu_mulai and j.waktu_selesai:
                    diff = j.waktu_selesai - j.waktu_mulai
                    durations.append(diff.total_seconds() / 60.0)
            
            avg_duration = round(sum(durations) / len(durations), 1) if durations else 0

            # Hitung statistik kehadiran
            absensi_list = staff.absensi.all()
            if start and end:
                absensi_list = [a for a in absensi_list if start.date() <= a.tanggal <= end.date()]
            
            ontime_count = 0
            late_count = 0
            alpha_count = 0
            
            for a in absensi_list:
                if a.status == 'alpha':
                    alpha_count += 1
                elif a.status in ['hadir', 'wfh', 'izin']:
                    batas = session_map.get(a.tanggal)
                    if batas and a.jam_masuk:
                        if a.jam_masuk > batas:
                            late_count += 1
                        else:
                            ontime_count += 1
                    else:
                        if a.status == 'izin':
                            late_count += 1
                        else:
                            ontime_count += 1
            
            report_data.append({
                'id': staff.id,
                'username': staff.username,
                'nama_lengkap': staff.get_full_name() or staff.username,
                'divisi': staff.divisi.nama if staff.divisi else '-',
                'jabatan': staff.posisi or '',
                'role': staff.role,
                'unit_bisnis': staff.unit_bisnis_id,
                'unit_bisnis_nama': staff.unit_bisnis.nama if staff.unit_bisnis_id else '',
                'jobs_total': total_jobs,
                'jobs_completed': len(completed_jobs),
                'jobs_in_progress': len(active_jobs),
                'jobs_pending': len(pending_jobs),
                'jobs_failed': len(failed_jobs),
                'jobs_constraint': len(constraint_jobs),
                'total_insentif': total_insentif,
                'avg_duration_minutes': avg_duration,
                'att_ontime': ontime_count,
                'att_late': late_count,
                'att_alpha': alpha_count,
                'att_total': len(absensi_list)
            })
            
        # Detailed Jobs
        jobs_qs = JobBoard.objects.select_related(
            'order_item', 'order_item__order', 'tahap', 'tahap__divisi', 'tahap__divisi__unit_bisnis', 'pic_staff'
        ).order_by('-waktu_selesai')
        jobs_qs = filter_param_unit_bisnis(jobs_qs, request, 'tahap__divisi__unit_bisnis')
        
        if start and end:
            jobs_qs = jobs_qs.filter(waktu_selesai__gte=start, waktu_selesai__lte=end)
        else:
            jobs_qs = jobs_qs.filter(waktu_selesai__isnull=False)[:500]

        detailed_jobs = []
        for j in jobs_qs:
            duration_minutes = 0
            if j.waktu_mulai and j.waktu_selesai:
                diff = j.waktu_selesai - j.waktu_mulai
                duration_minutes = round(diff.total_seconds() / 60.0, 1)

            detailed_jobs.append({
                'id': j.id,
                'order_id': j.order_item.order.id if j.order_item and j.order_item.order else '-',
                'order_nama': j.order_item.order.nama if j.order_item and j.order_item.order else '-',
                'order_tgl': j.order_item.order.waktu.strftime('%Y-%m-%d %H:%M') if j.order_item and j.order_item.order else '-',
                'jenis_produk': j.order_item.jenis_produk if j.order_item else '-',
                'bahan': j.order_item.bahan if j.order_item else '-',
                'qty': j.order_item.qty if j.order_item else 1,
                'tahap': j.tahap.nama if j.tahap else '-',
                'divisi': j.tahap.divisi.nama if j.tahap and j.tahap.divisi else '-',
                'unit_bisnis': j.tahap.divisi.unit_bisnis_id if j.tahap and j.tahap.divisi else None,
                'unit_bisnis_nama': (
                    j.tahap.divisi.unit_bisnis.nama if j.tahap and j.tahap.divisi and j.tahap.divisi.unit_bisnis_id else ''
                ),
                'pic_username': j.pic_staff.username if j.pic_staff else 'Unassigned',
                'pic_fullname': j.pic_staff.get_full_name() or j.pic_staff.username if j.pic_staff else 'Unassigned',
                'status': j.status_pekerjaan,
                'waktu_mulai': j.waktu_mulai.strftime('%Y-%m-%d %H:%M') if j.waktu_mulai else '-',
                'waktu_selesai': j.waktu_selesai.strftime('%Y-%m-%d %H:%M') if j.waktu_selesai else '-',
                'durasi_menit': duration_minutes,
                'insentif': j.insentif,
                'biaya_desain': j.biaya_desain
            })

        return Response({
            'range': time_range,
            'data': report_data,
            'detailed_jobs': detailed_jobs
        })

