import logging
from decimal import Decimal, ROUND_HALF_UP
from rest_framework import serializers
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import QuerySet
from .models import (
    UnitBisnis, Divisi, TahapProses, CustomUser, Contact, Order, OrderItem, JobBoard,
    InventoryItem, RestockHistory, ProductPrice, SystemConfig, FAQ,
    OrderActivityLog, KomplainOrder, KomplainLog, CustomerActivity,
    BillOfMaterials, BoMItem, ShiftTiming, POSAntrianDevice, SaldoKasHarian,
    RingkasanShift, POSPaymentMethod, PengembalianOrder, OrderPayment,
    OrderVoidRequest, OrderReturnRequest
)
from .product_serializers import SaleItemAddonSerializer
from .services.order_stock import potong_stok_order_item
from .qty_format import qty_json
from .protected_media import protected_media_url

logger = logging.getLogger(__name__)

# --- 4.5 Pengembalian Order Serializer (T-208 Revisi 2) ---
class PengembalianOrderSerializer(serializers.ModelSerializer):
    dibuat_oleh_nama = serializers.SerializerMethodField()
    order_nama = serializers.ReadOnlyField(source='order.nama')

    class Meta:
        model = PengembalianOrder
        fields = [
            'id', 'order', 'order_nama', 'tanggal_pengembalian', 'status',
            'catatan', 'nominal_refund', 'items_json', 'tambahan_json',
            'dibuat_oleh', 'dibuat_oleh_nama',
            'dibuat_pada', 'diperbarui_pada', 'stok_dikembalikan_pada',
            'stok_dikembalikan_oleh', 'barang_layak_jual',
        ]
        read_only_fields = [
            'id', 'nominal_refund', 'dibuat_pada', 'diperbarui_pada',
            'stok_dikembalikan_pada', 'stok_dikembalikan_oleh',
        ]

    def get_dibuat_oleh_nama(self, obj):
        if not obj.dibuat_oleh:
            return None
        return obj.dibuat_oleh.first_name or obj.dibuat_oleh.username

    def validate_barang_layak_jual(self, value):
        # Kondisi barang menentukan stok saat retur dikonfirmasi; setelah itu
        # tidak boleh diubah diam-diam (stok sudah/tidak dikembalikan).
        if self.instance and self.instance.status == 'Dikonfirmasi' and value != self.instance.barang_layak_jual:
            raise serializers.ValidationError('Retur sudah dikonfirmasi; kondisi barang tidak bisa diubah.')
        return value

    def update(self, instance, validated_data):
        instance = super().update(instance, validated_data)
        if 'items_json' in validated_data or 'tambahan_json' in validated_data:
            computed = instance.compute_nominal_refund_from_items()
            if computed is not None:
                instance.nominal_refund = computed
                instance.save(update_fields=['nominal_refund'])
        return instance


class OrderPaymentSerializer(serializers.ModelSerializer):
    dibuat_oleh_nama = serializers.SerializerMethodField()
    shift_nama = serializers.ReadOnlyField(source='shift.shift')

    class Meta:
        model = OrderPayment
        fields = [
            'id', 'jumlah', 'pembulatan', 'metode_pembayaran', 'referensi_pembayaran',
            'is_dp', 'shift', 'shift_nama', 'dibuat_oleh', 'dibuat_oleh_nama',
            'dibuat_pada',
        ]
        read_only_fields = fields

    def get_dibuat_oleh_nama(self, obj):
        if not obj.dibuat_oleh:
            return None
        return obj.dibuat_oleh.first_name or obj.dibuat_oleh.username

# --- 1. Master Data Serializers ---
class ShiftTimingSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShiftTiming
        fields = '__all__'

class UnitBisnisSerializer(serializers.ModelSerializer):
    class Meta:
        model = UnitBisnis
        fields = '__all__'

class DivisiSerializer(serializers.ModelSerializer):
    unit_bisnis_nama = serializers.ReadOnlyField(source='unit_bisnis.nama')

    class Meta:
        model = Divisi
        fields = '__all__'

class TahapProsesSerializer(serializers.ModelSerializer):
    divisi_nama = serializers.ReadOnlyField(source='divisi.nama')

    class Meta:
        model = TahapProses
        fields = ['id', 'nama', 'divisi', 'divisi_nama', 'urutan']

# --- 2. Account & User Serializers ---
class CustomUserSerializer(serializers.ModelSerializer):
    divisi_nama = serializers.ReadOnlyField(source='divisi.nama')
    unit_bisnis_nama = serializers.ReadOnlyField(source='unit_bisnis.nama')
    atasan_nama = serializers.ReadOnlyField(source='atasan.username')
    # Nama lengkap untuk daftar & pengurutan karyawan (2026-10-22).
    nama_lengkap = serializers.SerializerMethodField()
    divisi_tambahan_nama = serializers.SerializerMethodField()

    def get_divisi_tambahan_nama(self, obj):
        return [d.nama for d in obj.divisi_tambahan.all()]

    def get_nama_lengkap(self, obj):
        return obj.get_full_name() or obj.username

    class Meta:
        model = CustomUser
        fields = [
            'id', 'username', 'email', 'role', 'divisi', 'divisi_nama', 'no_hp', 'kota',
            'negara', 'alamat', 'bio', 'foto_profil', 'last_login', 'date_joined',
            'status_karyawan', 'jenis_kontrak', 'kontrak_mulai', 'kontrak_selesai',
            'no_kpj', 'bpjs_kes', 'file_pkwt', 'nip', 'unit_bisnis', 'unit_bisnis_nama', 'posisi',
            'atasan', 'atasan_nama', 'is_active', 'diarsipkan', 'nama_lengkap',
            'divisi_tambahan', 'divisi_tambahan_nama',
        ]
        # Arsip hanya lewat aksi /users/{id}/arsip/ (wajib akun nonaktif).
        # Data kontrak dikelola di HR; ERP hanya menampilkan (2026-10-17).
        read_only_fields = ['is_active', 'diarsipkan', 'jenis_kontrak', 'kontrak_mulai', 'kontrak_selesai', 'file_pkwt']

    def to_representation(self, instance):
        rep = super().to_representation(instance)
        # file_pkwt berisi dokumen HR privat - jangan expose URL publik.
        rep['file_pkwt'] = protected_media_url(instance.file_pkwt, self.context.get('request'))
        return rep

    def validate_email(self, value):
        # Email dipakai untuk login (2026-10-12): wajib & unik di antara akun aktif.
        value = (value or '').strip().lower()
        if '@' not in value:
            raise serializers.ValidationError('Email wajib diisi karena dipakai untuk login.')
        lain = CustomUser.objects.filter(email__iexact=value, is_active=True)
        if self.instance is not None:
            lain = lain.exclude(pk=self.instance.pk)
        if lain.exists():
            raise serializers.ValidationError('Email ini sudah dipakai akun lain.')
        return value

    def validate_foto_profil(self, value):
        # Koreksi otomatis orientasi EXIF saat upload supaya foto tidak
        # tampil terbalik/miring (2026-11-22). Lihat services/foto_profil_orientasi.py.
        if value is None:
            return value
        from .services.foto_profil_orientasi import koreksi_orientasi_upload
        return koreksi_orientasi_upload(value)

    def validate(self, attrs):
        # Penempatan kerja harus konsisten: divisi milik satu unit bisnis tidak boleh
        # dipasang ke akun unit bisnis lain. Hanya diperiksa saat divisi/unit_bisnis
        # SEDANG diubah, supaya perubahan lain (kontrak, dsb.) pada akun lama yang
        # datanya belum rapi tidak ikut terblokir.
        if 'divisi' in attrs or 'unit_bisnis' in attrs:
            divisi = attrs['divisi'] if 'divisi' in attrs else getattr(self.instance, 'divisi', None)
            unit = attrs['unit_bisnis'] if 'unit_bisnis' in attrs else getattr(self.instance, 'unit_bisnis', None)
            if divisi is not None and divisi.unit_bisnis_id and unit is not None and divisi.unit_bisnis_id != unit.id:
                raise serializers.ValidationError({
                    'divisi': f"Divisi '{divisi.nama}' milik unit bisnis '{divisi.unit_bisnis.nama}', "
                              f"tidak cocok dengan unit bisnis akun ('{unit.nama}')."
                })
        self._validasi_divisi_tambahan(attrs)
        return super().validate(attrs)

    def _validasi_divisi_tambahan(self, attrs):
        if 'divisi_tambahan' not in attrs and 'unit_bisnis' not in attrs:
            return
        unit = attrs['unit_bisnis'] if 'unit_bisnis' in attrs else getattr(self.instance, 'unit_bisnis', None)
        utama = attrs['divisi'] if 'divisi' in attrs else getattr(self.instance, 'divisi', None)
        if 'divisi_tambahan' in attrs:
            tambahan = attrs['divisi_tambahan']
        else:
            tambahan = list(self.instance.divisi_tambahan.all()) if self.instance else []
        if unit is not None:
            for d in tambahan:
                if d.unit_bisnis_id and d.unit_bisnis_id != unit.id:
                    raise serializers.ValidationError({
                        'divisi_tambahan': f"Divisi '{d.nama}' milik unit bisnis '{d.unit_bisnis.nama}', "
                                           f"tidak cocok dengan unit bisnis akun ('{unit.nama}')."
                    })
        if 'divisi_tambahan' in attrs:
            attrs['divisi_tambahan'] = [d for d in tambahan if utama is None or d.pk != utama.pk]

    def to_internal_value(self, data):
        # Buat salinan mutable jika data adalah QueryDict atau dict
        if hasattr(data, '_mutable'):
            data = data.copy()
        elif isinstance(data, dict):
            data = data.copy()

        # FormData tidak bisa mengirim daftar kosong: satu nilai '' = hapus semua divisi tambahan.
        if hasattr(data, 'getlist') and data.getlist('divisi_tambahan') == ['']:
            data.setlist('divisi_tambahan', [])

        # Bersihkan tanggal kosong menjadi None agar validasi serializer lolos
        for key in ['kontrak_mulai', 'kontrak_selesai']:
            if key in data and data[key] == '':
                data[key] = None
        return super().to_internal_value(data)

    def update(self, instance, validated_data):
        # Update base user model
        instance = super().update(instance, validated_data)

        # Sinkronisasi status_karyawan ke is_active
        if 'status_karyawan' in validated_data:
            if instance.status_karyawan == 'nonaktif':
                instance.is_active = False
            elif instance.status_karyawan in ['aktif', 'cuti']:
                instance.is_active = True
                instance.diarsipkan = False
            instance.save()

        return instance

