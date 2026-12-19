import random
import re
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.core.cache import cache
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.db.models import F, Q
from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from decimal import Decimal
from .pos_models import POSSale, POSSaleItem
from .pos_serializers import POSSaleSerializer
from .models import SaldoKasHarian, Contact, OrderPayment
from .product_models import Product, ProductVariant, ProductStockMovement
from . import stock_fifo
from . import uom
from . import pos_settings
from . import spk
from .permissions import (
    IsOwnerManagerAdminKasirOrFinanceReadOnly, IsOwnerManagerAdminOrKasir, scoped_by_unit_bisnis,
)
from .throttles import PasskeyRateThrottle
from .pos_services import create_sale, void_sale, stok_kritis_warnings
from .services.pos_receipt_whatsapp import (
    format_waktu_dokumen, hitung_total_diskon_resi, kirim_resi_pos_whatsapp,
)

class POSSaleViewSet(viewsets.ModelViewSet):
    queryset = POSSale.objects.all().order_by('-created_at')
    serializer_class = POSSaleSerializer
    permission_classes = [IsOwnerManagerAdminKasirOrFinanceReadOnly]
    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        # select_related + prefetch_related (2026-12-10): queryset ini sebelumnya
        # TANPA satupun -- POSSaleSerializer baca kasir/pelanggan/dilayani_oleh/
        # unit_bisnis (FK langsung) + items beserta addons & jobs, jadi tiap baris
        # memicu beberapa query terpisah (N+1). Riwayat Transaksi (PosHistory.jsx)
        # menarik puluhan-ratusan transaksi sekaligus lewat endpoint ini -- delay
        # yang dirasakan user persis pola N+1 ini, sama seperti yang pernah
        # diperbaiki di OrderViewSet.get_queryset (lihat views/orders.py).
        qs = super().get_queryset().select_related(
            'kasir', 'pelanggan', 'dilayani_oleh', 'unit_bisnis',
        ).prefetch_related(
            'items__addons',
            'items__jobs__tahap__divisi',
            'items__jobs__pic_staff__divisi',
        )
        shift_id = self.request.query_params.get('shift')
        kasir_id = self.request.query_params.get('kasir')
        status_val = self.request.query_params.get('status')
        date_from = parse_date(self.request.query_params.get('date_from') or '')
        date_to = parse_date(self.request.query_params.get('date_to') or '')
        search = (self.request.query_params.get('search') or '').strip()

        if shift_id:
            qs = qs.filter(shift_id=shift_id)
        if kasir_id:
            qs = qs.filter(kasir_id=kasir_id)
        if status_val:
            qs = qs.filter(status=status_val)
        if date_from:
            qs = qs.filter(created_at__date__gte=date_from)
        if date_to:
            qs = qs.filter(created_at__date__lte=date_to)
        if search:
            # Pencarian juga mencocokkan nama pelanggan, tidak cuma nomor/catatan
            # (konsisten dengan pencarian di Laporan Pembayaran, 2026-12-19).
            qs = qs.filter(
                Q(nomor__icontains=search) | Q(catatan__icontains=search) | Q(pelanggan__nama__icontains=search)
            )

        # Pembatasan visibilitas dari Pengaturan POS. Diterapkan di server agar
        # tidak bisa dilewati; pemilik/manajer tetap melihat semuanya.
        user = self.request.user
        is_atasan = getattr(user, 'role', '') in ('owner', 'manager') or user.is_superuser
        if not is_atasan:
            if pos_settings.staf_hanya_transaksi_hari_ini():
                qs = qs.filter(created_at__date=timezone.localdate())
            if pos_settings.sembunyikan_transaksi_perangkat_lain():
                qs = qs.filter(kasir=user)
        qs = scoped_by_unit_bisnis(qs, user)
        # ?unit_bisnis=<id>: hanya unit itu (tanpa transaksi yang belum bertanda unit),
        # dipakai kasir StarFoto di Pesanan & Pelunasan (2026-10-14).
        from .permissions import filter_param_unit_bisnis
        qs = filter_param_unit_bisnis(qs, self.request)
        return qs

    @action(detail=False, methods=['post'], url_path='verify-passkey', throttle_classes=[PasskeyRateThrottle])
    def verify_passkey(self, request):
        """Verifikasi PIN PassKey untuk tindakan sensitif di POS.

        Body: {"aksi": "diskon|pelanggan|belum_bayar|sudah_bayar", "pin": "1234"}
        PIN dicocokkan di server supaya tidak bisa dibaca/dilewati dari browser.
        """
        aksi = request.data.get('aksi')
        if aksi not in pos_settings.PASSKEY_AKSI:
            return Response({'error': 'Aksi PassKey tidak dikenal.'}, status=status.HTTP_400_BAD_REQUEST)
        if not pos_settings.passkey_aktif(aksi):
            return Response({'ok': True, 'aktif': False})
        if pos_settings.passkey_cocok(aksi, request.data.get('pin')):
            return Response({'ok': True, 'aktif': True})
        return Response({'ok': False, 'aktif': True, 'error': 'PIN salah.'},
                        status=status.HTTP_403_FORBIDDEN)

    @action(detail=False, methods=['get'], url_path='pos-rules')
    def pos_rules(self, request):
        """Ringkasan aturan POS yang sedang aktif — dipakai UI kasir agar
        tampilannya selaras dengan yang ditegakkan server."""
        return Response({
            'blokir_stok_kosong': pos_settings.blokir_jual_jika_stok_kosong(),
            'blokir_harga_dibawah_beli': pos_settings.blokir_harga_dibawah_harga_beli(),
            'blokir_tahan_pesanan': pos_settings.blokir_tahan_pesanan(),
            'wajib_shift_aktif': pos_settings.wajib_shift_aktif(),
            'sembunyikan_stok': pos_settings.ext('hide_remaining_stock'),
            'sembunyikan_daftar_pelanggan': pos_settings.ext('hide_customer_list'),
            'disable_add_custom_item': pos_settings.ext('disable_add_custom_item'),
            'hide_splitbill': pos_settings.ext('hide_splitbill'),
            'blokir_cetak_ulang': pos_settings.ext('disable_reprint'),
            'blokir_cetak_pengecekan': pos_settings.ext('disable_print_checking'),
            'passkey': {
                aksi: pos_settings.passkey_aktif(aksi)
                for aksi in pos_settings.PASSKEY_AKSI
            },
        })

    @action(detail=False, methods=['get'], url_path='staff-list')
    def staff_list(self, request):
        """GET /api/pos/sales/staff-list/

        Daftar ringkas karyawan aktif (id + nama) untuk pilihan "Dilayani oleh"
        di POS. Sengaja endpoint tersendiri karena /users/ tertutup untuk kasir,
        padahal di Bintang semua karyawan bisa melayani pelanggan.
        """
        from django.contrib.auth import get_user_model
        users = get_user_model().objects.filter(is_active=True).select_related('unit_bisnis').order_by('first_name', 'username')
        data = [{
            'id': u.id,
            'nama': (f"{u.first_name} {u.last_name}".strip() or u.username),
            'role': getattr(u, 'role', ''),
            # Unit karyawan = unit bisnis pesanan yang ia layani (form Buat Pesanan).
            'unit_bisnis': u.unit_bisnis_id,
            'unit_bisnis_nama': u.unit_bisnis.nama if u.unit_bisnis_id else '',
        } for u in users]
        return Response(data)

    @action(detail=False, methods=['get'], url_path='rekap-harian')
    def rekap_harian(self, request):
        """GET /api/pos/sales/rekap-harian/?tanggal=YYYY-MM-DD[&kasir=<id>][&shift=<id>]

        Rekap kas harian untuk tab Pemasukan/Pengeluaran di kasir. Menggabungkan:
        - Pemasukan: penjualan POS lunas (per metode bayar) + DP/pelunasan Order
          yang dicatat kasir (OrderPayment) + Pendapatan lain
          (CashTransaction arah='pendapatan').
        - Pengeluaran: CashTransaction arah='pengeluaran' (per tipe transaksi).

        OrderPayment WAJIB ikut dihitung di sini — endpoint ini adalah sumber
        angka "Total Diharapkan" yang tampil live di layar Shift (PosShift.jsx)
        maupun Ringkasan Shift v2, dan HARUS sinkron dengan
        calculate_shift_cash_summary() yang dipakai saat shift ditutup
        (SaldoKasHarianViewSet.close()) — kalau tidak, kasir akan melihat
        selisih tak terduga saat tutup shift walau uang di laci sudah benar.

        Aman UOM & FIFO: modal dihitung dari qty SATUAN DASAR (POSSaleItem.qty)
        dikali harga_beli per satuan dasar — tidak menyentuh qty/harga UOM
        terpilih maupun lapisan FIFO, sehingga tidak pernah error walau item
        memakai konversi satuan atau stok berlapis.
        """
        from django.utils.dateparse import parse_date
        from .finance_models import CashTransaction

        from .models import UnitBisnis
        from .permissions import filter_param_unit_bisnis

        tgl = parse_date(request.query_params.get('tanggal') or '') or timezone.localdate()
        kasir_id = request.query_params.get('kasir')
        shift_id = request.query_params.get('shift')

        # Rekap dipisah per unit bisnis (2026-10-14): kasir StarFoto & kasir Star
        # Advertising masing-masing hanya melihat unitnya (scoped_by_unit_bisnis);
        # owner/manager/admin melihat semua, bisa memilih satu unit (?unit_bisnis=),
        # dan mendapat rincian per unit (`per_unit`).
        def per_unit_scope(qs, field):
            qs = scoped_by_unit_bisnis(qs, request.user, field=field)
            return filter_param_unit_bisnis(qs, request, field=field)

        per_unit = {}

        def catat_unit(uid, kunci, nilai, transaksi=0):
            baris = per_unit.setdefault(uid, {
                'total_penjualan': Decimal('0'), 'jumlah_transaksi': 0,
                'total_pendapatan_lain': Decimal('0'), 'total_pengeluaran': Decimal('0'),
            })
            baris[kunci] += nilai
            baris['jumlah_transaksi'] += transaksi

        # --- Pemasukan dari penjualan POS ---
        sales = POSSale.objects.filter(status='paid').prefetch_related('items__product')
        if shift_id:
            # Layar Shift harus menampilkan transaksi dari shift aktif saja.
            # Filter tanggal akan mencampurkan transaksi shift sebelumnya bila
            # kasir membuka shift baru pada hari yang sama.
            sales = sales.filter(shift_id=shift_id)
        else:
            sales = sales.filter(created_at__date=tgl)
        if kasir_id:
            sales = sales.filter(kasir_id=kasir_id)
        sales = per_unit_scope(sales, 'unit_bisnis')

        total_penjualan = Decimal('0')
        total_modal = Decimal('0')
        jumlah_transaksi = 0
        per_metode = {}
        for s in sales:
            total = s.total or Decimal('0')
            total_penjualan += total
            jumlah_transaksi += 1
            metode = s.metode_bayar or 'Cash'
            per_metode[metode] = per_metode.get(metode, Decimal('0')) + total
            catat_unit(s.unit_bisnis_id, 'total_penjualan', total, 1)
            for it in s.items.all():
                if it.product:
                    total_modal += (it.product.harga_beli or Decimal('0')) * (it.qty or Decimal('0'))

        # --- Pemasukan dari DP/pelunasan Order (uang fisik di laci juga) ---
        order_payments = OrderPayment.objects.all()
        if shift_id:
            order_payments = order_payments.filter(shift_id=shift_id)
        else:
            order_payments = order_payments.filter(dibuat_pada__date=tgl)
        if kasir_id:
            order_payments = order_payments.filter(dibuat_oleh_id=kasir_id)
        # Uang DP/pelunasan masuk laci kasir penerimanya -> unit kasir tersebut.
        order_payments = per_unit_scope(order_payments.select_related('dibuat_oleh'), 'dibuat_oleh__unit_bisnis')

        for p in order_payments:
            jumlah = Decimal(str(p.jumlah or 0)) + Decimal(str(p.pembulatan or 0))
            total_penjualan += jumlah
            jumlah_transaksi += 1
            metode = p.metode_pembayaran or 'tunai'
            per_metode[metode] = per_metode.get(metode, Decimal('0')) + jumlah
            catat_unit(p.dibuat_oleh.unit_bisnis_id if p.dibuat_oleh_id else None, 'total_penjualan', jumlah, 1)

        # --- Pendapatan/Pengeluaran lain (CashTransaction) ---
        ct = CashTransaction.objects.select_related('tipe_transaksi', 'staff')
        if shift_id:
            ct = ct.filter(shift_id=shift_id)
        else:
            ct = ct.filter(waktu__date=tgl)
        if kasir_id:
            ct = ct.filter(staff_id=kasir_id)
        ct = per_unit_scope(ct, 'staff__unit_bisnis')

        pendapatan_lain, pengeluaran = [], []
        total_pendapatan_lain = Decimal('0')
        total_pengeluaran = Decimal('0')
        for t in ct:
            entri = {
                'id': t.id,
                'nomor': t.nomor,
                'tipe': t.tipe_transaksi.nama if t.tipe_transaksi else 'Lainnya',
                'jumlah': t.jumlah,
                'catatan': t.catatan,
                'staff': t.staff.username if t.staff else '',
                'waktu': t.waktu,
            }
            uid = t.staff.unit_bisnis_id if t.staff_id else None
            if t.arah == 'pendapatan':
                pendapatan_lain.append(entri)
                total_pendapatan_lain += t.jumlah or Decimal('0')
                catat_unit(uid, 'total_pendapatan_lain', t.jumlah or Decimal('0'))
            else:
                pengeluaran.append(entri)
                total_pengeluaran += t.jumlah or Decimal('0')
                catat_unit(uid, 'total_pengeluaran', t.jumlah or Decimal('0'))

        nama_unit = dict(UnitBisnis.objects.values_list('id', 'nama'))
        total_pemasukan = total_penjualan + total_pendapatan_lain
        laba_kotor = total_penjualan - total_modal
        arus_kas_bersih = total_pemasukan - total_pengeluaran

        return Response({
            'tanggal': tgl.isoformat(),
            'ringkasan': {
                'total_pemasukan': total_pemasukan,
                'total_pengeluaran': total_pengeluaran,
                'total_penjualan': total_penjualan,
                'total_modal': total_modal,
                'laba_kotor': laba_kotor,
                'arus_kas_bersih': arus_kas_bersih,
                'jumlah_transaksi': jumlah_transaksi,
            },
            'penjualan_per_metode': [
                {'metode': k, 'jumlah': v} for k, v in sorted(per_metode.items())
            ],
            'pendapatan_lain': pendapatan_lain,
            'pengeluaran': pengeluaran,
            'unit_bisnis_kasir': getattr(getattr(request.user, 'unit_bisnis', None), 'nama', None),
            'per_unit': [
                {
                    'id': uid,
                    'nama': nama_unit.get(uid) if uid else None,
                    **{k: v for k, v in baris.items()},
                    'arus_kas_bersih': baris['total_penjualan'] + baris['total_pendapatan_lain'] - baris['total_pengeluaran'],
                }
                for uid, baris in sorted(per_unit.items(), key=lambda kv: (kv[0] is None, nama_unit.get(kv[0]) or ''))
            ],
        })

    def _validasi_aturan_pos(self, items, status_val):
        """Terapkan setelan Pengaturan POS sebelum transaksi dibuat.

        Divalidasi di depan (bukan sambil memotong stok) supaya tidak ada
        transaksi setengah jadi saat salah satu item melanggar aturan.
        Mengembalikan pesan error, atau None bila lolos.
        """
        cek_stok = pos_settings.blokir_jual_jika_stok_kosong()
        cek_harga = pos_settings.blokir_harga_dibawah_harga_beli()
        cek_kustom = pos_settings.ext('disable_add_custom_item')
        # Ketiganya harus ikut dalam guard ini. Kalau tidak, aturan item kustom
        # ikut terlewat begitu cek stok & harga sama-sama nonaktif.
        if not (cek_stok or cek_harga or cek_kustom):
            return None

        # Akumulasi qty per produk/varian: 2 baris produk sama harus dijumlahkan
        # dulu, kalau tidak masing-masing lolos padahal totalnya melebihi stok.
        butuh = {}
        for item in items:
            product_id = item.get('product_id')
            if not product_id:
                # Item kustom (non-katalog): tidak punya stok/harga beli untuk
                # divalidasi, jadi hanya aturan boleh-tidaknya yang diperiksa.
                if cek_kustom:
                    return "Penambahan item kustom (non-katalog) dinonaktifkan di Pengaturan POS."
                continue

            product = Product.objects.filter(id=product_id).first()
            if not product:
                return f"Produk dengan id {product_id} tidak ditemukan."
            variant = None
            if item.get('variant_id'):
                variant = ProductVariant.objects.filter(id=item.get('variant_id')).first()

            u = uom.resolve(product, item.get('uom_kode'), item.get('qty', 1),
                            item.get('harga', 0), variant)
            qty_dasar = Decimal(str(u['qty_dasar']))
            harga_dasar = u['harga_dasar']
            if harga_dasar is None:
                harga_dasar = Decimal(str(item.get('harga', 0) or 0))

            if cek_harga and harga_dasar < Decimal(str(product.harga_beli or 0)):
                return (f"'{product.nama}' tidak boleh dijual di bawah harga beli "
                        f"(harga beli Rp {product.harga_beli:,.0f}). "
                        f"Aturan ini aktif di Pengaturan POS.")

            if cek_stok and status_val == 'paid' and product.lacak_inventori:
                kunci = (product.id, variant.id if variant else None)
                b = butuh.setdefault(kunci, {'qty': Decimal('0'), 'produk': product, 'varian': variant})
                b['qty'] += qty_dasar

        if cek_stok and status_val == 'paid':
            for b in butuh.values():
                tersedia = Decimal(str((b['varian'] or b['produk']).qty_stok or 0))
                if b['qty'] > tersedia:
                    nama = b['produk'].nama + (f" ({b['varian'].nama_varian})" if b['varian'] else '')
                    return (f"Stok '{nama}' tidak mencukupi: tersedia {tersedia:g}, "
                            f"dibutuhkan {b['qty']:g}.")
        return None

    def create(self, request, *args, **kwargs):
        # idempotency_key opsional (kalau dikirim client) -- retry
        # jaringan/timeout pada checkout Lunas sebelumnya bisa memposting
        # transaksi dobel (create_sale() tidak punya dedup sama sekali,
        # beda dgn /orders/checkout-pos/ yg sudah punya ini untuk alur DP,
        # ditemukan audit 2026-09-08). Key sama -> kembalikan sale yang
        # SUDAH ada (200), bukan bikin baris baru.
        idem_key = str(request.data.get('idempotency_key') or '').strip()
        if idem_key:
            existing = POSSale.objects.filter(idempotency_key=idem_key).first()
            if existing:
                return Response(self.get_serializer(existing).data, status=status.HTTP_200_OK)

        # _validasi_aturan_pos() sebelumnya tidak pernah dipanggil sama
        # sekali -- setelan Pengaturan POS "blokir jual di bawah harga beli"
        # dan "blokir jual jika stok kosong" tidak punya efek apa pun di
        # server walau sudah aktif (ditemukan audit 2026-09-08).
        items = request.data.get('items') or []
        status_val = request.data.get('status', 'paid')
        error = self._validasi_aturan_pos(items, status_val)
        if error:
            return Response({'error': error}, status=status.HTTP_400_BAD_REQUEST)
        try:
            sale = create_sale(user=request.user, data=request.data)
        except DjangoValidationError as exc:
            # Mis. periode akuntansi sudah ditutup (Tutup Buku) -> jurnal
            # penjualan ditolak. Sebelumnya lolos sebagai 500 polos dan kasir
            # cuma melihat "gagal" tanpa penyebab (2026-09-29). Transaksi
            # dibatalkan utuh (create_sale atomic), tidak ada data setengah jadi.
            pesan = '; '.join(exc.messages) or 'Transaksi ditolak.'
            if 'Tutup Buku' in pesan:
                # Bahasa kasir, tanpa istilah/kode akuntansi.
                pesan = (
                    'Transaksi belum bisa disimpan karena periode pembukuan untuk tanggal ini '
                    'sudah ditutup. Hubungi Owner atau Finance untuk membukanya.'
                )
            return Response({'error': pesan}, status=status.HTTP_400_BAD_REQUEST)
        except IntegrityError:
            # Race sungguhan (2 request idem_key sama nyaris bersamaan lolos
            # cek "existing" di atas keduanya) -- bukan cuma retry berurutan.
            if idem_key:
                existing = POSSale.objects.filter(idempotency_key=idem_key).first()
                if existing:
                    return Response(self.get_serializer(existing).data, status=status.HTTP_200_OK)
            raise
        payload = self.get_serializer(sale).data
        # Peringatan stok menipis (2026-09-24, instruksi user) -- kasir tidak
        # dapat notifikasi apa pun saat stok tembus ambang minimum setelah
        # transaksi. Dihitung di sini (bukan di create_sale()) supaya tidak
        # mengubah kontrak return value create_sale, lihat docstring
        # stok_kritis_warnings di pos_services.py.
        payload['stok_kritis'] = stok_kritis_warnings(
            (item.product, item.variant) for item in sale.items.select_related('product', 'variant').all()
        )
        return Response(payload, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'], permission_classes=[IsOwnerManagerAdminOrKasir])
    @transaction.atomic
    def void(self, request, pk=None):
        """
        POST /api/pos/sales/{id}/void/
        Owner/manager/admin bisa langsung void. Kasir (2026-08-14, sama
        seperti Order — lihat OrderViewSet.batalkan) wajib menyertakan
        `void_request_id` + `otp_code` dari permintaan yang sudah disetujui
        owner lewat /minta-otp-void/.
        """
        from .services.pos_void_otp import ROLE_BYPASS_OTP, PosVoidOtpError, verifikasi_dan_gunakan_otp
        if request.user.role not in ROLE_BYPASS_OTP:
            sale_obj = self.get_object()
            try:
                verifikasi_dan_gunakan_otp(
                    sale=sale_obj, kasir=request.user,
                    void_request_id=request.data.get('void_request_id'),
                    otp_code=request.data.get('otp_code'),
                )
            except PosVoidOtpError as e:
                return Response({'error': str(e)}, status=status.HTTP_403_FORBIDDEN)

        sale = void_sale(sale_id=pk, user=request.user,
                         bahan_terpakai=str(request.data.get('bahan_terpakai', '')).lower() in ('1', 'true', 'ya'))
        return Response(self.get_serializer(sale).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=['get'], url_path='rincian-stok')
    def rincian_stok(self, request, pk=None):
        """GET /api/pos/sales/{id}/rincian-stok/ -- produk & bahan yang terdampak void."""
        from .services.rincian_pengembalian import rincian_pos
        return Response(rincian_pos(self.get_object()))

    @action(detail=True, methods=['post'], url_path='minta-otp-void')
    def minta_otp_void(self, request, pk=None):
        """
        POST /api/pos/sales/{id}/minta-otp-void/
        Kasir mengajukan permintaan void transaksi POS Lunas — perlu
        persetujuan OTP owner (lihat api/services/pos_void_otp.py) sebelum
        /void/ bisa dipanggil. Owner/manager/admin tidak perlu endpoint
        ini, mereka bisa langsung /void/.
        """
        sale = self.get_object()
        alasan = str(request.data.get('alasan') or '').strip()

        from .services.pos_void_otp import ajukan_permintaan_void, PosVoidOtpError
        try:
            void_request = ajukan_permintaan_void(sale=sale, kasir=request.user, alasan=alasan)
        except PosVoidOtpError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

        from .pos_serializers import POSVoidRequestSerializer
        return Response(
            POSVoidRequestSerializer(void_request, context={'request': request}).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=['get'])
    def produksi(self, request):
        """Transaksi POS Lunas yang punya SPK produksi (job dari pos_sale_item),
        belum ditandai diambil pelanggan — padanan `/orders/?status_global=`
        utk panel "Pesanan & Pelunasan" (SiapDiambilPanel.jsx). Status
        'ready'/'proses' dihitung langsung dari status job saat request
        (tidak disimpan), karena logic auto-ready di views/jobs.py sengaja
        cuma menangani job asal order_item (bug ditemukan 2026-08-13 — job
        POS sebelumnya tidak pernah punya representasi status siap-diambil
        sama sekali).
        """
        status_produksi = request.query_params.get('status_produksi')
        sales = (
            self.get_queryset()
            .filter(status='paid', diambil_pada__isnull=True, items__jobs__isnull=False)
            .prefetch_related('items__jobs__tahap__divisi', 'items__jobs__pic_staff')
            .distinct()
        )
        hasil = []
        for sale in sales:
            jobs = [job for item in sale.items.all() for job in item.jobs.all()]
            if not jobs:
                continue
            aktif = any(j.status_pekerjaan in ('antrean', 'dikerjakan', 'kendala') for j in jobs)
            computed_status = 'proses' if aktif else 'ready'
            if status_produksi and computed_status != status_produksi:
                continue
            data = self.get_serializer(sale).data
            data['status_produksi'] = computed_status
            hasil.append(data)
        return Response(hasil)

    @action(detail=True, methods=['post'])
    def selesaikan(self, request, pk=None):
        """Tandai transaksi POS (dengan SPK) sudah diambil pelanggan —
        padanan Order `/orders/{id}/selesaikan/`."""
        sale = self.get_object()
        if sale.diambil_pada:
            return Response({'error': 'Pesanan ini sudah ditandai diambil sebelumnya.'}, status=status.HTTP_400_BAD_REQUEST)
        jobs = [job for item in sale.items.all() for job in item.jobs.all()]
        if not jobs:
            return Response({'error': 'Transaksi ini tidak punya SPK produksi.'}, status=status.HTTP_400_BAD_REQUEST)
        if any(j.status_pekerjaan in ('antrean', 'dikerjakan', 'kendala') for j in jobs):
            return Response({'error': 'Masih ada job produksi yang belum selesai.'}, status=status.HTTP_400_BAD_REQUEST)
        sale.diambil_pada = timezone.now()
        sale.save(update_fields=['diambil_pada'])
        return Response(self.get_serializer(sale).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='tandai-cetak-ulang')
    def tandai_cetak_ulang(self, request, pk=None):
        """POST /api/pos/sales/{id}/tandai-cetak-ulang/ — dipanggil frontend
        (PosHistory.jsx) tiap kali resi ini dicetak ULANG (bukan cetak
        pertama saat transaksi baru selesai) — jejak audit UAT "Cetak ulang
        nota berfungsi dan ditandai sebagai salinan" (2026-09-22): resi
        cetak ulang ditandai "SALINAN" di kertas (ReceiptPrint.jsx/
        qzReceiptHtml.js/qzTmU220Receipt.js), dan di sini dicatat berapa
        kali & kapan terakhir supaya bisa ditelusuri kalau ada dispute nota
        ganda."""
        if pos_settings.ext('disable_reprint'):
            return Response(
                {'error': 'Cetak ulang resi dinonaktifkan di Pengaturan POS.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        sale = self.get_object()
        POSSale.objects.filter(pk=sale.pk).update(
            jumlah_cetak_ulang=F('jumlah_cetak_ulang') + 1,
            terakhir_dicetak_ulang=timezone.now(),
        )
        sale.refresh_from_db(fields=['jumlah_cetak_ulang', 'terakhir_dicetak_ulang'])
        return Response({
            'jumlah_cetak_ulang': sale.jumlah_cetak_ulang,
            'terakhir_dicetak_ulang': sale.terakhir_dicetak_ulang,
        })

    @action(detail=True, methods=['post'], url_path='email-resi',
            permission_classes=[IsOwnerManagerAdminOrKasir])
    def email_resi(self, request, pk=None):
        """POST /api/pos/sales/{id}/email-resi/ {"email": "..."}

        Pakai SMTP yang sama dengan fitur keamanan (OTP login/reset password
        di users/views.py, django.core.mail.send_mail) — bukan integrasi
        baru. Alamat tujuan diambil dari input kasir langsung (bukan
        Contact.email — model Contact tidak punya field itu sama sekali,
        hanya Customer yang tertaut opsional yang punya).
        """
        from django.core.mail import send_mail
        from django.core.validators import validate_email
        from django.core.exceptions import ValidationError as DjangoValidationError

        sale = self.get_object()
        email = str(request.data.get('email') or '').strip()
        try:
            validate_email(email)
        except DjangoValidationError:
            return Response({'error': 'Alamat email tidak valid.'}, status=status.HTTP_400_BAD_REQUEST)

        from .services.pengaturan_cetak import ambil as ambil_cetak, judul_dengan_nomor

        cfg = ambil_cetak()
        subject = judul_dengan_nomor(cfg['judul_email'], sale.nomor, cfg['sembunyikan_nomor'])
        baris_item = '\n'.join(
            f"- {it.nama_snapshot} x{it.qty} = Rp {it.subtotal:,.0f}"
            for it in sale.items.all()
        )
        kepala = [cfg['nama'], cfg['alamat'], f"Telp: {cfg['telepon']}" if cfg['telepon'] else '']
        kepala = '\n'.join(b for b in kepala if b)
        nomor_baris = '' if cfg['sembunyikan_nomor'] else f"Nomor: {sale.nomor}\n"
        message = (
            f"{kepala}\n\n"
            f"{nomor_baris}"
            f"Tanggal: {format_waktu_dokumen(sale.created_at)}\n\n"
            f"{baris_item}\n\n"
            f"Subtotal: Rp {sale.subtotal:,.0f}\n"
            f"Diskon: Rp {hitung_total_diskon_resi(sale):,.0f}\n"
            f"Pajak: Rp {sale.pajak:,.0f}\n"
            f"Total: Rp {sale.total:,.0f}\n"
            f"Metode Bayar: {sale.metode_bayar}\n"
            f"Dibayar: Rp {sale.dibayar:,.0f}\n"
            f"Kembalian: Rp {sale.kembalian:,.0f}\n"
        )
        if cfg['catatan']:
            message += f"\n{cfg['catatan']}\n"
        try:
            send_mail(subject, message, None, [email], fail_silently=False)
        except Exception:
            return Response(
                {'error': 'Layanan email sedang tidak tersedia. Coba lagi nanti.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response({'ok': True, 'message': f'Resi dikirim ke {email}.'})

    @action(detail=True, methods=['post'], url_path='whatsapp-resi',
            permission_classes=[IsOwnerManagerAdminOrKasir])
    def whatsapp_resi(self, request, pk=None):
        """Kirim resi POS melalui instance Evolution API yang aktif.

        Body: {"number": "081234567890"}. Pengiriman dilakukan server-side
        agar UI tidak pernah mengklaim resi terkirim sebelum gateway menerima
        permintaan pengiriman.
        """
        sale = self.get_object()
        result = kirim_resi_pos_whatsapp(
            sale_id=sale.id,
            number=request.data.get('number'),
            otomatis=False,
        )
        if result['status'] == 'skipped' and result.get('reason') == 'invalid_number':
            return Response({'error': 'Nomor WhatsApp tidak valid.'}, status=status.HTTP_400_BAD_REQUEST)
        if not result['ok']:
            return Response(
                {'error': 'Gateway WhatsApp tidak dapat mengirim resi. Coba lagi nanti.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        # Pesan manual dari kasir menahan auto-reply bot sementara untuk nomor ini.
        cache.set(f"wa_handover_{result['number']}", True, timeout=900)
        return Response({'ok': True, 'message': f"Resi dikirim ke WhatsApp {result['number']}."})

    @action(detail=True, methods=['post'], url_path='terbitkan-spk',
            permission_classes=[IsOwnerManagerAdminOrKasir])
    def terbitkan_spk(self, request, pk=None):
        """POST /api/pos/sales/{id}/terbitkan-spk/

        Menerbitkan SPK produksi untuk item transaksi POS — padanan
        /api/orders/{id}/assign/ pada alur pesanan. Dipakai terminal kasir
        saat melayani pesanan custom yang perlu dikerjakan divisi produksi.
        """
        sale = self.get_object()

        if sale.status != 'paid':
            return Response(
                {'error': 'Hanya transaksi lunas yang bisa diterbitkan SPK-nya.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        item_ids = request.data.get('item_ids') or []
        items = sale.items.all()
        if item_ids:
            items = items.filter(pk__in=item_ids)

        try:
            biaya_desain = int(request.data.get('biaya_desain', 0) or 0)
            insentif = int(request.data.get('insentif', 0) or 0)
        except (TypeError, ValueError):
            return Response({'error': 'biaya_desain dan insentif harus berupa angka.'},
                            status=status.HTTP_400_BAD_REQUEST)
        # Insentif hanya wewenang Owner/Manager/Admin (kasir tidak boleh).
        if not spk.boleh_menentukan_insentif(request.user):
            insentif = 0

        try:
            with transaction.atomic():
                staff = spk.resolve_staff(request.data.get('staff_id'), pemohon=request.user)
                deadline = spk.resolve_deadline(request.data.get('deadline'))
                deadline_jam = spk.resolve_deadline_jam(request.data.get('deadline_jam'))
                tahap = spk.resolve_tahap(
                    tahap_id=request.data.get('tahap_id'),
                    divisi_id=request.data.get('divisi_id'),
                    staff=staff,
                    pemohon=request.user,
                )
                jobs = spk.terbitkan(
                    items, field='pos_sale_item', tahap=tahap, staff=staff,
                    biaya_desain=biaya_desain, insentif=insentif, deadline=deadline, deadline_jam=deadline_jam,
                )
        except spk.SpkError as exc:
            return Response({'error': exc.pesan}, status=exc.status_code)

        target = spk.nama_target(staff, tahap)
        return Response({
            'message': f'SPK nota {sale.nomor} berhasil diterbitkan ke {target}.',
            'jobs': jobs,
        }, status=status.HTTP_200_OK)