# Endpoint B-05: Serializer Khusus Pembuatan User dengan Hash Password
class CreateUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser
        fields = ['username', 'password', 'role', 'divisi', 'no_hp', 'nip'] 
        extra_kwargs = {
            'password': {'write_only': True}
        }

    def validate(self, attrs):
        # FIX: Validasi kekuatan password menggunakan Django password validators
        password = attrs.get('password')
        if password:
            # Buat instance user sementara untuk konteks validasi
            temp_user = CustomUser(username=attrs.get('username', ''))
            try:
                validate_password(password, user=temp_user)
            except DjangoValidationError as e:
                raise serializers.ValidationError({'password': list(e.messages)})
        return attrs

    def create(self, validated_data):
        user = CustomUser(
            username=validated_data['username'],
            role=validated_data.get('role', 'staff'),
            divisi=validated_data.get('divisi'),
            no_hp=validated_data.get('no_hp', ''),
            nip=validated_data.get('nip')
        )
        # Hash password sebelum disimpan
        user.set_password(validated_data['password'])
        user.save()
        return user

# --- 2.5 OrderItemShortSerializer (to avoid circular dependency) ---
class OrderItemShortSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = '__all__'

# --- 3. JobBoard Serializer ---
class JobBoardSerializer(serializers.ModelSerializer):
    tahap_nama        = serializers.ReadOnlyField(source='tahap.nama')
    tahap_divisi_nama = serializers.ReadOnlyField(source='tahap.divisi.nama')  # Untuk grouping per divisi
    pic_nama          = serializers.ReadOnlyField(source='pic_staff.username')
    pic_nip           = serializers.ReadOnlyField(source='pic_staff.nip')
    pic_divisi_nama   = serializers.ReadOnlyField(source='pic_staff.divisi.nama') # Fallback grouping
    # Untuk job dari POS, isinya disintesis agar BENTUKNYA sama dengan item
    # pesanan. Papan produksi (ClaimPool, KanbanPersonal, WorkspaceSPK, dst)
    # sudah membaca order_item_detail; dengan begini semuanya ikut jalan tanpa
    # perlu bercabang per sumber di belasan komponen.
    order_item_detail = serializers.SerializerMethodField()

    # SPK bisa berasal dari OrderItem atau POSSaleItem, jadi field turunan di
    # bawah TIDAK boleh menunjuk order_item langsung — job dari POS akan
    # bernilai null dan papan produksi menampilkan baris kosong.
    sumber            = serializers.ReadOnlyField()          # 'order' | 'pos'
    nomor_sumber      = serializers.ReadOnlyField()          # ID order atau nomor nota POS
    nama_produk       = serializers.ReadOnlyField()
    pelanggan_nama    = serializers.SerializerMethodField()
    pelanggan_wa      = serializers.SerializerMethodField()
    order_id          = serializers.SerializerMethodField()
    ukuran            = serializers.SerializerMethodField()
    # Unit bisnis SPK (untuk pengelompokan Papan Kerja): unit pesanan/nota POS asalnya,
    # bila tak ada unit divisi tahapnya.
    unit_bisnis       = serializers.SerializerMethodField()
    unit_bisnis_nama  = serializers.SerializerMethodField()
    # Ringkasan mesin yang dipakai untuk job ini -- ditampilkan di riwayat
    # pekerjaan staff (KanbanPersonal, job 'selesai') supaya staff & owner
    # sama-sama bisa lihat pertanggungjawaban penggunaan mesin per job tanpa
    # buka layar terpisah (fitur 2026-09-09). Baca dari prefetch
    # 'penggunaan_mesin' di JobBoardViewSet.get_queryset() -- JANGAN query
    # ulang di sini (N+1).
    penggunaan_mesin_ringkas = serializers.SerializerMethodField()
    # Rincian insentif per SPK (master Jenis Insentif, 2026-09-30): dibaca
    # staff di papan kerjanya, hanya Manager yang mengubah (endpoint terpisah).
    rincian_insentif = serializers.SerializerMethodField()
    # HPP SPK (produk terjual + bahan terpakai) -- hanya terisi bila viewset menaruh `hpp_map`
    # di context (GET /jobs/?hpp=1 oleh owner/manager/admin, lihat services/hpp_job.py).
    hpp = serializers.SerializerMethodField()
    # Tombol "Bagi ke Operator Lain" di papan kerja hanya boleh tampil kalau
    # insentif otomatis SPK ini qty/m2 (diprorata dengan benar saat split) atau
    # tidak ada aturan insentif sama sekali -- flat/persen akan dobel kalau
    # dibagi (lihat services/insentif_pekerjaan.bisa_dibagi_qty, 2026-11-28).
    bisa_dibagi_operator = serializers.SerializerMethodField()
    # Catatan pelanggan tingkat order, untuk dialog "Lihat Rincian" di Antrean
    # Global (logika di services/job_rincian.py).
    catatan_order = serializers.SerializerMethodField()

    class Meta:
        model = JobBoard
        fields = '__all__'

    def get_catatan_order(self, obj):
        from .services.job_rincian import catatan_order
        return catatan_order(obj)

    def get_bisa_dibagi_operator(self, obj):
        from .services.insentif_pekerjaan import bisa_dibagi_qty
        return bisa_dibagi_qty(obj)

    def get_hpp(self, obj):
        peta = self.context.get('hpp_map')
        if not peta or obj.id not in peta:
            return None
        nilai = peta[obj.id]
        produk, bahan = int(round(nilai['produk'])), int(round(nilai['bahan']))
        return {'produk': produk, 'bahan': bahan, 'total': produk + bahan}

    def get_rincian_insentif(self, obj):
        return [
            {'id': r.id, 'jenis': r.jenis_id, 'nama': r.nama, 'nominal': r.nominal,
             'catatan': r.catatan, 'otomatis': r.otomatis}
            for r in obj.rincian_insentif.all()
        ]

    def get_penggunaan_mesin_ringkas(self, obj):
        entries = obj.penggunaan_mesin.all() if hasattr(obj, 'penggunaan_mesin') else []
        result = []
        for entry in entries:
            basis = entry.mesin.basis_pencatatan if entry.mesin else 'lembar'
            if basis == 'meter':
                detail = f"{entry.panjang_bahan_meter or 0} m"
                if entry.jenis_bahan:
                    detail += f" — {entry.jenis_bahan}"
            elif basis == 'lainnya':
                detail = entry.catatan_konfirmasi or '-'
            else:
                parts = []
                if entry.lembar_color:
                    parts.append(f"{entry.lembar_color} color")
                if entry.lembar_mono:
                    parts.append(f"{entry.lembar_mono} mono")
                detail = ' / '.join(parts) if parts else '0'
            result.append({
                'mesin_nama': entry.mesin.nama if entry.mesin else '-',
                'detail': detail,
                'kondisi_hasil': entry.kondisi_hasil,
            })
        return result

    def get_fields(self):
        fields = super().get_fields()
        request = self.context.get('request')
        role = getattr(getattr(request, 'user', None), 'role', '')
        if role not in ('owner', 'manager', 'admin'):
            for name in ('insentif', 'biaya_desain', 'deadline', 'deadline_jam', 'pic_staff', 'order_item', 'pos_sale_item', 'tahap', 'qty_dikerjakan'):
                if name in fields:
                    fields[name].read_only = True
        return fields

    def get_order_item_detail(self, obj):
        if obj.order_item_id:
            return OrderItemShortSerializer(obj.order_item).data
        if not obj.pos_sale_item_id:
            return None
        item = obj.pos_sale_item
        # Nota POS tidak punya dimensi/bahan seperti item pesanan; field itu
        # dikosongkan agar tampilan papan tetap konsisten, bukan hilang.
        return {
            'id': item.id,
            'order': None,
            'jenis_produk': item.nama_snapshot,
            'bahan': '',
            'panjang': 0,
            'lebar': 0,
            'qty': item.qty,
            'harga_jual': item.harga_snapshot,
            'keterangan_detail': item.catatan or '',
            'sumber': 'pos',
            'nomor_nota': item.sale.nomor,
        }

    def get_pelanggan_nama(self, obj):
        pelanggan = obj.pelanggan
        if not pelanggan:
            return 'Pelanggan Umum'
        # Order menyimpan nama langsung; POS menautkan ke Contact.
        return getattr(pelanggan, 'nama', None) or 'Pelanggan Umum'

    def get_pelanggan_wa(self, obj):
        pelanggan = obj.pelanggan
        return getattr(pelanggan, 'nomor_wa', None) if pelanggan else None

    def get_order_id(self, obj):
        # Hanya job dari alur order yang punya ID order; POS pakai nomor_sumber.
        return obj.order_item.order.id if obj.order_item_id else None

    @staticmethod
    def _unit_job(obj):
        unit = None
        if obj.order_item_id:
            unit = obj.order_item.order.unit_bisnis
        elif obj.pos_sale_item_id:
            unit = obj.pos_sale_item.sale.unit_bisnis
        if unit is None and obj.tahap_id and obj.tahap.divisi_id:
            unit = obj.tahap.divisi.unit_bisnis
        return unit

    def get_unit_bisnis(self, obj):
        unit = self._unit_job(obj)
        return unit.id if unit else None

    def get_unit_bisnis_nama(self, obj):
        unit = self._unit_job(obj)
        return unit.nama if unit else None

    def get_ukuran(self, obj):
        item = obj.order_item
        if item and item.panjang > 0 and item.lebar > 0:
            return f"{item.panjang} x {item.lebar} m"
        return "-"

# --- 4. Order Item Serializer (Detail Pecahan) ---
class QtyPesananField(serializers.DecimalField):
    """Qty item pesanan: kolom desimal (4 angka) tetapi API tetap mengirim bilangan (1 / 2.5), bukan string '1.0000'."""

    def to_representation(self, value):
        return qty_json(value)


class OrderItemSerializer(serializers.ModelSerializer):
    qty = QtyPesananField(max_digits=12, decimal_places=4, required=False)

    jobs = JobBoardSerializer(many=True, read_only=True) # Nested JobBoard
    addons = SaleItemAddonSerializer(many=True, read_only=True)
    insentif = serializers.SerializerMethodField()
    biaya_desain = serializers.SerializerMethodField()
    # Turunan dari FK product (opsional) — dipakai layar pesanan & laporan penjualan.
    product_nama = serializers.ReadOnlyField(source='product.nama')
    product_sku = serializers.ReadOnlyField(source='product.sku')
    brand_nama = serializers.ReadOnlyField(source='product.brand.nama')
    kategori_nama = serializers.ReadOnlyField(source='product.kategori.nama')
    variant_nama = serializers.ReadOnlyField(source='variant.nama_varian')
    paket_nama = serializers.ReadOnlyField(source='paket.nama')
    paket_sku = serializers.ReadOnlyField(source='paket.sku')

    class Meta:
        model = OrderItem
        fields = '__all__'
        # Luas otomatis dihitung backend. stok_dikurangi HANYA boleh diset oleh
        # server saat benar-benar memotong stok (lihat services/order_stock.py) —
        # kalau writable, klien bisa kirim True untuk diam-diam melewati potong
        # stok, atau False untuk memicu potong dobel.
        read_only_fields = ['luas', 'stok_dikurangi']

    @staticmethod
    def _job_pertama(obj):
        # Dari relasi yang sudah di-prefetch (sama dengan .first(): pk terkecil), tanpa query per item.
        jobs = list(obj.jobs.all())
        return min(jobs, key=lambda j: j.pk) if jobs else None

    def get_insentif(self, obj):
        job = self._job_pertama(obj)
        return job.insentif if job else 0

    def get_biaya_desain(self, obj):
        job = self._job_pertama(obj)
        return job.biaya_desain if job else 0

    def validate(self, attrs):
        """Paket WA/admin tidak boleh membawa harga yang ditentukan browser."""
        qty = attrs.get('qty', getattr(self.instance, 'qty', 1))
        if qty is None or qty <= 0:
            raise serializers.ValidationError({'qty': 'Qty harus lebih dari nol.'})

        package = attrs.get('paket') or getattr(self.instance, 'paket', None)
        if package and Decimal(str(qty)) != Decimal(str(qty)).to_integral_value():
            raise serializers.ValidationError({'qty': 'Qty paket harus bilangan bulat.'})
        product = attrs.get('product') or getattr(self.instance, 'product', None)
        if (not package and product is not None and product.lacak_inventori
                and Decimal(str(qty)) != Decimal(str(qty)).quantize(Decimal('0.01'))):
            raise serializers.ValidationError({'qty': 'Qty produk berstok maksimal 2 angka di belakang koma.'})
        if not package:
            return attrs

        order = attrs.get('order') or getattr(self.instance, 'order', None)
        qty = attrs.get('qty', getattr(self.instance, 'qty', 1))
        from .services.package_sales import resolve_package_for_sale
        package, qty_decimal, unit_price = resolve_package_for_sale(
            package.pk, qty, channel='wa' if getattr(order, 'sumber', '') == 'wa' else 'online',
        )
        attrs['paket'] = package
        attrs['product'] = None
        attrs['variant'] = None
        attrs['jenis_produk'] = package.nama
        attrs['harga_jual'] = int((unit_price * qty_decimal).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
        return attrs

    def create(self, validated_data):
        from . import spk
        current_user = validated_data.pop('_current_user', None)
        request = self.context.get('request')
        insentif_val = 0
        biaya_desain_val = 0
        addon_specs = None
        if request and request.data:
            if spk.boleh_menentukan_insentif(request.user):
                try: insentif_val = int(request.data.get('insentif', 0) or 0)
                except (ValueError, TypeError): pass
            try: biaya_desain_val = int(request.data.get('biaya_desain', 0) or 0)
            except (ValueError, TypeError): pass
            addon_specs = request.data.get('addons') or request.data.get('addon_ids')

        instance = OrderItem(**validated_data)
        if current_user:
            instance._current_user = current_user
        instance.save()
        potong_stok_order_item(instance, current_user)

        # Add-on per item — sebelumnya endpoint /order-items/ (dipakai form
        # Antrean WA) tidak punya jalur addon sama sekali, beda dari
        # checkout-pos() yang sudah punya lewat resolve_addons/apply_addons
        # (M6: harga & qty addon SELALU dihitung ulang di server dari
        # Addon.harga, payload klien cuma bawa id). Ditambahkan lewat audit
        # produksi 2026-09-05.
        if addon_specs and instance.product_id:
            from . import pos_settings
            from django.utils import timezone as _tz
            from .services.addon_sales import resolve_addons, apply_addons
            addons = resolve_addons(addon_specs, instance.product, default_qty=instance.qty)
            if addons:
                addon_total = apply_addons(
                    addons=addons, user=current_user, tanggal=_tz.localdate(),
                    order_item=instance, order=instance.order,
                    deduct_stock=pos_settings.pos_mengurangi_stok(),
                )
                if addon_total:
                    instance.harga_jual = (instance.harga_jual or 0) + int(addon_total)
                    instance.save(update_fields=['harga_jual'])

        # Create default job if needed
        from api.models import TahapProses, JobBoard
        tahap_awal = TahapProses.objects.order_by('urutan').first()
        if tahap_awal:
            JobBoard.objects.create(
                order_item=instance,
                tahap=tahap_awal,
                status_pekerjaan='antrean',
                insentif=insentif_val,
                biaya_desain=biaya_desain_val
            )
        return instance

    def update(self, instance, validated_data):
        from . import spk
        current_user = validated_data.pop('_current_user', None)
        request = self.context.get('request')
        insentif_val = None
        biaya_desain_val = None
        if request and request.data:
            if 'insentif' in request.data and spk.boleh_menentukan_insentif(request.user):
                try: insentif_val = int(request.data.get('insentif', 0) or 0)
                except (ValueError, TypeError): pass
            if 'biaya_desain' in request.data:
                try: biaya_desain_val = int(request.data.get('biaya_desain', 0) or 0)
                except (ValueError, TypeError): pass

        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        if current_user:
            instance._current_user = current_user
        instance.save()
        potong_stok_order_item(instance, current_user)

        if insentif_val is not None or biaya_desain_val is not None:
            jobs = instance.jobs.all()
            if jobs.exists():
                from .services import insentif_pekerjaan
                for job in jobs:
                    if biaya_desain_val is not None:
                        job.biaya_desain = biaya_desain_val
                        job.save()
                    # Insentif lewat rincian (baris manual); SPK selesai terkunci.
                    if insentif_val is not None and job.status_pekerjaan != 'selesai' and job.insentif != insentif_val:
                        insentif_pekerjaan.atur_total(job, insentif_val, current_user)
            else:
                from api.models import TahapProses, JobBoard
                tahap_awal = TahapProses.objects.order_by('urutan').first()
                if tahap_awal:
                    JobBoard.objects.create(
                        order_item=instance,
                        tahap=tahap_awal,
                        status_pekerjaan='antrean',
                        insentif=insentif_val or 0,
                        biaya_desain=biaya_desain_val or 0
                    )
        return instance

class OrderActivityLogSerializer(serializers.ModelSerializer):
    # SerializerMethodField, BUKAN ReadOnlyField(source='user.username'): kalau
    # akun pembuat log dihapus (user=SET_NULL → None), source berujung None
    # membuat DRF MEMBUANG field-nya dari JSON, bukan mengirim null. Frontend
    # lalu kehilangan nama & email dan menambalnya dengan alamat hardcoded.
    # Method field menjamin key-nya selalu ada, bernilai None saat user kosong.
    user_nama = serializers.SerializerMethodField()
    user_email = serializers.SerializerMethodField()
    waktu_formatted = serializers.SerializerMethodField()

    class Meta:
        model = OrderActivityLog
        fields = ['id', 'user', 'user_nama', 'user_email', 'tindakan', 'keterangan', 'waktu', 'waktu_formatted']

    def get_user_nama(self, obj):
        return obj.user.username if obj.user else None

    def get_user_email(self, obj):
        return obj.user.email if obj.user else None

    def get_waktu_formatted(self, obj):
        return obj.waktu.strftime('%Y-%m-%d %H:%M:%S')


class OrderVoidRequestSerializer(serializers.ModelSerializer):
    diminta_oleh_nama = serializers.SerializerMethodField()
    disetujui_oleh_nama = serializers.SerializerMethodField()
    order_nama = serializers.ReadOnlyField(source='order.nama')
    order_total = serializers.ReadOnlyField(source='order.total_harga')  # Riwayat Void kasir
    otp_code = serializers.SerializerMethodField()
    kadaluarsa = serializers.SerializerMethodField()

    class Meta:
        model = OrderVoidRequest
        fields = [
            'id', 'order', 'order_nama', 'order_total', 'diminta_oleh', 'diminta_oleh_nama',
            'alasan', 'status', 'otp_code', 'disetujui_oleh', 'disetujui_oleh_nama',
            'alasan_tolak', 'dibuat_pada', 'disetujui_pada', 'kadaluarsa_pada',
            'digunakan_pada', 'kadaluarsa',
        ]
        read_only_fields = fields

    def get_diminta_oleh_nama(self, obj):
        return obj.diminta_oleh.username if obj.diminta_oleh else None

    def get_disetujui_oleh_nama(self, obj):
        return obj.disetujui_oleh.username if obj.disetujui_oleh else None

    def get_kadaluarsa(self, obj):
        from django.utils import timezone as _tz
        return bool(obj.kadaluarsa_pada and _tz.now() > obj.kadaluarsa_pada)

    def get_otp_code(self, obj):
        # Kode cuma boleh terlihat owner/manager (approver) ATAU kasir yang
        # mengajukan permintaan ini sendiri, dan hanya saat statusnya
        # 'disetujui' & belum kadaluarsa — supaya role/kasir lain tidak bisa
        # intip kode lewat endpoint list milik orang lain.
        request = self.context.get('request')
        user = getattr(request, 'user', None) if request else None
        if not user or obj.status != 'disetujui' or self.get_kadaluarsa(obj):
            return ''
        if getattr(user, 'role', '') in ('owner', 'manager'):
            return obj.otp_code
        if obj.diminta_oleh_id == getattr(user, 'id', None):
            return obj.otp_code
        return ''


class OrderReturnRequestSerializer(serializers.ModelSerializer):
    diminta_oleh_nama = serializers.SerializerMethodField()
    disetujui_oleh_nama = serializers.SerializerMethodField()
    order_nama = serializers.ReadOnlyField(source='order.nama')
    otp_code = serializers.SerializerMethodField()
    kadaluarsa = serializers.SerializerMethodField()

    class Meta:
        model = OrderReturnRequest
        fields = [
            'id', 'order', 'order_nama', 'diminta_oleh', 'diminta_oleh_nama',
            'alasan', 'status', 'otp_code', 'disetujui_oleh', 'disetujui_oleh_nama',
            'alasan_tolak', 'dibuat_pada', 'disetujui_pada', 'kadaluarsa_pada',
            'digunakan_pada', 'kadaluarsa',
        ]
        read_only_fields = fields

    def get_diminta_oleh_nama(self, obj):
        return obj.diminta_oleh.username if obj.diminta_oleh else None

    def get_disetujui_oleh_nama(self, obj):
        return obj.disetujui_oleh.username if obj.disetujui_oleh else None

    def get_kadaluarsa(self, obj):
        from django.utils import timezone as _tz
        return bool(obj.kadaluarsa_pada and _tz.now() > obj.kadaluarsa_pada)

    def get_otp_code(self, obj):
        # Sama pola dengan OrderVoidRequestSerializer -- kode cuma boleh
        # terlihat owner/manager (approver) ATAU kasir yang mengajukan
        # permintaan ini sendiri, dan hanya saat statusnya 'disetujui' &
        # belum kadaluarsa.
        request = self.context.get('request')
        user = getattr(request, 'user', None) if request else None
        if not user or obj.status != 'disetujui' or self.get_kadaluarsa(obj):
            return ''
        if getattr(user, 'role', '') in ('owner', 'manager'):
            return obj.otp_code
        if obj.diminta_oleh_id == getattr(user, 'id', None):
            return obj.otp_code
        return ''


# --- 5. Order Serializer (Induk Nota) ---
class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    activity_logs = OrderActivityLogSerializer(many=True, read_only=True)
    payments = OrderPaymentSerializer(many=True, read_only=True)
    pengembalian_aktif = serializers.SerializerMethodField()
    daftar_pengembalian = PengembalianOrderSerializer(many=True, read_only=True)
    customer_total_spent = serializers.SerializerMethodField()
    customer_total_orders = serializers.SerializerMethodField()
    hpp_bahan = serializers.SerializerMethodField()
    margin_persen = serializers.SerializerMethodField()
    kupon_kode = serializers.CharField(write_only=True, required=False, allow_null=True)
    diskon_kupon = serializers.IntegerField(write_only=True, required=False, default=0)
    diskon_total = serializers.SerializerMethodField()
    kupon_info = serializers.SerializerMethodField()
    dilayani_oleh_nama = serializers.SerializerMethodField()
    # Nama sales pembuat order dari CRM (2026-09-27), untuk kartu Antrean.
    crm_sales_nama = serializers.SerializerMethodField()
    kode_pelanggan = serializers.SerializerMethodField()
    unit_bisnis_nama = serializers.ReadOnlyField(source='unit_bisnis.nama')

    class Meta:
        model = Order
        fields = [
            'id', 'waktu', 'nomor_wa', 'nama', 'kode_pelanggan', 'status_global', 'sumber', 'catatan_pelanggan',
            'items', 'activity_logs', 'payments', 'dp_dibayar', 'diskon_persen', 'total_harga', 'sisa_tagihan', 'metode_pembayaran',
            'customer_total_spent', 'customer_total_orders',
            'hpp_bahan', 'margin_persen',
            'kupon_kode', 'diskon_kupon', 'kupon_info',
            'diskon_total',
            'dilayani_oleh', 'dilayani_oleh_nama', 'crm_sales_nama',
            'unit_bisnis', 'unit_bisnis_nama',
            'metode_diskon', 'diskon_otomatis', 'diskon_manual',
            # Metadata & Pengiriman (T-209 Revisi 2)
            'email_pelanggan', 'alamat_pelanggan', 'kurir_pengiriman', 'layanan_pengiriman',
            'tanggal_pengiriman', 'toko_dropship', 'pengirim_dropship', 'telepon_dropship',
            'jatuh_tempo', 'catatan_footer',
            # Pengembalian / Return Order (T-208 Revisi 2)
            'pengembalian_aktif', 'daftar_pengembalian',
            # Reorder human error (menu Riwayat Kasir, 2026-09-24)
            'reorder_dari',
        ]
        extra_kwargs = {
            'id': {'read_only': True},
            'waktu': {'required': False},
            'total_harga': {'read_only': True},  # Biarkan backend yang menjumlahkan totalnya
            'diskon_manual': {'read_only': True},  # hanya diisi checkout-pos (diskon custom kasir)
            'sisa_tagihan': {'read_only': True}, # Backend auto kurang total dengan DP
            # Provenans order (wa/pos/manual) hanya boleh diset server saat
            # dibuat (form WA, checkout_pos, dst) — bukan dari payload klien.
            'sumber': {'read_only': True},
            # unit_bisnis diisi otomatis dari dilayani_oleh (lihat Order.save()),
            # bukan dipilih manual dari client.
            'unit_bisnis': {'read_only': True},
            # Cuma diset server-side lewat checkout-pos (param reorder_dari),
            # bukan lewat PATCH generik.
            'reorder_dari': {'read_only': True},
        }

    def get_pengembalian_aktif(self, obj):
        aktif = [r for r in obj.daftar_pengembalian.all() if r.status != 'Batal']
        retur = min(aktif, key=lambda r: r.pk) if aktif else None
        if retur:
            return PengembalianOrderSerializer(retur, context=self.context).data
        return None

    def _semua_order(self, obj):
        """Semua order yang sedang diserialisasi (satu halaman daftar), atau [obj] bila tunggal.
        Child serializer dari many=True menyimpan daftarnya di `parent.instance`."""
        sumber = getattr(getattr(self, 'parent', None), 'instance', None)
        if sumber is None:
            sumber = self.instance
        if isinstance(sumber, (list, tuple)):
            return list(sumber)
        if isinstance(sumber, QuerySet):
            return list(sumber)  # sudah terisi saat daftar diserialisasi: tanpa query baru
        return [obj]

    def _get_contact(self, nomor_wa, obj=None):
        """Contact di-cache per request. Sebelumnya tiap order memanggil
        Contact.objects.get() dua kali (total_spent + total_order), sehingga
        daftar 8 order saja sudah 16 query hanya untuk data pelanggan.
        Kini satu query untuk seluruh halaman (bukan satu per order)."""
        cache = self.context.setdefault('_contact_cache', {})
        if nomor_wa not in cache:
            nomor_semua = {nomor_wa}
            if obj is not None:
                nomor_semua.update(o.nomor_wa for o in self._semua_order(obj))
            for c in Contact.objects.filter(nomor_wa__in=nomor_semua).select_related('customer'):
                cache[c.nomor_wa] = c
            for n in nomor_semua:
                cache.setdefault(n, None)
        return cache[nomor_wa]

    def get_customer_total_spent(self, obj):
        contact = self._get_contact(obj.nomor_wa, obj)
        return contact.total_spent if contact else 0

    def get_customer_total_orders(self, obj):
        contact = self._get_contact(obj.nomor_wa, obj)
        return contact.total_order if contact else 0

    def get_kode_pelanggan(self, obj):
        """Kode member bila kontak WA ini sudah ditautkan ke pelanggan.

        Nomor WhatsApp adalah data kontak, bukan kode pelanggan. Order dari WA
        memang boleh belum tertaut ke master pelanggan, sehingga nilai kosong
        sengaja dikirim sebagai kosong agar UI menampilkan tanda "-", bukan
        mengisi kolom kode dengan data yang keliru.
        """
        contact = self._get_contact(obj.nomor_wa, obj)
        customer = getattr(contact, 'customer', None) if contact else None
        return (getattr(customer, 'kode_pelanggan', '') or '').strip()

    def get_crm_sales_nama(self, obj):
        if obj.sumber != 'crm':
            return None
        asal = getattr(obj, 'asal_crm', None)
        if asal is None:
            return None
        return asal.sales_nama or asal.crm_username or None

    def get_dilayani_oleh_nama(self, obj):
        u = obj.dilayani_oleh
        if not u:
            return None
        return (f"{u.first_name} {u.last_name}".strip() or u.username)

    def _job_ids(self, obj):
        """Job milik order ini lewat relasi yang sudah di-prefetch viewset,
        sehingga tidak menambah query."""
        return [job.id for item in obj.items.all() for job in item.jobs.all()]

    def _hpp_per_job(self, obj):
        """Peta job_id -> biaya bahan, dibangun SEKALI per request.

        Sebelumnya tiap job menjalankan query RestockHistory sendiri
        (`keterangan__icontains='Job #<id>'`), jadi daftar order = puluhan query.
        Sekarang seluruh riwayat job yang relevan diambil satu kali lalu
        dicocokkan di memori.
        """
        if '_hpp_index' in self.context:
            return self.context['_hpp_index']

        # Kumpulkan job dari SEMUA order yang sedang diserialisasi (bukan hanya
        # order ini) supaya cukup satu query untuk seluruh halaman.
        try:
            semua = self._semua_order(obj)
        except Exception:
            semua = [obj]
        job_ids = set()
        for o in semua:
            try:
                job_ids.update(self._job_ids(o))
            except Exception:
                pass
        job_ids.update(self._job_ids(obj))

        idx = {}
        if job_ids:
            import re as _re
            pola = _re.compile(r'Job #(\d+)')
            # Hanya riwayat milik job yang sedang ditampilkan (bukan seluruh riwayat bahan).
            ids = '|'.join(str(i) for i in sorted(job_ids))
            qs = RestockHistory.objects.filter(
                delta__lt=0, keterangan__regex=rf'Job #({ids})([^0-9]|$)',
            )
            for h in qs.select_related('item'):
                m = pola.search(h.keterangan or '')
                if not m:
                    continue
                jid = int(m.group(1))
                if jid in job_ids:
                    idx[jid] = idx.get(jid, 0.0) + abs(h.delta) * (h.item.cost_per_unit or 0)
        self.context['_hpp_index'] = idx
        return idx

    def get_hpp_bahan(self, obj):
        """HPP bahan baku order, dari peta job yang dibangun sekali per request.

        Di-cache per order karena get_margin_persen memanggil ulang fungsi ini."""
        cache = self.context.setdefault('_hpp_cache', {})
        if obj.id in cache:
            return cache[obj.id]
        try:
            idx = self._hpp_per_job(obj)
            total_hpp = sum(idx.get(jid, 0.0) for jid in self._job_ids(obj))
            cache[obj.id] = round(total_hpp)
            return cache[obj.id]
        except Exception:
            logger.exception("Gagal menghitung HPP bahan baku")
            cache[obj.id] = 0
            return 0

    def get_margin_persen(self, obj):
        """Persentase margin keuntungan: (Omset - HPP) / Omset * 100"""
        try:
            hpp = self.get_hpp_bahan(obj)
            omset = obj.total_harga or 0
            if omset <= 0:
                return None
            margin = round(((omset - hpp) / omset) * 100, 1)
            return margin
        except Exception as e:
            logger.exception("Gagal menghitung margin persen")
            return None

    def get_kupon_info(self, obj):
        try:
            from api.marketing_models import CouponUsage
            usages = list(obj.coupon_usages.all())  # di-prefetch viewset (kupon sudah ikut)
            usage = min(usages, key=lambda u: u.pk) if usages else None
            if usage and usage.kupon:
                return {
                    'kode': usage.kupon.kode,
                    'judul': usage.kupon.judul,
                    'nilai_diskon': float(usage.nilai_diskon)
                }
        except Exception:
            pass
        return None

    def get_diskon_total(self, obj):
        # Gunakan perhitungan invoice yang sama agar nilai pada respons kasir,
        # cetak invoice, dan PDF WhatsApp tidak pernah berbeda (termasuk
        # snapshot diskon item pada order lama).
        from .services.order_invoice_whatsapp import hitung_ringkasan_invoice_dp
        return hitung_ringkasan_invoice_dp(obj)['diskon_total']

    def create(self, validated_data):
        current_user = validated_data.pop('_current_user', None)
        validated_data.pop('kupon_kode', None)
        validated_data.pop('diskon_kupon', None)
        instance = Order(**validated_data)
        if current_user:
            instance._current_user = current_user
        instance.save()
        return instance

# --- 6. Contact & Pendukung ---
class ContactSerializer(serializers.ModelSerializer):
    total_piutang = serializers.SerializerMethodField()
    # Info akun member (Customer) yang tertaut — untuk loyalty point di POS.
    member_nama = serializers.ReadOnlyField(source='customer.nama')
    member_poin = serializers.SerializerMethodField()
    # Tipe Pelanggan (Customer.customer_group) — sebelumnya tidak diekspos sama
    # sekali di sini, jadi daftar pelanggan Kasir selalu tampil "Guest" walau
    # akun member-nya sudah punya kategori (Agen/MOU/dst) di modul Pelanggan.
    customer_group = serializers.SerializerMethodField()
    customer_group_nama = serializers.SerializerMethodField()

    class Meta:
        model = Contact
        fields = ['nomor_wa', 'nama', 'total_order', 'total_spent', 'last_order', 'keterangan',
                  'total_piutang', 'handover_to_staff', 'customer', 'member_nama', 'member_poin',
                  'customer_group', 'customer_group_nama']

    def get_member_poin(self, obj):
        return obj.customer.loyalty_points if obj.customer_id else None

    def get_customer_group(self, obj):
        return obj.customer.customer_group_id if obj.customer_id else None

    def get_customer_group_nama(self, obj):
        if obj.customer_id and obj.customer.customer_group_id:
            return obj.customer.customer_group.nama
        return None

    def get_total_piutang(self, obj):
        if hasattr(obj, 'annotated_piutang'):
            return obj.annotated_piutang or 0
        from django.db.models import Sum
        result = Order.objects.filter(
            nomor_wa=obj.nomor_wa
        ).exclude(status_global='batal').aggregate(total=Sum('sisa_tagihan'))['total']
        return result or 0

# --- 7. Inventory Serializer ---
class RestockHistorySerializer(serializers.ModelSerializer):
    user_nama = serializers.ReadOnlyField(source='user.username')
    # Nama lengkap pelaku untuk log riwayat bahan (2026-09-26).
    user_nama_lengkap = serializers.SerializerMethodField()

    def get_user_nama_lengkap(self, obj):
        if not obj.user_id:
            return 'Sistem'
        return obj.user.get_full_name() or obj.user.username

    class Meta:
        model = RestockHistory
        fields = ['id', 'delta', 'stok_awal', 'stok_akhir', 'keterangan', 'waktu', 'user_nama', 'user_nama_lengkap']

class InventoryItemSerializer(serializers.ModelSerializer):
    # id auto-generate di backend, tidak perlu dikirim client
    id         = serializers.CharField(read_only=True)
    is_kritis  = serializers.SerializerMethodField()
    nilai_stok = serializers.SerializerMethodField()
    history    = RestockHistorySerializer(many=True, read_only=True)

    def get_is_kritis(self, obj):
        return obj.stok < obj.min_stok

    def get_nilai_stok(self, obj):
        return round(obj.stok * obj.cost_per_unit, 2)

    def validate(self, attrs):
        # Bahan tertaut produk: stok mengikuti produk sumber, tidak diedit langsung
        # (2026-09-26, lihat views/inventory.py::pesan_bahan_tertaut).
        inst = self.instance
        if inst is not None and inst.product_id and 'stok' in attrs and float(attrs['stok']) != float(inst.stok):
            from .views.inventory import pesan_bahan_tertaut
            raise serializers.ValidationError({'stok': pesan_bahan_tertaut(inst)})
        return attrs

    class Meta:
        model  = InventoryItem
        fields = '__all__'


class ProductPriceSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductPrice
        fields = '__all__'

# FIX: Rename dari AppConfigSerializer -> SystemConfigSerializer sesuai perubahan nama model
class SystemConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = SystemConfig
        fields = '__all__'

# --- 9. Business Settings Serializer ---
class BusinessSettingsSerializer(serializers.Serializer):
    """
    Baca/tulis pengaturan bisnis dari SystemConfig (key-value store).
    Mirip OrgSettingsSerializer di Django CRM, tapi berbasis SystemConfig.
    Divisi digunakan sebagai 'org' — daftar divisi tersedia sebagai metadata.
    """
    nama_bisnis     = serializers.CharField(max_length=200, required=False, allow_blank=True)
    alamat          = serializers.CharField(required=False, allow_blank=True)
    no_telepon      = serializers.CharField(max_length=30, required=False, allow_blank=True)
    mata_uang       = serializers.CharField(max_length=10, required=False, allow_blank=True, default='IDR')
    # BUG FIX: URLField dengan allow_blank=True kadang masih melempar ValidationError
    # untuk string kosong pada beberapa versi DRF. Pakai CharField agar aman.
    logo_url        = serializers.CharField(required=False, allow_blank=True)
    logo_file       = serializers.ImageField(required=False, write_only=True)
    deskripsi       = serializers.CharField(required=False, allow_blank=True)
    # Dicetak di resi/invoice: slogan di bawah nama bisnis & teks cara bayar (rekening).
    tagline         = serializers.CharField(max_length=150, required=False, allow_blank=True)
    info_pembayaran = serializers.CharField(max_length=500, required=False, allow_blank=True)
    
    # Keuangan & Invoice
    ppn_default     = serializers.IntegerField(required=False, default=11)
    invoice_terms   = serializers.CharField(required=False, allow_blank=True, default='')
    order_prefix    = serializers.CharField(max_length=20, required=False, allow_blank=True, default='ORD')
    
    # Kebijakan Karyawan & Payroll
    payroll_jam_masuk = serializers.CharField(max_length=10, required=False, allow_blank=True, default='08:00')
    payroll_jam_keluar = serializers.CharField(max_length=10, required=False, allow_blank=True, default='17:00')
    payroll_toleransi_menit = serializers.IntegerField(required=False, default=15)
    biaya_potongan_terlambat = serializers.IntegerField(required=False, default=1000)
    
    # API & Integrasi Cloud (R2 & SMTP)
    r2_bucket_name  = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    r2_custom_domain = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    smtp_host       = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    smtp_port       = serializers.IntegerField(required=False, default=587)
    smtp_user       = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    smtp_password   = serializers.CharField(max_length=100, required=False, allow_blank=True, default='', write_only=True, style={'input_type': 'password'})

    # Catatan Resi POS Settings
    pos_resi_judul = serializers.CharField(max_length=200, required=False, allow_blank=True, default='Resi Pembelian')
    pos_resi_judul_email = serializers.CharField(max_length=200, required=False, allow_blank=True, default='Resi Pembelian')
    pos_resi_catatan = serializers.CharField(required=False, allow_blank=True, default='Terima Kasih Atas Kunjungan Anda')
    pos_resi_sembunyikan_no_pesanan = serializers.BooleanField(required=False, default=False)

    # Email Laporan POS Settings
    pos_email_penerima = serializers.CharField(required=False, allow_blank=True, default='')
    pos_email_kirim_otomatis = serializers.BooleanField(required=False, default=False)

    # POS Pass Key Settings
    pos_passkey_belum_bayar_aktif = serializers.BooleanField(required=False, default=False)
    pos_passkey_belum_bayar_val = serializers.CharField(max_length=128, required=False, allow_blank=True, write_only=True)
    pos_passkey_sudah_bayar_aktif = serializers.BooleanField(required=False, default=False)
    pos_passkey_sudah_bayar_val = serializers.CharField(max_length=128, required=False, allow_blank=True, write_only=True)
    pos_passkey_diskon_aktif = serializers.BooleanField(required=False, default=False)
    pos_passkey_diskon_val = serializers.CharField(max_length=128, required=False, allow_blank=True, write_only=True)
    pos_passkey_pelanggan_aktif = serializers.BooleanField(required=False, default=False)
    pos_passkey_pelanggan_val = serializers.CharField(max_length=128, required=False, allow_blank=True, write_only=True)

    # POS Extended Settings
    pos_ext_settings = serializers.JSONField(required=False, default=dict)

    # Sistem Stok (Average / FIFO / FIFO & Expired)
    stock_system = serializers.ChoiceField(
        choices=['average', 'fifo', 'fifo_expired'], required=False, default='average')
    stock_transfer_pakai_harga_beli = serializers.BooleanField(required=False, default=False)
    stock_tampilkan_harga_beli_rata2 = serializers.BooleanField(required=False, default=False)
    stock_harga_beli_terakhir = serializers.BooleanField(required=False, default=False)
    uom_multi_enabled = serializers.BooleanField(required=False, default=False)
    pos_stock_mode = serializers.CharField(required=False, allow_blank=True, default='auto')
    stock_alert_emails = serializers.CharField(required=False, allow_blank=True, default='')

    # POS Shift Settings
    pos_shift_aktif = serializers.BooleanField(required=False, default=False)
    pos_shift_kas_awal = serializers.IntegerField(required=False, default=0)
    pos_shift_sembunyikan_setor = serializers.BooleanField(required=False, default=False)
    pos_shift_cek_pesanan_tertahan = serializers.BooleanField(required=False, default=False)

    # POS Pembulatan total penjualan (kelipatan Rp; 0 = mati) & arah (terdekat/atas/bawah)
    pos_pembulatan_aktif = serializers.BooleanField(required=False, default=False)
    pos_pembulatan_kelipatan = serializers.IntegerField(required=False, default=0, min_value=0)
    pos_pembulatan_arah = serializers.ChoiceField(choices=['terdekat', 'atas', 'bawah'], required=False, default='atas')
    pos_pembulatan_arah_diskon = serializers.ChoiceField(choices=['terdekat', 'atas', 'bawah'], required=False, default='bawah')
    pos_pembulatan_breakpoint = serializers.IntegerField(required=False, default=50, min_value=1, max_value=99)
    # 'nota' = dibulatkan sekali untuk total nota (bawaan); 'item' = tiap baris item dibulatkan sendiri
    pos_pembulatan_mode = serializers.ChoiceField(choices=['nota', 'item', 'keduanya'], required=False, default='nota')

    # POS Mode Cek Stok Settings
    pos_stok_blokir_jual_jika_kosong = serializers.BooleanField(required=False, default=True)
    pos_stok_selalu_cek_sebelum_order = serializers.BooleanField(required=False, default=False)
    pos_stok_blokir_hapus_jika_ada = serializers.BooleanField(required=False, default=False)
    pos_stok_transfer_harus_proses_penerima = serializers.BooleanField(required=False, default=False)
    pos_stok_posting_otomatis_laba_rugi = serializers.BooleanField(required=False, default=False)

    # POS Antrian Settings
    pos_antrian_aktif = serializers.BooleanField(required=False, default=False)

    # Peringatan Pekerjaan Macet (PRD-10 UAT): job diam di antrean/dikerjakan
    # lebih dari sekian jam ditandai di Papan Produksi (lihat JobMacetBadge.jsx
    # frontend & JobBoard.dibuat_pada backend).
    job_macet_jam_antrean = serializers.IntegerField(required=False, default=24)
    job_macet_jam_dikerjakan = serializers.IntegerField(required=False, default=8)

    # Metadata: daftar divisi (read-only)
    divisi_list     = serializers.SerializerMethodField()

    FIELD_KEY_MAP = {
        'nama_bisnis':  'bisnis_nama',
        'alamat':       'bisnis_alamat',
        'no_telepon':   'bisnis_no_telepon',
        'mata_uang':    'bisnis_mata_uang',
        'logo_url':     'bisnis_logo_url',
        'deskripsi':    'bisnis_deskripsi',
        'tagline':      'bisnis_tagline',
        'info_pembayaran': 'bisnis_info_pembayaran',
        
        # Keuangan & Invoice
        'ppn_default':   'bisnis_ppn_default',
        'invoice_terms': 'bisnis_invoice_terms',
        'order_prefix':  'bisnis_order_prefix',
        
        # Kebijakan Karyawan & Payroll
        'payroll_jam_masuk':       'payroll_jam_masuk',
        'payroll_jam_keluar':      'payroll_jam_keluar',
        'payroll_toleransi_menit': 'payroll_toleransi_menit',
        'biaya_potongan_terlambat': 'biaya_potongan_terlambat',
        
        # API & Integrasi Cloud
        'r2_bucket_name':   'api_r2_bucket_name',
        'r2_custom_domain': 'api_r2_custom_domain',
        'smtp_host':        'api_smtp_host',
        'smtp_port':        'api_smtp_port',
        'smtp_user':        'api_smtp_user',
        'smtp_password':    'api_smtp_password',
        
        # Catatan Resi POS Settings
        'pos_resi_judul':                  'pos_resi_judul',
        'pos_resi_judul_email':            'pos_resi_judul_email',
        'pos_resi_catatan':                'pos_resi_catatan',
        'pos_resi_sembunyikan_no_pesanan': 'pos_resi_sembunyikan_no_pesanan',
        
        # Email Laporan POS Settings
        'pos_email_penerima':              'pos_email_penerima',
        'pos_email_kirim_otomatis':        'pos_email_kirim_otomatis',

        # POS Pass Key Settings
        'pos_passkey_belum_bayar_aktif':   'pos_passkey_belum_bayar_aktif',
        'pos_passkey_belum_bayar_val':     'pos_passkey_belum_bayar_val',
        'pos_passkey_sudah_bayar_aktif':   'pos_passkey_sudah_bayar_aktif',
        'pos_passkey_sudah_bayar_val':     'pos_passkey_sudah_bayar_val',
        'pos_passkey_diskon_aktif':        'pos_passkey_diskon_aktif',
        'pos_passkey_diskon_val':          'pos_passkey_diskon_val',
        'pos_passkey_pelanggan_aktif':     'pos_passkey_pelanggan_aktif',
        'pos_passkey_pelanggan_val':       'pos_passkey_pelanggan_val',

        # POS Extended Settings
        'pos_ext_settings':                'pos_ext_settings',

        # POS Shift Settings
        'pos_shift_aktif':                 'pos_shift_aktif',
        'pos_shift_kas_awal':              'pos_shift_kas_awal',
        'pos_shift_sembunyikan_setor':      'pos_shift_sembunyikan_setor',
        'pos_shift_cek_pesanan_tertahan':  'pos_shift_cek_pesanan_tertahan',

        # POS Pembulatan
        'pos_pembulatan_aktif':            'pos_pembulatan_aktif',
        'pos_pembulatan_kelipatan':        'pos_pembulatan_kelipatan',
        'pos_pembulatan_arah':             'pos_pembulatan_arah',
        'pos_pembulatan_arah_diskon':      'pos_pembulatan_arah_diskon',
        'pos_pembulatan_breakpoint':       'pos_pembulatan_breakpoint',
        'pos_pembulatan_mode':             'pos_pembulatan_mode',

        # POS Mode Cek Stok Settings
        'pos_stok_blokir_jual_jika_kosong':      'pos_stok_blokir_jual_jika_kosong',
        'pos_stok_selalu_cek_sebelum_order':     'pos_stok_selalu_cek_sebelum_order',
        'pos_stok_blokir_hapus_jika_ada':        'pos_stok_blokir_hapus_jika_ada',
        'pos_stok_transfer_harus_proses_penerima': 'pos_stok_transfer_harus_proses_penerima',
        'pos_stok_posting_otomatis_laba_rugi':   'pos_stok_posting_otomatis_laba_rugi',
        'pos_antrian_aktif':                     'pos_antrian_aktif',
        'job_macet_jam_antrean':                  'job_macet_jam_antrean',
        'job_macet_jam_dikerjakan':               'job_macet_jam_dikerjakan',

        # Sistem Stok
        'stock_system':                          'stock_system',
        'stock_transfer_pakai_harga_beli':       'stock_transfer_pakai_harga_beli',
        'stock_tampilkan_harga_beli_rata2':      'stock_tampilkan_harga_beli_rata2',
        'stock_harga_beli_terakhir':             'stock_harga_beli_terakhir',
        'uom_multi_enabled':                     'uom_multi_enabled',
        'pos_stock_mode':                        'pos_stock_mode',
        'stock_alert_emails':                    'stock_alert_emails',
    }

    def get_divisi_list(self, obj):
        return list(Divisi.objects.values('id', 'nama', 'keterangan'))

    def to_representation(self, instance):
        """Baca semua key bisnis dari SystemConfig."""
        result = {}
        defaults = {
            'tagline': 'Solusi Cetak & Promosi Terpercaya',
            'info_pembayaran': '',
            'ppn_default': 11,
            'invoice_terms': '',
            'order_prefix': 'ORD',
            'payroll_jam_masuk': '08:00',
            'payroll_jam_keluar': '17:00',
            'payroll_toleransi_menit': 15,
            'biaya_potongan_terlambat': 1000,
            'r2_bucket_name': '',
            'r2_custom_domain': '',
            'smtp_host': '',
            'smtp_port': 587,
            'smtp_user': '',
            'smtp_password': '',
            
            # Catatan Resi Defaults
            'pos_resi_judul': 'Resi Pembelian',
            'pos_resi_judul_email': 'Resi Pembelian',
            'pos_resi_catatan': 'Terima Kasih Atas Kunjungan Anda',
            'pos_resi_sembunyikan_no_pesanan': False,
            
            # Email Laporan Defaults
            'pos_email_penerima': '',
            'pos_email_kirim_otomatis': False,

            # POS Pass Key Defaults
            'pos_passkey_belum_bayar_aktif': False,
            'pos_passkey_belum_bayar_val': '000000',
            'pos_passkey_sudah_bayar_aktif': False,
            'pos_passkey_sudah_bayar_val': '000000',
            'pos_passkey_diskon_aktif': False,
            'pos_passkey_diskon_val': '000000',
            'pos_passkey_pelanggan_aktif': False,
            'pos_passkey_pelanggan_val': '000000',

            # POS Extended Settings Defaults
            'pos_ext_settings': {
                'hide_packet_item_resi': False,
                'merge_qty_item_resi': False,
                'print_total_qty_resi': False,
                'print_note_item_resi': False,
                'pos_custom_resi_windows': False,
                'disable_print_checking': False,
                'disable_reprint': False,
                'disable_drawer_reprint': False,
                'disable_hold_queue': False,
                'hide_other_device_online_tx': False,
                'disable_auto_change_qty_view': False,
                'disable_add_cash_io_type': False,
                'enable_waiter_tracking': False,
                'block_sell_less_than_buy_price': False,
                'credit_payment_check_balance': False,
                'disable_add_custom_item': False,
                'staff_only_see_same_day_tx': False,
                'hide_remaining_stock': False,
                'hide_customer_list': False,
                'disable_dine_in_take_away': False,
                'must_select_table': False,
                'kitchen_print_normal_font': False,
                'block_same_order_multi_waiter': False,
                'enable_take_feature': False,
                'enable_paper_saving': False,
                'order_no_reset_daily': False,
                'hide_splitbill': False,
                'allow_offline_tx': True,
                'allow_backdate_online_tx': True,
                'log_cancelled_pos_items': True,
                'different_customers_same_no': False,
            },

            # POS Shift Defaults
            'pos_shift_aktif': False,
            'pos_shift_kas_awal': 0,
            'pos_shift_sembunyikan_setor': False,
            'pos_shift_cek_pesanan_tertahan': False,

            # POS Pembulatan Defaults (mati)
            'pos_pembulatan_aktif': False,
            'pos_pembulatan_kelipatan': 0,
            'pos_pembulatan_arah': 'atas',
            'pos_pembulatan_arah_diskon': 'bawah',
            'pos_pembulatan_breakpoint': 50,
            'pos_pembulatan_mode': 'nota',

            # POS Mode Cek Stok Defaults
            'pos_stok_blokir_jual_jika_kosong': True,
            'pos_stok_selalu_cek_sebelum_order': False,
            'pos_stok_blokir_hapus_jika_ada': False,
            'pos_stok_transfer_harus_proses_penerima': False,
            'pos_stok_posting_otomatis_laba_rugi': False,

            # POS Antrian Defaults
            'pos_antrian_aktif': False,

            # Peringatan Pekerjaan Macet Defaults
            'job_macet_jam_antrean': 24,
            'job_macet_jam_dikerjakan': 8,

            # Mode stok POS & email peringatan stok
            'pos_stock_mode': 'auto',
            'stock_alert_emails': '',
        }
        
        # Ambil SELURUH konfigurasi dalam satu query. Sebelumnya tiap field
        # memanggil SystemConfig.objects.get() sendiri-sendiri — 49 field = 49
        # query, padahal endpoint ini dipanggil hampir di setiap halaman.
        semua_config = dict(SystemConfig.objects.values_list('key', 'value'))

        for field_name, config_key in self.FIELD_KEY_MAP.items():
            try:
                if config_key not in semua_config:
                    raise SystemConfig.DoesNotExist
                val = semua_config[config_key]
                if field_name in ['ppn_default', 'payroll_toleransi_menit', 'biaya_potongan_terlambat', 'smtp_port', 'pos_shift_kas_awal', 'pos_pembulatan_kelipatan', 'pos_pembulatan_breakpoint', 'job_macet_jam_antrean', 'job_macet_jam_dikerjakan']:
                    try:
                        result[field_name] = int(val)
                    except ValueError:
                        result[field_name] = defaults.get(field_name, 0)
                elif field_name in [
                    'pos_resi_sembunyikan_no_pesanan', 'pos_email_kirim_otomatis',
                    'pos_passkey_belum_bayar_aktif', 'pos_passkey_sudah_bayar_aktif',
                    'pos_passkey_diskon_aktif', 'pos_passkey_pelanggan_aktif',
                    'pos_shift_aktif', 'pos_shift_sembunyikan_setor', 'pos_shift_cek_pesanan_tertahan',
                    'pos_stok_blokir_jual_jika_kosong', 'pos_stok_selalu_cek_sebelum_order',
                    'pos_stok_blokir_hapus_jika_ada', 'pos_stok_transfer_harus_proses_penerima',
                    'pos_stok_posting_otomatis_laba_rugi', 'pos_antrian_aktif', 'pos_pembulatan_aktif'
                ]:
                    result[field_name] = (val.lower() == 'true')
                elif field_name == 'pos_ext_settings':
                    import json
                    try:
                        loaded = json.loads(val)
                        merged = defaults.get('pos_ext_settings', {}).copy()
                        if isinstance(loaded, dict):
                            merged.update(loaded)
                        result[field_name] = merged
                    except (ValueError, TypeError):
                        result[field_name] = defaults.get('pos_ext_settings', {})
                else:
                    result[field_name] = val
            except SystemConfig.DoesNotExist:
                result[field_name] = defaults.get(field_name, '')
        
        # Resolve logo_url to absolute URL if it is a relative path
        logo_val = result.get('logo_url')
        if logo_val:
            if not (logo_val.startswith('http://') or logo_val.startswith('https://')):
                from django.core.files.storage import default_storage
                try:
                    url = default_storage.url(logo_val)
                    if url.startswith('http://') or url.startswith('https://'):
                        result['logo_url'] = url
                    else:
                        request = self.context.get('request')
                        if request:
                            result['logo_url'] = request.build_absolute_uri(url)
                        else:
                            result['logo_url'] = url
                except Exception as e:
                    logger.exception("Gagal mendapatkan logo URL")

        result['divisi_list'] = self.get_divisi_list(instance)
        return result

    def save(self):
        """Tulis perubahan ke SystemConfig."""
        data = self.validated_data
        
        # Handle file upload logo_file
        logo_file = data.get('logo_file')
        if logo_file:
            from django.core.files.storage import default_storage
            import os
            import uuid
            
            # Buat nama file unik
            ext = os.path.splitext(logo_file.name)[1].lower()
            if not ext:
                ext = '.png'
            filename = f"business_logo/logo_{uuid.uuid4().hex[:8]}{ext}"
            
            # Hapus file lama jika ada
            try:
                old_logo = SystemConfig.objects.get(key='bisnis_logo_url').value
                if old_logo and not (old_logo.startswith('http://') or old_logo.startswith('https://')):
                    # Bersihkan path dari MEDIA_URL jika ada
                    clean_path = old_logo
                    from django.conf import settings
                    if clean_path.startswith(settings.MEDIA_URL):
                        clean_path = clean_path[len(settings.MEDIA_URL):]
                    if default_storage.exists(clean_path):
                        default_storage.delete(clean_path)
            except Exception as e:
                logger.exception("Gagal menghapus logo lama")
                
            # Simpan file baru
            path = default_storage.save(filename, logo_file)
            SystemConfig.objects.update_or_create(
                key='bisnis_logo_url',
                defaults={'value': path}
            )

        for field_name, config_key in self.FIELD_KEY_MAP.items():
            if field_name in data and field_name != 'logo_file':
                # Jika upload logo_file dilakukan, jangan timpa bisnis_logo_url dengan logo_url kosong/lama yang dikirim
                if field_name == 'logo_url' and logo_file:
                    continue
                
                value_to_save = data[field_name]
                if field_name.startswith('pos_passkey_') and field_name.endswith('_val'):
                    from django.contrib.auth.hashers import make_password
                    value_to_save = make_password(str(value_to_save)) if value_to_save else ''
                if field_name == 'logo_url' and value_to_save:
                    from django.conf import settings
                    media_url = settings.MEDIA_URL  # '/media/'
                    if value_to_save.startswith('http://') or value_to_save.startswith('https://'):
                        if media_url in value_to_save:
                            parts = value_to_save.split(media_url, 1)
                            if len(parts) > 1:
                                value_to_save = parts[1]
                    elif value_to_save.startswith(media_url):
                        value_to_save = value_to_save[len(media_url):]

                # Simpan sebagai string ke TextField
                if field_name == 'pos_ext_settings':
                    import json
                    val_str = json.dumps(value_to_save)
                elif field_name in [
                    'pos_resi_sembunyikan_no_pesanan', 'pos_email_kirim_otomatis',
                    'pos_passkey_belum_bayar_aktif', 'pos_passkey_sudah_bayar_aktif',
                    'pos_passkey_diskon_aktif', 'pos_passkey_pelanggan_aktif',
                    'pos_shift_aktif', 'pos_shift_sembunyikan_setor', 'pos_shift_cek_pesanan_tertahan',
                    'pos_stok_blokir_jual_jika_kosong', 'pos_stok_selalu_cek_sebelum_order',
                    'pos_stok_blokir_hapus_jika_ada', 'pos_stok_transfer_harus_proses_penerima',
                    'pos_stok_posting_otomatis_laba_rugi', 'pos_antrian_aktif', 'pos_pembulatan_aktif'
                ]:
                    val_str = 'true' if value_to_save else 'false'
                else:
                    val_str = str(value_to_save) if value_to_save is not None else ''
                SystemConfig.objects.update_or_create(
                    key=config_key,
                    defaults={'value': val_str}
                )
        return data


from .serializers_pos import (
    POSAntrianDeviceSerializer, POSPaymentMethodSerializer, RingkasanShiftSerializer,
    SaldoKasHarianSerializer,
)
from .serializers_support import (
    BillOfMaterialsSerializer, BoMItemSerializer, CustomerActivitySerializer, FAQSerializer,
    KomplainLogSerializer, KomplainOrderSerializer,
)
from .serializers_machine import (
    MesinSerializer, PenggunaanMesinSerializer, MaintenanceMesinSerializer,
)
