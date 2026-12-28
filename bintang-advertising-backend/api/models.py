from django.db import models
from django.contrib.auth.models import AbstractUser
from django.conf import settings
from django.utils import timezone
import re
import uuid
import logging

from .qty_format import tampil_qty

logger = logging.getLogger(__name__)

# ---------------------------------------------------------
# 0. MASTER DATA: UNIT BISNIS (StarFoto vs Star Advertising)
# ---------------------------------------------------------
class UnitBisnis(models.Model):
    """Unit bisnis tempat staff/kasir bertugas dan produk/transaksi dikategorikan
    (mis. StarFoto, Star Advertising) -- BEDA dari Divisi di bawah, yang berarti
    tahapan proses produksi (Desain/Cetak/dst), bukan unit bisnis."""
    nama = models.CharField(max_length=100, unique=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.nama


# ---------------------------------------------------------
# 1. MASTER DATA: DIVISI
# ---------------------------------------------------------
class Divisi(models.Model):
    nama = models.CharField(max_length=100, unique=True) # Misal: Desain, Cetak, Finishing, Pemasangan
    keterangan = models.TextField(null=True, blank=True)
    # Unit bisnis pemilik divisi ini. Dipakai supaya kasir hanya bisa menerbitkan
    # SPK ke divisi unit bisnisnya sendiri (dropdown & server). Kosong = divisi
    # umum yang boleh dipilih semua unit (fail-open, konsisten dgn
    # scoped_by_unit_bisnis).
    unit_bisnis = models.ForeignKey(
        'UnitBisnis', on_delete=models.SET_NULL, null=True, blank=True, related_name='divisi',
    )
    # Tertaut ke Departemen HR (jembatan HR -> Bintang, 2026-09-30): Departemen
    # yang dibuat/diganti namanya di HR otomatis membuat/mengubah Divisi ini.
    hr_department_id = models.IntegerField(null=True, blank=True, unique=True, help_text='ID Departemen di HR (diisi otomatis oleh jembatan HR)')

    def __str__(self):
        return self.nama

# ---------------------------------------------------------
# 2. MASTER DATA: TAHAPAN PROSES (DINAMIS & FLEKSIBEL)
# ---------------------------------------------------------
class TahapProses(models.Model):
    nama = models.CharField(max_length=100, unique=True) # Misal: Setting Desain, Cetak Spanduk, Finishing Mata Ayam
    divisi = models.ForeignKey(Divisi, on_delete=models.CASCADE, related_name='tahapan')
    urutan = models.IntegerField(default=1, help_text="Urutan jalannya proses (angka kecil didahului, misal 1: Desain, 2: Cetak)")
    # Tertaut ke Peran Jabatan (Job Role) di HR -- lihat Divisi.hr_department_id.
    hr_job_role_id = models.IntegerField(null=True, blank=True, unique=True, help_text='ID Peran Jabatan di HR (diisi otomatis oleh jembatan HR)')

    class Meta:
        ordering = ['urutan']
        indexes = [
            # Query: tahapan milik suatu divisi diurutkan
            models.Index(fields=['divisi', 'urutan'], name='idx_tahap_divisi_urutan'),
        ]

    def __str__(self):
        return f"{self.urutan}. {self.nama} ({self.divisi.nama})"

# ---------------------------------------------------------
# 3. AKUN & AUTHENTIKASI (OWNER, MANAGER, STAFF)
# ---------------------------------------------------------
class CustomUser(AbstractUser):
    ROLE_CHOICES = (
        ('owner', 'Owner / Boss'),
        ('manager', 'Manager'),
        ('admin', 'Admin'),
        ('spv', 'SPV / Supervisor'),
        ('kordiv', 'Koordinator Divisi'),
        ('staff', 'Staff Produksi'),
        ('kasir', 'Kasir'),
        # Verifikasi laporan kas kasir & pengeluaran (2026-09-18) -- TIDAK
        # punya wewenang posting jurnal akuntansi (itu tetap eksklusif
        # owner/manager lewat create_journal_entry(), lihat
        # accounting/services/journal.py). Peran ini murni lapisan
        # verifikasi/rekonsiliasi operasional sebelum data naik ke SPV
        # Finance, sesuai Aturan Engineering M2/L2 (jurnal cuma 1 pintu).
        ('admin_finance', 'Admin Finance'),
        ('spv_finance', 'SPV Finance'),
        # Profil tim sales CRM (2026-09-28): TANPA login Bintang (password
        # tidak bisa dipakai) & tanpa akses menu; hanya supaya sales bisa
        # dipilih/terisi otomatis sebagai PIC ("dilayani oleh") pesanan.
        ('sales', 'Sales (profil CRM, tanpa login)'),
    )

    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='staff', db_index=True)
    divisi = models.ForeignKey(Divisi, on_delete=models.SET_NULL, null=True, blank=True, related_name='users')
    # Divisi lain yang juga boleh dikerjakan (mis. Fotografer yang bisa edit & cetak),
    # 2026-12-28. `divisi` tetap divisi utama untuk laporan & struktur HR; yang ini
    # hanya memperluas antrean/klaim pekerjaan -- lihat divisi_kerja_ids().
    divisi_tambahan = models.ManyToManyField(Divisi, blank=True, related_name='users_tambahan')
    # Unit bisnis tempat staff/kasir ini bertugas (StarFoto / Star Advertising).
    # Kosong untuk owner/manager/admin -- role itu tidak kena filter unit
    # bisnis di manapun, jadi tidak butuh nilai ini. Untuk staff/kasir,
    # dipakai scoped_by_unit_bisnis() (api/permissions.py) supaya mereka
    # cuma lihat produk/order/transaksi unit mereka sendiri.
    unit_bisnis = models.ForeignKey(UnitBisnis, on_delete=models.SET_NULL, null=True, blank=True, related_name='karyawan')
    # Atasan langsung di struktur organisasi (mis. Kordiv -> SPV, SPV ->
    # Manager). HANYA dipakai untuk visibilitas ringkasan kinerja tim
    # berjenjang di Papan Kerja (lihat get_subordinate_user_ids() di
    # api/permissions.py) -- TIDAK memengaruhi role/permission tier
    # (ROLE_CHOICES) atau hak edit apa pun. Nullable & opt-in: kosong untuk
    # semua user sampai diisi manual lewat CustomUserViewSet, sama seperti
    # unit_bisnis/posisi ditambahkan tanpa backfill. on_delete=SET_NULL
    # supaya penghapusan akun atasan tidak pernah ikut menghapus atau
    # memblokir penghapusan bawahannya.
    atasan = models.ForeignKey(
        'self', on_delete=models.SET_NULL, null=True, blank=True, related_name='bawahan_langsung',
    )
    # Jabatan/posisi bebas teks (mis. "Operator", "Editor", "Fotografer" untuk
    # staff StarFoto, atau "Admin Finance" untuk role='kordiv') -- murni
    # informational/laporan, tidak memengaruhi hak akses.
    posisi = models.CharField(max_length=100, blank=True, default='')
    # ID karyawan dari sistem HR (Horilla) -- kunci penghubung lintas sistem
    # supaya satu orang tidak punya identitas ganda antara HR & Bintang.
    # Diisi OTOMATIS oleh endpoint bridge (api/views/hr_bridge.py) saat HR
    # membuat karyawan baru/approve rekrutmen, BUKAN diisi manual lewat form
    # biasa. Nullable karena akun yang dibuat langsung di Bintang (bukan
    # lewat HR) tidak punya nilai ini.
    hr_employee_id = models.IntegerField(null=True, blank=True, unique=True)
    no_hp = models.CharField(max_length=20, null=True, blank=True)
    kota = models.CharField(max_length=50, null=True, blank=True)
    negara = models.CharField(max_length=50, default='Indonesia')
    alamat = models.TextField(null=True, blank=True)
    bio = models.TextField(null=True, blank=True)
    foto_profil = models.ImageField(upload_to='avatars/', null=True, blank=True, help_text="Foto Profil Lokal")
    
    # TAMBAHAN FIELD HR / KEPEGAWAIAN
    status_karyawan = models.CharField(max_length=20, default='aktif', help_text="aktif, cuti, nonaktif")
    # Akun nonaktif (mis. dinonaktifkan dari HR) yang disembunyikan dari daftar
    # Manajemen Karyawan. Diaktifkan lagi = otomatis keluar dari arsip (2026-10-14).
    diarsipkan = models.BooleanField(default=False)
    jenis_kontrak = models.CharField(max_length=20, default='tetap', help_text="tetap, kontrak, magang, freelance")
    kontrak_mulai = models.DateField(null=True, blank=True)
    kontrak_selesai = models.DateField(null=True, blank=True)
    no_kpj = models.CharField(max_length=50, null=True, blank=True, help_text="Nomor Kartu Peserta Jamsostek / BPJS Ketenagakerjaan")
    bpjs_kes = models.CharField(max_length=50, null=True, blank=True, help_text="Nomor BPJS Kesehatan")
    file_pkwt = models.FileField(upload_to='dokumen_hr/pkwt/', null=True, blank=True, help_text="File Kontrak PKWT")
    nip = models.CharField(
        max_length=50, 
        unique=True, 
        null=True, 
        blank=True, 
        help_text="Nomor Induk Pegawai / Staff ID (contoh: STF-2026-001)"
    )

    def divisi_kerja_ids(self):
        """Id divisi utama + divisi tambahan: semua yang boleh dikerjakan akun ini."""
        ids = {self.divisi_id} if self.divisi_id else set()
        if self.pk:
            ids.update(self.divisi_tambahan.values_list('id', flat=True))
        return ids

    @classmethod
    def anggota_divisi(cls, divisi_id):
        """Akun yang boleh mengerjakan divisi ini (utama maupun tambahan)."""
        return cls.objects.filter(
            models.Q(divisi_id=divisi_id) | models.Q(divisi_tambahan__id=divisi_id)
        ).distinct()

    def save(self, *args, **kwargs):
        if self.role == 'staff' and not self.nip:
            from django.db import transaction
            with transaction.atomic():
                current_year = timezone.now().year
                last_staff = CustomUser.objects.select_for_update().filter(
                    role='staff',
                    nip__startswith=f"STF-{current_year}-"
                ).order_by('-nip').first()
                
                next_num = 1
                if last_staff and last_staff.nip:
                    try:
                        last_num = int(last_staff.nip.split('-')[-1])
                        next_num = last_num + 1
                    except ValueError:
                        pass
                self.nip = f"STF-{current_year}-{next_num:03d}"
        elif self.role not in ('staff', 'spv', 'kordiv') and self.nip and re.match(r'^STF-\d{4}-\d{3}$', self.nip):
            # Role field default-nya 'staff' - kalau akun dibuat via
            # create_user()/create_superuser() tanpa role di kwargs lalu
            # role diubah SESUDAH create (bukan sekaligus di awal), save()
            # pertama sempat menganggapnya staff dan kasih NIP otomatis.
            # NIP format staff itu tidak relevan buat non-staff - bersihkan
            # di sini supaya nomornya bisa dipakai staff sungguhan
            # berikutnya, bukan tersandera akun owner/manager/kasir/admin.
            # spv/kordiv DIKECUALIKAN dari pembersihan ini -- banyak SPV/
            # Kordiv naik jabatan dari staff produksi dan sudah punya NIP
            # STF- aktif; me-retag role mereka tidak boleh menghapus riwayat
            # NIP itu.
            self.nip = None
        super().save(*args, **kwargs)

    def __str__(self):
        divisi_nama = self.divisi.nama if self.divisi else "Tanpa Divisi"
        return f"{self.username} ({self.get_role_display()} - {divisi_nama})"

# ---------------------------------------------------------
# 4. KONTAK & PELANGGAN
# ---------------------------------------------------------
class Contact(models.Model):
    nomor_wa = models.CharField(max_length=20, primary_key=True)
    nama = models.CharField(max_length=100, db_index=True)
    total_order = models.IntegerField(default=0)
    total_spent = models.IntegerField(default=0)
    # FIX: Ganti CharField ke DateField agar sorting/filtering tanggal bekerja benar
    last_order = models.DateField(null=True, blank=True)
    keterangan = models.TextField(null=True, blank=True, help_text="Catatan/keterangan tentang pelanggan ini")
    handover_to_staff = models.BooleanField(default=False)
    # Tautan opsional ke akun member (Customer) — pembawa saldo loyalty_points &
    # customer_group. Dipisah dari alur WA; diisi saat kasir menautkan member.
    customer = models.ForeignKey(
        'Customer', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='contacts', help_text='Akun member untuk loyalty point',
    )

    class Meta:
        indexes = [
            # Query: sort pelanggan by last_order (terbaru di atas)
            models.Index(fields=['-last_order'], name='idx_contact_last_order'),
            # Query: sort by total_spent (pelanggan terbesar)
            models.Index(fields=['-total_spent'], name='idx_contact_total_spent'),
        ]

    def __str__(self):
        return self.nama

# ---------------------------------------------------------
# 5. MANAJEMEN PESANAN (INDUK / INVOICE)
# ---------------------------------------------------------
def _generate_order_id():
    """ID order baru: ORD-<kode unit>-<DDMMYYYY>-<urutan> (lihat services/nomor_order.py)."""
    from .services.nomor_order import nomor_order_baru
    return nomor_order_baru()

class Order(models.Model):
    STATUS_GLOBAL_CHOICES = (
        ('draft', 'Draft Penawaran'),
        ('quotation', 'Kirim Penawaran'),
        ('review', 'Menunggu Review Manager'),
        ('desain', 'Proses Desain'),
        ('proses', 'Dalam Proses Produksi'),
        ('ready', 'Siap Diambil / Selesai Produksi'),
        ('selesai', 'Selesai Seluruhnya'),
        ('batal', 'Dibatalkan / Cancel'),
    )

    id = models.CharField(max_length=50, primary_key=True, default=_generate_order_id)
    idempotency_key = models.UUIDField(null=True, blank=True, unique=True, editable=False)  # checkout kasir, cegah order ganda
    waktu = models.DateTimeField(default=timezone.now, db_index=True)
    
    # Hubungkan ke model Contact (Foreign Key lebih baik, tapi pakai CharField juga tidak masalah jika existingnya begitu)
    nomor_wa = models.CharField(max_length=20, db_index=True)
    nama = models.CharField(max_length=100, db_index=True)
    status_global = models.CharField(max_length=30, choices=STATUS_GLOBAL_CHOICES, default='review', db_index=True)
    catatan_pelanggan = models.TextField(null=True, blank=True)
    metode_pembayaran = models.CharField(max_length=20, default='tunai')
    sumber = models.CharField(
        max_length=10,
        choices=(
            ('wa', 'WhatsApp'), ('pos', 'POS Terminal'), ('manual', 'Input Manual'),
            ('staff', 'Dibantu Staff'), ('agent', 'AI Agent Eksternal'),
            ('crm', 'CRM / Sales'),
        ),
        default='manual',
        db_index=True
    )
    # Karyawan yang MELAYANI pelanggan saat order dibuat (service order) — beda
    # dari staf yang MEMPROSES order (itu lewat penugasan SPK/JobBoard).
    dilayani_oleh = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='orders_dilayani', help_text='Karyawan yang melayani pelanggan',
    )
    # Diisi OTOMATIS dari unit_bisnis milik dilayani_oleh saat order dibuat
    # (lihat save() di bawah) -- bukan dipilih manual -- supaya laporan per
    # unit akurat tanpa staff/kasir perlu ingat memilihnya sendiri.
    unit_bisnis = models.ForeignKey('UnitBisnis', on_delete=models.SET_NULL, null=True, blank=True, related_name='orders')

    # TAMBAHAN FIELD MODUL 1: KEUANGAN & DISKON
    dp_dibayar = models.IntegerField(default=0, help_text="Uang muka yang sudah dibayar")
    diskon_persen = models.FloatField(default=0.0, help_text="Diskon nota dalam persen, 0-100")
    total_harga = models.IntegerField(default=0, help_text="Total harga keseluruhan setelah diskon")
    sisa_tagihan = models.IntegerField(default=0, help_text="total_harga dikurangi dp_dibayar")
    kupon = models.ForeignKey('DiscountCoupon', on_delete=models.SET_NULL, null=True, blank=True, related_name='orders')
    diskon_kupon = models.IntegerField(default=0, help_text="Potongan nominal dari kupon")
    diskon_otomatis = models.IntegerField(default=0, help_text="Potongan nominal dari Diskon Penjualan (Toko Online)")
    # Diskon custom kasir (keputusan manager 2026-10-31), rupiah; persen dikonversi saat checkout.
    diskon_manual = models.IntegerField(default=0, help_text="Potongan diskon custom kasir (Rp)")
    diskon_tipe_pelanggan = models.IntegerField(
        default=0,
        help_text="Potongan nominal otomatis dari Diskon Khusus Tipe Pelanggan (CustomerGroup), dihitung ulang tiap save().",
    )
    diskon_promo = models.IntegerField(
        default=0,
        help_text=(
            "Potongan nominal otomatis dari Promosi POS tipe DQ/DA (Discount Qty/Amount), "
            "dihitung ulang tiap save(). Tipe BX/FI (item gratis) TIDAK diterapkan otomatis di "
            "Order -- lihat _hitung_diskon_promo_pos()."
        ),
    )
    # Pilihan eksplisit kasir saat membuat order — menggantikan perbandingan
    # otomatis kupon-vs-diskon-penjualan yang lama (silent best-of), supaya
    # kasir tahu persis mekanisme mana yang dipakai (meminimalisir kesalahan).
    METODE_DISKON_CHOICES = [
        ('tidak_ada', 'Tidak Ada'),
        ('otomatis', 'Diskon Penjualan Otomatis'),
        ('kupon', 'Kupon Diskon'),
        ('manual', 'Diskon Custom Kasir'),
    ]
    metode_diskon = models.CharField(max_length=20, choices=METODE_DISKON_CHOICES, default='tidak_ada')

    # ── Settlement (Konfirmasi Kas & Bank) ──
    SETTLEMENT_STATUS_CHOICES = (
        ('unsettled', 'Unsettled'),
        ('settled', 'Settled'),
    )
    accounting_payment_method = models.ForeignKey(
        'accounting.PaymentMethod', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='orders',
    )
    settlement_status = models.CharField(
        max_length=20, choices=SETTLEMENT_STATUS_CHOICES, default='unsettled', db_index=True,
    )

    # ── Metadata Order & Pengiriman (T-209 Revisi 2) ──
    email_pelanggan = models.CharField(max_length=255, null=True, blank=True, help_text="Email pelanggan")
    alamat_pelanggan = models.TextField(null=True, blank=True, help_text="Alamat lengkap tujuan pengiriman")
    kurir_pengiriman = models.CharField(max_length=100, null=True, blank=True, help_text="Nama kurir pengiriman (JNE, Sicepat, dll)")
    layanan_pengiriman = models.CharField(max_length=100, null=True, blank=True, help_text="Tipe layanan pengiriman (REG, YES, Instant, dll)")
    tanggal_pengiriman = models.DateField(null=True, blank=True, help_text="Tanggal rencana pengiriman")
    toko_dropship = models.CharField(max_length=100, null=True, blank=True, help_text="Nama toko dropshipper")
    pengirim_dropship = models.CharField(max_length=100, null=True, blank=True, help_text="Nama pengirim dropship")
    telepon_dropship = models.CharField(max_length=50, null=True, blank=True, help_text="Nomor telepon pengirim dropship")
    jatuh_tempo = models.DateField(null=True, blank=True, help_text="Tanggal jatuh tempo pembayaran invoice")
    catatan_footer = models.TextField(null=True, blank=True, default="Terima kasih atas pesanan Anda", help_text="Catatan di bagian bawah cetakan invoice")
    referensi_pembayaran = models.CharField(max_length=255, blank=True, default="", help_text="Referensi pembayaran dari Paypal/Bank (opsional, diisi manual saat mencatat pembayaran)")

    # Jejak audit cetak ulang faktur (UAT "Cetak ulang nota berfungsi dan
    # ditandai sebagai salinan", 2026-09-22) -- diisi lewat action
    # tandai_cetak_ulang(), dipanggil PosHistory.jsx/InvoiceModal.jsx tiap
    # kali faktur pesanan ini dicetak ULANG (bukan cetak pertama saat
    # pelunasan/transaksi baru selesai).
    jumlah_cetak_ulang = models.PositiveIntegerField(default=0)
    terakhir_dicetak_ulang = models.DateTimeField(null=True, blank=True)

    # Reorder akibat human error eksekusi staff (bukan salah sistem/pelanggan,
    # 2026-09-24) -- ditautkan lewat menu "Reorder" di Riwayat Kasir/POS
    # History (PosHistory.jsx), dibuat ULANG lewat checkout-pos normal (SPK +
    # potong stok otomatis saat job selesai, IDENTIK order biasa) dengan
    # harga 50% (item-level diskon, bukan diskon_persen order yang memang
    # sengaja diblokir checkout_pos). catatan_pelanggan order baru WAJIB diisi
    # alasan reorder-nya.
    reorder_dari = models.ForeignKey(
        'self', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='reorder_turunan', help_text='Order asal kalau order ini dibuat lewat menu Reorder.',
    )

    def _hitung_diskon_promo_pos(self, subtotal):
        """Diskon dari Promosi POS tipe DQ/DA (Discount Qty/Discount Amount)
        -- HANYA komponen nominal, tidak termasuk BX/FI (item gratis).
        Sebelumnya Promosi POS cuma dievaluasi di checkout Kasir POS Terminal
        murni (`pos_services.create_sale`), sama sekali tidak nyala untuk
        order WA yang diproses lewat Antrean Online & Offline (bug/gap
        ditemukan audit 2026-09-08, keputusan user: samakan). Item gratis
        (BX/FI) SENGAJA tidak diterapkan otomatis di sini -- Order tidak
        punya alur transaksional aman utk menambah baris hadiah + potong
        stok tanpa staf memilih produk gratis mana & memvalidasi stok
        secara eksplisit (beda dari POS Terminal yang punya keranjang
        interaktif). Staf tetap bisa menambah item gratis manual sebagai
        OrderItem harga 0 kalau promosi itu jenis BX/FI."""
        try:
            from decimal import Decimal
            from .promo_engine import evaluate_promotions, KonteksPromo, BarisKeranjang
            from .marketing_models import KANAL_POS
            contact = Contact.objects.filter(nomor_wa=self.nomor_wa).first()
            baris = [
                BarisKeranjang(
                    product=it.product, variant=it.variant,
                    qty=Decimal(str(it.qty or 0)), harga=Decimal(str(it.harga_jual or 0)),
                    subtotal=Decimal(str(it.harga_jual or 0)),
                )
                for it in self.items.all()
            ]
            konteks = KonteksPromo(baris=baris, subtotal=Decimal(str(subtotal or 0)), pelanggan=contact, kanal=KANAL_POS,
                                   unit_bisnis_id=self.unit_bisnis_id)
            hasil = evaluate_promotions(konteks)
            return int(hasil.diskon)
        except Exception as e:
            logger.warning(f"Failed to resolve POS promotion discount for order {self.pk}: {e}")
            return 0

    def _hitung_diskon_tipe_pelanggan(self, subtotal):
        """Diskon Khusus Tipe Pelanggan (CustomerGroup.hitung_diskon), dari
        grup pelanggan yang tertaut lewat nomor_wa. Dievaluasi ulang tiap
        save() (bukan cuma sekali di create) supaya order yang baru
        ditautkan ke pelanggan ber-grup setelah dibuat pun ikut kena diskon."""
        try:
            from .services.customer_group_discount import resolve_customer_group_by_nomor_wa
            group = resolve_customer_group_by_nomor_wa(self.nomor_wa)
            if not group:
                return 0
            return group.hitung_diskon(subtotal)
        except Exception as e:
            logger.warning(f"Failed to resolve customer group discount for order {self.pk}: {e}")
            return 0

    def _potongan_nota(self, subtotal):
        """Diskon nota persen (diskon_persen) + diskon custom kasir (rupiah, tidak melebihi subtotal)."""
        return int(subtotal * (self.diskon_persen / 100)) + min(int(self.diskon_manual or 0), int(subtotal or 0))

    def update_totals(self):
        """Method bantuan untuk menghitung ulang total dan sisa tagihan dari item-itemnya."""
        subtotal = sum(item.harga_jual for item in self.items.all())
        potongan = self._potongan_nota(subtotal)
        self.total_harga = subtotal - potongan
        try:
            from api.marketing_models import CouponUsage
            coupon_usage = CouponUsage.objects.filter(order=self).first()
            if coupon_usage:
                self.total_harga -= int(coupon_usage.nilai_diskon)
        except Exception:
            pass
        self.total_harga -= int(self.diskon_otomatis or 0)
        self.diskon_tipe_pelanggan = self._hitung_diskon_tipe_pelanggan(subtotal)
        self.total_harga -= self.diskon_tipe_pelanggan
        self.diskon_promo = self._hitung_diskon_promo_pos(subtotal)
        self.total_harga -= self.diskon_promo
        self.sisa_tagihan = max(0, self.total_harga - self.dp_dibayar)
        # Jangan pakai self.save() di sini jika dipanggil dari signal/save, agar tidak infinite loop

    def save(self, *args, **kwargs):
        from django.db import transaction

        with transaction.atomic():
            # unit_bisnis diisi otomatis dari karyawan yang melayani, bukan
            # dipilih manual -- hanya kalau belum diisi, supaya nilai yang
            # sudah ada (mis. di-set manual lewat admin) tidak tertimpa.
            if self.dilayani_oleh_id and not self.unit_bisnis_id:
                self.unit_bisnis_id = self.dilayani_oleh.unit_bisnis_id
            # Hitung ulang total_harga dari item-itemnya secara dinamis jika order sudah ada
            if self.pk:
                try:
                    subtotal = sum(item.harga_jual for item in self.items.all())
                    potongan = self._potongan_nota(subtotal)
                    self.total_harga = subtotal - potongan
                    try:
                        from api.marketing_models import CouponUsage
                        coupon_usage = CouponUsage.objects.filter(order=self).first()
                        if coupon_usage:
                            self.total_harga -= int(coupon_usage.nilai_diskon)
                    except Exception:
                        pass
                    self.total_harga -= int(self.diskon_otomatis or 0)
                    self.diskon_tipe_pelanggan = self._hitung_diskon_tipe_pelanggan(subtotal)
                    self.total_harga -= self.diskon_tipe_pelanggan
                    self.diskon_promo = self._hitung_diskon_promo_pos(subtotal)
                    self.total_harga -= self.diskon_promo
                except Exception as e:
                    logger.warning(f"Failed to calculate subtotal/potongan on order save for {self.pk}: {e}")

            # Auto kalkulasi sisa tagihan setiap kali nota disimpan
            self.sisa_tagihan = max(0, self.total_harga - self.dp_dibayar)

            # --- PENINGKATAN KEAMANAN: AUDIT LOG ---
            user = getattr(self, '_current_user', None)
            if self.pk:
                try:
                    old_self = Order.objects.get(pk=self.pk)
                    changes = []
                    fields_to_track = [
                        ('status_global', 'Status Global'),
                        ('dp_dibayar', 'DP Dibayar'),
                        ('diskon_persen', 'Diskon'),
                        ('metode_pembayaran', 'Metode Pembayaran'),
                        ('nama', 'Nama Pelanggan'),
                        ('nomor_wa', 'Nomor WA'),
                        ('catatan_pelanggan', 'Catatan Pelanggan'),
                        ('total_harga', 'Total Harga'),
                    ]
                    for field_name, field_label in fields_to_track:
                        old_val = getattr(old_self, field_name)
                        new_val = getattr(self, field_name)
                        if old_val != new_val:
                            if field_name == 'status_global':
                                old_display = dict(self.STATUS_GLOBAL_CHOICES).get(old_val, old_val)
                                new_display = dict(self.STATUS_GLOBAL_CHOICES).get(new_val, new_val)
                                changes.append(f"{field_label}: '{old_display}' → '{new_display}'")
                            else:
                                changes.append(f"{field_label}: '{old_val}' → '{new_val}'")
                    
                    if changes:
                        OrderActivityLog.objects.create(
                            order=self,
                            user=user,
                            tindakan="UPDATE_ORDER",
                            keterangan="Mengubah data pesanan: " + "; ".join(changes)
                        )
                except Order.DoesNotExist:
                    pass
            # ----------------------------------------

            super().save(*args, **kwargs)

            # Sinkronisasi status job board jika order dibatalkan (batal) atau selesai (selesai)
            if self.status_global == 'batal':
                try:
                    from django.apps import apps
                    JobBoard = apps.get_model('api', 'JobBoard')
                    JobBoard.objects.filter(order_item__order=self).exclude(status_pekerjaan__in=['selesai', 'batal']).update(
                        status_pekerjaan='batal',
                        waktu_selesai=timezone.now()
                    )
                except Exception as e:
                    logger.error(f"Failed to update JobBoard statuses on order cancellation for {self.pk}: {e}")
            elif self.status_global == 'selesai':
                try:
                    from django.apps import apps
                    JobBoard = apps.get_model('api', 'JobBoard')
                    JobBoard.objects.filter(order_item__order=self).exclude(status_pekerjaan__in=['selesai', 'batal', 'gagal']).update(
                        status_pekerjaan='selesai',
                        waktu_selesai=timezone.now()
                    )
                except Exception as e:
                    logger.error(f"Failed to update JobBoard statuses on order completion for {self.pk}: {e}")

            # Auto-create or update Contact in database (Pelanggan)
            try:
                sync_contact_for_whatsapp(self.nomor_wa)
            except Exception as e:
                logger.error(f"Failed to auto-sync contact on order save for {self.pk}: {e}")

    class Meta:
        indexes = [
            models.Index(fields=['status_global', '-waktu'], name='idx_order_status_time'),
            models.Index(fields=['sumber', 'status_global', '-waktu'], name='idx_order_src_status_time'),
            models.Index(fields=['nomor_wa', '-waktu'], name='idx_order_wa_time'),
        ]

    def __str__(self):
        return f"{self.id} - {self.nama}"

class PengembalianOrder(models.Model):
    """
    Model resmi untuk mencatat Pengembalian / Return Order (T-208 Revisi 2).
    Menggantikan text-parsing tag `[PENGEMBALIAN - ...]` di Order.catatan_pelanggan.
    """
    STATUS_CHOICES = (
        ('Draft', 'Draft'),
        ('Tunda', 'Tunda'),
        ('Dikonfirmasi', 'Dikonfirmasi'),
        ('Batal', 'Batal'),
    )

    id = models.BigAutoField(primary_key=True)
    order = models.ForeignKey(
        'api.Order',
        on_delete=models.CASCADE,
        related_name='daftar_pengembalian',
        help_text="Pesanan yang dikembalikan"
    )
    tanggal_pengembalian = models.DateField(default=timezone.now, help_text="Tanggal pengembalian pesanan")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Tunda', db_index=True)
    catatan = models.TextField(null=True, blank=True, help_text="Alasan atau catatan pengembalian")
    nominal_refund = models.IntegerField(
        default=0,
        help_text=(
            "Nominal refund. Dihitung ulang otomatis dari items_json+tambahan_json "
            "tiap kali keduanya diisi (proporsional qty diretur vs qty asli item); "
            "hanya jatuh ke total_harga penuh order kalau items_json masih kosong "
            "(retur belum merinci item -- bug ditemukan audit 2026-09-08: field ini "
            "dulu SELALU total_harga penuh karena frontend tidak pernah mengirim "
            "nominal_refund maupun items_json tersimpan di backend)."
        ),
    )
    items_json = models.TextField(
        blank=True, default='',
        help_text="Snapshot item yang diretur (JSON list: order_item_id, qty, max_qty, harga, alasan).",
    )
    tambahan_json = models.TextField(
        blank=True, default='',
        help_text="Snapshot biaya tambahan retur (JSON: deskripsi, jumlah).",
    )
    dibuat_oleh = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='pengembalian_dibuat',
        help_text="Pengguna yang menginput pengembalian"
    )
    dibuat_pada = models.DateTimeField(auto_now_add=True)
    diperbarui_pada = models.DateTimeField(auto_now=True)
    # Stok hanya boleh dikembalikan sekali, ketika status retur dikonfirmasi.
    # Penanda ini membuat PATCH ulang/idempotent tidak menggandakan stok.
    stok_dikembalikan_pada = models.DateTimeField(null=True, blank=True)
    # Kondisi barang jadi yang diretur (2026-09-26): False = rusak / tidak bisa
    # dijual lagi -> TIDAK dikembalikan ke stok. Bahan resep order tidak pernah
    # dikembalikan saat retur (sudah terpakai produksi, mis. banner tercetak).
    barang_layak_jual = models.BooleanField(default=True)
    stok_dikembalikan_oleh = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='pengembalian_stok_dikonfirmasi',
    )

    class Meta:
        verbose_name = "Pengembalian Order"
        verbose_name_plural = "Pengembalian Order"
        ordering = ['-dibuat_pada']

    def __str__(self):
        return f"Pengembalian #{self.id} ORD-{self.order_id} ({self.status})"

    def compute_nominal_refund_from_items(self):
        """Hitung refund dari items_json (proporsional qty diretur / qty asli
        * harga baris) + tambahan_json.jumlah. Return None kalau items_json
        kosong/tak-parsable -- caller lalu jatuh ke total_harga order penuh."""
        import json as _json
        if not self.items_json:
            return None
        try:
            items = _json.loads(self.items_json)
        except (ValueError, TypeError):
            return None
        if not isinstance(items, list) or not items:
            return None

        total = 0
        for it in items:
            try:
                harga = float(it.get('harga') or 0)
                qty = float(it.get('qty') or 0)
                max_qty = float(it.get('max_qty') or 0)
            except (TypeError, ValueError):
                continue
            if max_qty > 0:
                total += harga * (qty / max_qty)
            elif qty > 0:
                total += harga

        if self.tambahan_json:
            try:
                tambahan = _json.loads(self.tambahan_json)
                total += float(tambahan.get('jumlah') or 0)
            except (ValueError, TypeError, AttributeError):
                pass

        return round(total)

# ---------------------------------------------------------
# 5.5 LOG AKTIVITAS PESANAN (AUDIT TRAIL)
# ---------------------------------------------------------
class OrderActivityLog(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='activity_logs')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    tindakan = models.CharField(max_length=100, help_text="Jenis tindakan, misal: CREATE_ORDER, UPDATE_ORDER, dll.")
    keterangan = models.TextField(help_text="Deskripsi lengkap mengenai riwayat perubahan.")
    waktu = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ['-waktu']
        indexes = [
            models.Index(fields=['order', '-waktu'], name='idx_order_log_waktu'),
        ]

    def __str__(self):
        username = self.user.username if self.user else "System"
        return f"[{self.tindakan}] {username} - {self.order.id} ({self.waktu:%Y-%m-%d %H:%M})"


class OrderPayment(models.Model):
    """Riwayat setiap penerimaan pembayaran Order/Invoice.

    ``Order.dp_dibayar`` tetap dipertahankan sebagai saldo agregat cepat,
    sedangkan model ini adalah sumber riwayat nominal, metode, waktu, kasir,
    dan shift untuk laporan pembayaran serta rekonsiliasi kas.
    """
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='payments')
    activity_log = models.OneToOneField(
        OrderActivityLog, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='payment_record',
    )
    shift = models.ForeignKey(
        'SaldoKasHarian', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='order_payments',
    )
    jumlah = models.PositiveIntegerField()
    # Selisih pembulatan pembayaran (Pengaturan POS > Pembulatan): positif = pelanggan membayar lebih dari `jumlah`.
    # `jumlah` tetap nominal yang mengurangi tagihan order; uang yang diterima kasir = jumlah + pembulatan.
    pembulatan = models.IntegerField(
        default=0,
        help_text='Selisih pembulatan pembayaran; positif = pelanggan membayar lebih dari `jumlah`.',
    )
    metode_pembayaran = models.CharField(max_length=50, default='tunai')
    referensi_pembayaran = models.CharField(max_length=255, blank=True, default='')
    idempotency_key = models.CharField(max_length=64, null=True, blank=True, unique=True)
    is_dp = models.BooleanField(default=False)
    dibuat_oleh = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='order_payments_dibuat',
    )
    dibuat_pada = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-dibuat_pada', '-id']
        indexes = [
            models.Index(fields=['order', '-dibuat_pada'], name='idx_orderpay_order_time'),
            models.Index(fields=['shift', '-dibuat_pada'], name='idx_orderpay_shift_time'),
        ]

    def __str__(self):
        return f'Pembayaran {self.order_id}: {self.jumlah}'


class OrderVoidRequest(models.Model):
    """Permintaan kasir untuk membatalkan Order — butuh persetujuan OTP owner.

    Kasir tidak lagi bisa memanggil /orders/{id}/batalkan/ langsung (lihat
    api/services/order_void_otp.py) — dia harus mengajukan permintaan di sini
    dulu, owner menyetujui lewat Dashboard (yang men-generate `otp_code`),
    baru kasir bisa menyelesaikan pembatalan dengan kode itu. Owner/manager/
    admin tetap bisa langsung /batalkan/ tanpa alur ini (instruksi user
    2026-08-14, keamanan supaya kasir tidak bisa membatalkan order sendiri).
    """
    STATUS_CHOICES = (
        ('pending', 'Menunggu Persetujuan'),
        ('disetujui', 'Disetujui'),
        ('ditolak', 'Ditolak'),
        ('digunakan', 'Sudah Digunakan'),
    )

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='void_requests')
    diminta_oleh = models.ForeignKey(
        CustomUser, on_delete=models.SET_NULL, null=True, related_name='void_requests_diminta',
    )
    alasan = models.TextField()
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default='pending', db_index=True)
    otp_code = models.CharField(max_length=6, blank=True, default='')
    disetujui_oleh = models.ForeignKey(
        CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='void_requests_disetujui',
    )
    alasan_tolak = models.TextField(blank=True, default='')
    dibuat_pada = models.DateTimeField(auto_now_add=True)
    disetujui_pada = models.DateTimeField(null=True, blank=True)
    kadaluarsa_pada = models.DateTimeField(null=True, blank=True)
    digunakan_pada = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-dibuat_pada']
        indexes = [
            models.Index(fields=['order', 'status'], name='idx_ovr_order_status'),
        ]

    def __str__(self):
        return f'VoidRequest#{self.pk} order={self.order_id} status={self.status}'


class OrderReturnRequest(models.Model):
    """Permintaan kasir untuk MENGKONFIRMASI retur/pengembalian Order --
    butuh persetujuan OTP owner. Padanan persis OrderVoidRequest, tapi
    untuk aksi retur (2026-09-18).

    Membuat PengembalianOrder berstatus 'Tunda' TETAP bebas dilakukan kasir
    (POST /orders/{id}/retur/, tanpa efek samping apa pun -- cuma catatan
    pengajuan). Yang butuh OTP HANYA transisi ke 'Dikonfirmasi' -- itu yang
    memicu pemulihan stok + posting jurnal pembalik akuntansi (lihat
    api/services/order_return_otp.py). Owner/manager/admin tetap bisa
    langsung konfirmasi tanpa alur ini (mereka sendiri approver-nya).
    """
    STATUS_CHOICES = (
        ('pending', 'Menunggu Persetujuan'),
        ('disetujui', 'Disetujui'),
        ('ditolak', 'Ditolak'),
        ('digunakan', 'Sudah Digunakan'),
    )

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='return_requests')
    diminta_oleh = models.ForeignKey(
        CustomUser, on_delete=models.SET_NULL, null=True, related_name='return_requests_diminta',
    )
    alasan = models.TextField()
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default='pending', db_index=True)
    otp_code = models.CharField(max_length=6, blank=True, default='')
    disetujui_oleh = models.ForeignKey(
        CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='return_requests_disetujui',
    )
    alasan_tolak = models.TextField(blank=True, default='')
    dibuat_pada = models.DateTimeField(auto_now_add=True)
    disetujui_pada = models.DateTimeField(null=True, blank=True)
    kadaluarsa_pada = models.DateTimeField(null=True, blank=True)
    digunakan_pada = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-dibuat_pada']
        indexes = [
            models.Index(fields=['order', 'status'], name='idx_orr_order_status'),
        ]

    def __str__(self):
        return f'ReturnRequest#{self.pk} order={self.order_id} status={self.status}'


# ---------------------------------------------------------
# 6. DETAIL ITEM PESANAN (MENDUKUNG 1 ID NOTA BANYAK ITEM)
# ---------------------------------------------------------
class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    jenis_produk = models.CharField(max_length=100, db_index=True)

    # Tautan ke master Produk. Tanpa ini, laporan penjualan per SKU/Kategori/Brand/
    # Koleksi buta terhadap pesanan advertising (hanya membaca POS). Opsional agar
    # alur input lama tetap jalan; `jenis_produk` dipertahankan sebagai teks histori.
    # PROTECT supaya produk yang sudah dipakai di pesanan tidak bisa dihapus dan
    # merusak laporan historis. Referensi string karena product_models diimpor di
    # akhir berkas ini.
    product = models.ForeignKey(
        'Product', on_delete=models.PROTECT, null=True, blank=True,
        related_name='order_items', db_index=True,
    )
    variant = models.ForeignKey(
        'ProductVariant', on_delete=models.PROTECT, null=True, blank=True,
        related_name='order_items',
    )
    # Berbeda dari product: satu baris ini menjual paket master. Nama paket
    # tetap disimpan di jenis_produk sebagai snapshot historis.
    paket = models.ForeignKey(
        'ProductPackage', on_delete=models.PROTECT, null=True, blank=True,
        related_name='order_items', db_index=True,
    )

    # TAMBAHAN FIELD MODUL 1: KALKULATOR PERCETAKAN
    panjang = models.FloatField(default=0.0, help_text="Panjang cetakan dalam meter")
    lebar = models.FloatField(default=0.0, help_text="Lebar cetakan dalam meter")
    luas = models.FloatField(default=0.0, help_text="Otomatis dihitung: panjang x lebar")
    bahan = models.CharField(max_length=100, null=True, blank=True, help_text="Misal: Flexi Korea, Vinyl, dll")
    harga_per_m2 = models.IntegerField(default=0, help_text="Harga satuan bahan per m2")
    
    # Format Tabel Excel disimpan di sini dalam bentuk JSON (termasuk list Finishing)
    detail = models.JSONField(default=list, null=True, blank=True, help_text="Spesifikasi awal dari customer dalam format Tabel/JSON") 
    
    # Desimal (2026-10-29): DP kasir boleh qty berkoma (produk Custom/jasa 4 angka, produk berstok 2 angka).
    qty = models.DecimalField(max_digits=12, decimal_places=4, default=1)
    harga_jual = models.IntegerField(default=0)
    biaya_bahan = models.IntegerField(default=0)
    estimasi = models.CharField(max_length=50, default="-")
    gdrive_customer_link = models.URLField(max_length=500, null=True, blank=True)
    desain_susulan = models.BooleanField(default=False, help_text="Apakah file desain ini dikirim susulan oleh customer")
    keterangan_detail = models.TextField(null=True, blank=True, help_text="Keterangan khusus/detail cetak dari CS")
    stok_dikurangi = models.BooleanField(
        default=False,
        help_text="Sudah pernah dipotong dari stok (M8/FIFO) — cegah dobel potong kalau item ini diedit ulang.",
    )

    class Meta:
        indexes = [
            # Query: semua item dari satu order (paling sering)
            models.Index(fields=['order'], name='idx_orderitem_order'),
            # Query: filter jenis produk tertentu lintas order
            models.Index(fields=['jenis_produk'], name='idx_orderitem_jenis'),
        ]

    def save(self, *args, **kwargs):
        from django.db import transaction
        # Qty <= 0 tidak boleh pernah tersimpan — mencemari pencatatan
        # inventori/akuntansi & pergerakan stok (baris penjualan/pesanan
        # kosong tapi tetap tercatat). Dicek di sini (bukan cuma serializer)
        # supaya semua jalur (form WA, order manual, admin) ikut terlindungi.
        if self.qty is None or self.qty <= 0:
            raise ValueError(f"Qty '{self.jenis_produk or 'item'}' harus lebih dari nol, bukan {self.qty}.")
        # Auto kalkulasi luas m2 dari P x L sebelum disimpan ke database
        self.luas = round(self.panjang * self.lebar, 4)
        is_new = not self.pk
        user = getattr(self, '_current_user', None)
        
        # --- PENINGKATAN KEAMANAN: AUDIT LOG UNTUK UPDATE ---
        if not is_new:
            try:
                old_self = OrderItem.objects.get(pk=self.pk)
                changes = []
                fields_to_track = [
                    ('jenis_produk', 'Jenis Produk'),
                    ('panjang', 'Panjang (m)'),
                    ('lebar', 'Lebar (m)'),
                    ('bahan', 'Bahan'),
                    ('harga_per_m2', 'Harga/m²'),
                    ('qty', 'Jumlah (Qty)'),
                    ('harga_jual', 'Harga Jual'),
                    ('biaya_bahan', 'Biaya Bahan'),
                    ('estimasi', 'Estimasi'),
                    ('gdrive_customer_link', 'Link Google Drive'),
                    ('keterangan_detail', 'Keterangan Item'),
                ]
                for field_name, field_label in fields_to_track:
                    old_val = getattr(old_self, field_name)
                    new_val = getattr(self, field_name)
                    if old_val != new_val:
                        changes.append(f"{field_label}: '{old_val}' → '{new_val}'")
                
                if changes:
                    OrderActivityLog.objects.create(
                        order=self.order,
                        user=user,
                        tindakan="UPDATE_ITEM",
                        keterangan=f"Mengubah item '{self.jenis_produk}': " + "; ".join(changes)
                    )
            except OrderItem.DoesNotExist:
                pass
        # ----------------------------------------
        
        with transaction.atomic():
            super().save(*args, **kwargs)

            # --- PENINGKATAN KEAMANAN: AUDIT LOG UNTUK CREATE ---
            if is_new:
                try:
                    OrderActivityLog.objects.create(
                        order=self.order,
                        user=user,
                        tindakan="ADD_ITEM",
                        keterangan=f"Menambahkan item baru: '{self.jenis_produk}' (Bahan: {self.bahan or '-'}, Qty: {tampil_qty(self.qty)}, Harga: Rp{self.harga_jual})"
                    )
                except Exception as e:
                    logger.error(f"Failed to log item creation: {e}")
            # ----------------------------------------

            # BUG FIX: Gunakan update_fields agar Order.save() tidak dipanggil penuh
            # (mencegah infinite loop karena Order.save() tidak memanggil item.save()).
            # Akses via pk untuk menghindari kalkulasi ulang jika order belum di-load.
            try:
                from django.db.models import Sum
                order = self.order
                subtotal = order.items.aggregate(total=Sum('harga_jual'))['total'] or 0
                potongan = order._potongan_nota(subtotal)
                total_harga = subtotal - potongan
                try:
                    from api.marketing_models import CouponUsage
                    coupon_usage = CouponUsage.objects.filter(order=order).first()
                    if coupon_usage:
                        total_harga -= int(coupon_usage.nilai_diskon)
                except Exception:
                    pass
                total_harga -= int(order.diskon_otomatis or 0)
                diskon_tipe_pelanggan = order._hitung_diskon_tipe_pelanggan(subtotal)
                total_harga -= diskon_tipe_pelanggan
                diskon_promo = order._hitung_diskon_promo_pos(subtotal)
                total_harga -= diskon_promo
                sisa_tagihan = max(0, total_harga - order.dp_dibayar)
                # Pakai queryset update agar tidak trigger Order.save() sama sekali
                Order.objects.filter(pk=order.pk).update(
                    total_harga=total_harga,
                    sisa_tagihan=sisa_tagihan,
                    diskon_tipe_pelanggan=diskon_tipe_pelanggan,
                    diskon_promo=diskon_promo,
                )
                sync_contact_for_whatsapp(order.nomor_wa)
            except Exception as e:
                logger.error(f"Failed to update order totals on OrderItem.save for item {self.pk}: {e}")

    def delete(self, *args, **kwargs):
        from django.db import transaction
        order = self.order
        user = getattr(self, '_current_user', None)
        
        # --- PENINGKATAN KEAMANAN: AUDIT LOG UNTUK DELETE ---
        try:
            OrderActivityLog.objects.create(
                order=order,
                user=user,
                tindakan="DELETE_ITEM",
                keterangan=f"Menghapus item: '{self.jenis_produk}' (Qty: {tampil_qty(self.qty)}, Harga: Rp{self.harga_jual})"
            )
        except Exception as e:
            logger.error(f"Failed to log item deletion: {e}")
        # ----------------------------------------
        
        with transaction.atomic():
            super().delete(*args, **kwargs)
            try:
                from django.db.models import Sum
                subtotal = order.items.aggregate(total=Sum('harga_jual'))['total'] or 0
                potongan = order._potongan_nota(subtotal)
                total_harga = subtotal - potongan
                # Sebelumnya blok ini TIDAK subtract diskon_otomatis maupun
                # kupon sama sekali (beda dari OrderItem.save()/Order.save())
                # -- hapus 1 item dari order yang sudah punya Diskon
                # Penjualan/kupon aktif diam-diam menghilangkan diskon itu
                # dari total (bug ditemukan audit 2026-09-08, sekaligus
                # dengan penambahan Diskon Tipe Pelanggan di bawah).
                try:
                    from api.marketing_models import CouponUsage
                    coupon_usage = CouponUsage.objects.filter(order=order).first()
                    if coupon_usage:
                        total_harga -= int(coupon_usage.nilai_diskon)
                except Exception:
                    pass
                total_harga -= int(order.diskon_otomatis or 0)
                diskon_tipe_pelanggan = order._hitung_diskon_tipe_pelanggan(subtotal)
                total_harga -= diskon_tipe_pelanggan
                diskon_promo = order._hitung_diskon_promo_pos(subtotal)
                total_harga -= diskon_promo
                sisa_tagihan = max(0, total_harga - order.dp_dibayar)
                Order.objects.filter(pk=order.pk).update(
                    total_harga=total_harga,
                    sisa_tagihan=sisa_tagihan,
                    diskon_tipe_pelanggan=diskon_tipe_pelanggan,
                    diskon_promo=diskon_promo,
                )
                sync_contact_for_whatsapp(order.nomor_wa)
            except Exception as e:
                logger.error(f"Failed to update order totals on OrderItem.delete for item {self.pk}: {e}")

    def __str__(self):
        return f"{self.order.id} | {self.jenis_produk}"

# ---------------------------------------------------------
# 7. PAPAN KERJA (JOB BOARD / REKAP DATA & KINERJA STAFF)
# ---------------------------------------------------------
class JobBoard(models.Model):
    STATUS_JOB_CHOICES = (
        ('antrean', 'Dalam Antrean'),
        ('dikerjakan', 'Sedang Dikerjakan'),
        ('selesai', 'Selesai Sukses'),
        ('gagal', 'Gagal Produksi / Rusak'),      
        ('batal', 'Dibatalkan di Tengah Jalan'), 
        ('kendala', 'Ada Kendala / Pending'),
    )

    # SPK bisa lahir dari dua sumber: item pesanan (alur order/antrean WA) atau
    # item transaksi POS (pesanan custom yang dilayani langsung di terminal).
    # Tepat SATU yang boleh terisi — dijaga constraint di Meta, bukan sekadar
    # kesepakatan, supaya data tidak bisa jadi ambigu lewat jalur mana pun.
    order_item = models.ForeignKey(OrderItem, on_delete=models.CASCADE, null=True, blank=True, related_name='jobs')
    pos_sale_item = models.ForeignKey('POSSaleItem', on_delete=models.CASCADE, null=True, blank=True, related_name='jobs')
    tahap = models.ForeignKey(TahapProses, on_delete=models.SET_NULL, null=True, related_name='jobs')
    # SPV/Kordiv boleh jadi pic_staff sejak 2026-09-23 (instruksi user:
    # mereka bisa klaim & kerjakan job sendiri, bukan cuma assign ke staff).
    pic_staff = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, limit_choices_to={'role__in': ['staff', 'spv', 'kordiv']}, related_name='my_tasks')
    status_pekerjaan = models.CharField(max_length=20, choices=STATUS_JOB_CHOICES, default='antrean', db_index=True) 
    deadline = models.DateField(null=True, blank=True, help_text='Batas tanggal penyelesaian SPK')
    # Jam deadline (opsional, 2026-10-08). Kosong = sampai akhir hari tanggal deadline.
    deadline_jam = models.TimeField(null=True, blank=True, help_text='Batas jam penyelesaian SPK')
    
    # Catatan hasil modifikasi/interview staff berbentuk tabel Excel (JSON)
    catatan_staff = models.JSONField(default=list, null=True, blank=True, help_text="Keterangan staff berformat Tabel/Excel (JSON)")
    gdrive_output_link = models.URLField(max_length=500, null=True, blank=True, help_text="Link file hasil kerja staff di Google Drive")
    alasan_gagal = models.TextField(null=True, blank=True, help_text="Alasan kenapa pengerjaan job ini gagal atau dibatalkan")

    # Nominal insentif ditentukan secara manual oleh Manager
    insentif = models.IntegerField(default=0, help_text="Insentif yang ditentukan oleh Manager untuk tugas ini")
    biaya_desain = models.IntegerField(default=0, help_text="Biaya tambahan desain untuk tugas ini")

    # Porsi qty yang dikerjakan JOB INI (2026-11-24, lihat services/split_job.py).
    # NULL = belum dibagi, job ini menanggung qty PENUH item sumbernya (order_item/
    # pos_sale_item qty) -- jalur lama tetap jalan tanpa migrasi data. Terisi begitu
    # operator membagi sisa qty ke operator lain: dua baris JobBoard menunjuk
    # order_item/pos_sale_item YANG SAMA, masing-masing qty_dikerjakan = porsinya,
    # dan insentif otomatis per qty/m2 (InsentifProduk) dihitung dari sini supaya
    # prorata, bukan dobel (lihat insentif_pekerjaan._sumber_item).
    qty_dikerjakan = models.DecimalField(
        max_digits=12, decimal_places=4, null=True, blank=True,
        help_text="Porsi qty yang dikerjakan job ini. Kosong = qty penuh item sumber (belum dibagi ke operator lain).",
    )

    # True = job ini ditutup lewat Serah Terima Antar Shift (2026-12-20) --
    # porsi A yang SUDAH dikerjakan sebelum dititipkan ke B. TIDAK pernah
    # meneruskan pesanan ke tahap berikutnya walau status_pekerjaan jadi
    # 'selesai' (lihat services/serah_terima.py & pengecekan di spk.py) --
    # hanya job B (porsi yang menyelesaikan) yang boleh menggerakkan alur.
    diserahkan = models.BooleanField(default=False, help_text="Job ditutup via Serah Terima Antar Shift, tidak meneruskan pesanan")
    # K5: kapan staff memilih "Tetap Pegang" (bukan menyerahkan) saat Selesai
    # Kerja. Diset ulang (null) tiap kali job berpindah status, supaya staff
    # harus memilih lagi di shift berikutnya kalau job masih dipegang --
    # terlihat SPV lewat ringkasan tim bila berulang tanpa progres.
    dipilih_tetap_pegang_pada = models.DateTimeField(null=True, blank=True)
    
    otp_code = models.CharField(max_length=10, blank=True, default="")
    otp_requested = models.BooleanField(default=False)
    otp_sent = models.BooleanField(default=False)
    
    waktu_mulai = models.DateTimeField(null=True, blank=True)
    waktu_selesai = models.DateTimeField(null=True, blank=True, db_index=True)
    # Kapan SPK ini dibuat -- dipakai deteksi "pekerjaan macet" (PRD-10 UAT):
    # job yang diam di status 'antrean' lebih dari job_macet_jam_antrean jam
    # (lihat BusinessSettingsSerializer & JobMacetBadge.jsx frontend). Baris
    # lama (sebelum kolom ini ada) diisi waktu migrasi dijalankan -- tidak
    # akurat untuk job lama, tapi job lama seharusnya sudah 'selesai'/'batal'
    # dan tidak pernah dicek status macetnya.
    dibuat_pada = models.DateTimeField(auto_now_add=True, null=True)

    class Meta:
        indexes = [
            # Query terbanyak: job milik seorang staff dengan status tertentu
            models.Index(fields=['pic_staff', 'status_pekerjaan'], name='idx_job_staff_status'),
            # Query: job per staff + bulan selesai (untuk timecard & insentif)
            models.Index(fields=['pic_staff', 'waktu_selesai'], name='idx_job_staff_selesai'),
            # Query: job per tahap produksi (papan kanban view)
            models.Index(fields=['tahap', 'status_pekerjaan'], name='idx_job_tahap_status'),
            # Query: semua job dari satu order item
            models.Index(fields=['order_item'], name='idx_job_orderitem'),
            # Query: semua job dari satu item transaksi POS
            models.Index(fields=['pos_sale_item'], name='idx_job_possaleitem'),
            # Query: filter job yang ada OTP request pending (admin view)
            models.Index(fields=['otp_requested', 'otp_sent'], name='idx_job_otp_flags'),
        ]
        constraints = [
            models.CheckConstraint(
                name='job_tepat_satu_sumber',
                check=(
                    models.Q(order_item__isnull=False, pos_sale_item__isnull=True)
                    | models.Q(order_item__isnull=True, pos_sale_item__isnull=False)
                ),
            ),
        ]

    # --- Akses seragam ke sumber SPK -------------------------------------
    # Pemakai (serializer, papan produksi, ekspor) sebaiknya lewat properti ini
    # supaya tidak perlu bercabang order_item / pos_sale_item di mana-mana.

    @property
    def sumber(self):
        return 'pos' if self.pos_sale_item_id else 'order'

    @property
    def nama_produk(self):
        if self.pos_sale_item_id:
            return self.pos_sale_item.nama_snapshot
        return self.order_item.jenis_produk if self.order_item_id else '-'

    @property
    def nomor_sumber(self):
        """Nomor yang dikenal kasir/pelanggan: ID order atau nomor nota POS."""
        if self.pos_sale_item_id:
            return self.pos_sale_item.sale.nomor
        return str(self.order_item.order.id) if self.order_item_id else '-'

    @property
    def pelanggan(self):
        if self.pos_sale_item_id:
            return self.pos_sale_item.sale.pelanggan
        return self.order_item.order if self.order_item_id else None

    def __str__(self):
        tahap_nama = self.tahap.nama if self.tahap else "Tanpa Tahap"
        pic_nama = self.pic_staff.username if self.pic_staff else "Belum Ada PIC"
        return f"{self.nama_produk} - Tahap {tahap_nama} [{pic_nama}]"

# ---------------------------------------------------------
# 8. INVENTORI & DATA PENDUKUNG
# ---------------------------------------------------------
def _generate_inv_id():
    """Fungsi default untuk auto-generate ID barang: INV-YYYYMMDD-XXXX"""
    from django.utils import timezone
    today    = timezone.now().strftime('%Y%m%d')
    short_id = uuid.uuid4().hex[:4].upper()
    return f'INV-{today}-{short_id}'

class InventoryItem(models.Model):
    id            = models.CharField(max_length=50, primary_key=True, default=_generate_inv_id)
    nama          = models.CharField(max_length=100, db_index=True)
    stok          = models.FloatField(default=0.0)
    satuan        = models.CharField(max_length=20)
    kategori      = models.CharField(max_length=50, db_index=True)
    min_stok      = models.FloatField(default=0.0)
    cost_per_unit = models.FloatField(default=0.0)
    supplier      = models.CharField(max_length=100, default='Unknown', db_index=True)
    # Tautan opsional ke Product katalog asli — dipakai saat bahan baku untuk
    # resep produk (BoM) dipilih lewat pencarian Produk (bukan diketik manual
    # di menu "Bahan Baku"), supaya item yang sama tidak dibuat dobel setiap
    # kali dipilih ulang.
    product       = models.ForeignKey('Product', null=True, blank=True, on_delete=models.SET_NULL, related_name='inventory_items')
    # Bahan resep dari varian produk (2026-09-26): stok disinkron dengan varian ini.
    variant       = models.ForeignKey('ProductVariant', null=True, blank=True, on_delete=models.SET_NULL, related_name='inventory_items')
    # Konversi satuan beli (2026-12-19): beberapa bahan dibeli dalam kemasan
    # besar yang isinya beda-beda per bahan -- mis. kertas Ivory 1 pack = 500
    # lembar, banner 1 roll = 70m atau 80m tergantung bahan. `satuan` tetap
    # satuan STOK (lembar/meter/pcs); dua field ini hanya utk menampilkan
    # setara satuan beli saat gudang memproses pengadaan, TIDAK dipakai
    # menghitung stok/HPP di tempat lain.
    satuan_beli          = models.CharField(max_length=20, blank=True, default='')
    isi_per_satuan_beli  = models.FloatField(default=1.0)

    class Meta:
        indexes = [
            # Query: filter item per kategori + sort nama
            models.Index(fields=['kategori', 'nama'], name='idx_inv_kategori_nama'),
            # Query: item stok di bawah min_stok (notifikasi stok rendah)
            models.Index(fields=['stok', 'min_stok'], name='idx_inv_stok_min'),
        ]

    def __str__(self):
        return self.nama

class RestockHistory(models.Model):
    """Riwayat penambahan/pengurangan stok beserta keterangan."""
    item       = models.ForeignKey(InventoryItem, on_delete=models.CASCADE, related_name='history')
    user       = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='restock_history')
    delta      = models.FloatField(help_text='Positif = tambah, Negatif = kurangi')
    stok_awal  = models.FloatField(default=0.0)
    stok_akhir = models.FloatField(default=0.0)
    keterangan = models.TextField(blank=True, default='')
    waktu      = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-waktu']
        indexes = [
            # Query: riwayat per item diurutkan waktu (paling sering)
            models.Index(fields=['item', '-waktu'], name='idx_restock_item_waktu'),
            # Query: riwayat per user (siapa yang stok/ambil)
            models.Index(fields=['user', '-waktu'], name='idx_restock_user_waktu'),
        ]

    def __str__(self):
        return f"{self.item.nama} {'+' if self.delta >= 0 else ''}{self.delta} ({self.waktu:%Y-%m-%d})"


class ProductPrice(models.Model):
    kategori = models.CharField(max_length=50, db_index=True)
    nama_produk = models.CharField(max_length=100, db_index=True)
    harga = models.IntegerField(default=0)
    material = models.CharField(max_length=100, null=True, blank=True)
    price_type = models.CharField(max_length=20, default='flat', db_index=True)
    tiers = models.JSONField(null=True, blank=True)

    class Meta:
        indexes = [
            # Query: cari produk by kategori (dropdown filter pricelist)
            models.Index(fields=['kategori', 'nama_produk'], name='idx_price_kat_produk'),
            # Query: cari by kategori + material (kalkulasi harga)
            models.Index(fields=['kategori', 'material'], name='idx_price_kat_material'),
        ]

    def __str__(self):
        return f"{self.nama_produk} - Rp{self.harga}"

# FIX: Rename dari AppConfig -> SystemConfig untuk hindari konflik dengan django.apps.AppConfig
class SystemConfig(models.Model):
    key = models.CharField(max_length=50, primary_key=True)
    value = models.TextField()

    def __str__(self):
        return self.key

class FAQ(models.Model):
    pertanyaan = models.CharField(max_length=200, primary_key=True)
    jawaban = models.TextField()

    def __str__(self):
        return self.pertanyaan


def sync_contact_for_whatsapp(nomor_wa):
    """
    Sinkronisasi otomatis data Contact berdasarkan nomor_wa.
    Menghitung total_order, total_spent, last_order, dan memperbarui nama terbaru.
    """
    if not nomor_wa or not isinstance(nomor_wa, str):
        logger.warning(f"Invalid WhatsApp number (empty or not string): {nomor_wa}")
        return

    import re
    # Bersihkan nomor WA dari spasi, tanda hubung, kurung
    cleaned_wa = re.sub(r'[\s\-()]+', '', nomor_wa)
    if not re.match(r'^\+?\d{4,15}$', cleaned_wa):
        logger.warning(f"Invalid WhatsApp number format: '{nomor_wa}'")
        return

    try:
        from django.db.models import Sum
        from .models import Order, Contact
        
        # Gunakan latest order untuk nama ter-update
        latest_order = Order.objects.filter(nomor_wa=nomor_wa).exclude(status_global='batal').order_by('-waktu').first()
        if not latest_order:
            latest_order = Order.objects.filter(nomor_wa=nomor_wa).order_by('-waktu').first()
            
        if not latest_order:
            return
            
        nama = latest_order.nama
        contact, created = Contact.objects.get_or_create(
            nomor_wa=nomor_wa,
            defaults={'nama': nama}
        )
        if contact.nama != nama:
            contact.nama = nama
            
        active_orders = Order.objects.filter(nomor_wa=nomor_wa).exclude(status_global='batal')
        contact.total_order = active_orders.count()
        
        latest_active_time = active_orders.order_by('-waktu').values_list('waktu', flat=True).first()
        if latest_active_time:
            contact.last_order = latest_active_time.date()
        else:
            contact.last_order = latest_order.waktu.date()
            
        total_spent_val = active_orders.aggregate(total=Sum('total_harga'))['total'] or 0
        contact.total_spent = total_spent_val
        contact.save()

        # Otomatis sinkronkan juga ke Master Data Pelanggan (Customer)
        try:
            # Cocokkan nomor yang sudah dinormalisasi (08.. == 628..), bukan persis,
            # supaya pelanggan lama tidak terduplikasi (services/pelanggan_nomor.py).
            from .services.pelanggan_nomor import dapatkan_atau_buat_customer
            cust, cust_created = dapatkan_atau_buat_customer(nomor_wa, nama)
            if contact.customer_id is None:
                Contact.objects.filter(pk=contact.pk).update(customer=cust)
            if cust.nama != nama and nama:
                cust.nama = nama
                cust.save(update_fields=['nama', 'updated_at'])
        except Exception as cust_err:
            logger.warning(f"Failed to auto-sync Master Customer for {nomor_wa}: {cust_err}")
    except Exception as e:
        logger.error(f"Failed to sync contact stats for {nomor_wa}: {e}")


# ---------------------------------------------------------
# 11. SISTEM KOMPLAIN & GARANSI CETAK ULANG
# ---------------------------------------------------------
class KomplainOrder(models.Model):
    JENIS_CHOICES = [
        ('salah_ukuran', 'Salah Ukuran'),
        ('warna_pudar', 'Warna Pudar / Buram'),
        ('salah_desain', 'Salah Desain / File'),
        ('sobek_rusak', 'Sobek / Rusak Saat Produksi'),
        ('pemasangan', 'Masalah Pemasangan'),
        ('lainnya', 'Lainnya'),
    ]
    STATUS_CHOICES = [
        ('masuk', 'Komplain Masuk'),
        ('diproses', 'Sedang Diproses'),
        ('cetak_ulang', 'Dijadwalkan Cetak Ulang'),
        ('selesai', 'Selesai / Resolved'),
        ('ditolak', 'Ditolak / Tidak Valid'),
    ]
    RESOLUSI_CHOICES = [
        ('cetak_ulang_gratis', 'Cetak Ulang Gratis (Garansi)'),
        ('cetak_ulang_bayar', 'Cetak Ulang Biaya Customer'),
        ('diskon_kompensasi', 'Diskon / Kompensasi'),
        ('ditolak', 'Ditolak'),
    ]

    order = models.ForeignKey(
        Order, on_delete=models.CASCADE, related_name='komplain',
        help_text="Order yang dikomplain oleh pelanggan"
    )
    dicatat_oleh = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='komplain_dicatat', help_text="Staff/Kasir yang menerima komplain"
    )
    ditangani_oleh = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='komplain_ditangani', help_text="Manager yang menangani resolusi"
    )
    jenis_komplain = models.CharField(max_length=30, choices=JENIS_CHOICES, default='lainnya')
    deskripsi = models.TextField(help_text="Penjelasan detail komplain dari pelanggan")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='masuk', db_index=True)
    resolusi = models.CharField(max_length=30, choices=RESOLUSI_CHOICES, null=True, blank=True)
    catatan_resolusi = models.TextField(null=True, blank=True, help_text="Catatan penyelesaian dari manager")
    perlu_cetak_ulang = models.BooleanField(default=False)
    foto_bukti = models.URLField(max_length=500, null=True, blank=True, help_text="Link foto/bukti komplain (Google Drive/URL)")
    waktu_masuk = models.DateTimeField(default=timezone.now, db_index=True)
    waktu_selesai = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-waktu_masuk']
        indexes = [
            models.Index(fields=['status', '-waktu_masuk'], name='idx_komplain_status_waktu'),
            models.Index(fields=['order'], name='idx_komplain_order'),
        ]

    def __str__(self):
        return f"Komplain #{self.id} — {self.order.id} [{self.get_status_display()}]"


class KomplainLog(models.Model):
    """Riwayat update status penanganan komplain."""
    komplain = models.ForeignKey(KomplainOrder, on_delete=models.CASCADE, related_name='logs')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    status_baru = models.CharField(max_length=20)
    catatan = models.TextField(blank=True, default='')
    waktu = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-waktu']

    def __str__(self):
        return f"Log Komplain #{self.komplain.id} → {self.status_baru}"


# ---------------------------------------------------------
# 12. CRM: CUSTOMER ACTIVITY & PENJADWALAN
# ---------------------------------------------------------
class CustomerActivity(models.Model):
    TIPE_CHOICES = [
        ('call', 'Telepon'),
        ('whatsapp', 'Kirim WhatsApp'),
        ('design_check', 'Konfirmasi Desain'),
        ('payment_followup', 'Follow-up Pembayaran'),
        ('other', 'Lainnya'),
    ]
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='activities', null=True, blank=True)
    pic = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='customer_activities')
    tipe = models.CharField(max_length=25, choices=TIPE_CHOICES, default='other')
    keterangan = models.TextField(help_text="Detail aktivitas/follow-up")
    waktu_jatuh_tempo = models.DateField(db_index=True)
    selesai = models.BooleanField(default=False, db_index=True)
    waktu_selesai = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['waktu_jatuh_tempo']

    def __str__(self):
        return f"{self.get_tipe_display()} - {self.waktu_jatuh_tempo}"


# ---------------------------------------------------------
# 13. MRP: BILL OF MATERIALS (BOM)
# ---------------------------------------------------------
class BillOfMaterials(models.Model):
    # `product_price` = tautan LAMA ke ProductPrice (legacy) — dipertahankan
    # nullable supaya deduct_job_materials_if_needed() (JobBoard dari Order
    # lama, dicocokkan dari teks bebas OrderItem.jenis_produk/bahan) tetap
    # jalan tanpa berubah untuk data lama.
    # `product`/`variant` = tautan BARU ke katalog Product/ProductVariant
    # asli (product_models) — dipakai UI "Tambah Bahan" di detail produk.
    # Sebelum ini, UI itu menyimpan lewat product_price yang dicocokkan
    # HANYA dari string nama produk, jadi bahan yang ditambahkan tidak
    # pernah benar-benar terhubung ke Product asli maupun ikut potong stok
    # otomatis untuk produk POS (bug ditemukan & diperbaiki 2026-08-12).
    product_price = models.OneToOneField(
        ProductPrice, on_delete=models.CASCADE, related_name='bom',
        null=True, blank=True, help_text="[Legacy] Produk lama yang dirujuk",
    )
    product = models.ForeignKey(
        'Product', on_delete=models.CASCADE, null=True, blank=True,
        related_name='bom_list', db_index=True,
    )
    variant = models.ForeignKey(
        'ProductVariant', on_delete=models.CASCADE, null=True, blank=True,
        related_name='bom_list',
    )
    nama = models.CharField(max_length=100)
    keterangan = models.TextField(blank=True, null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['product', 'variant'],
                condition=models.Q(product__isnull=False) & models.Q(variant__isnull=False),
                name='unique_bom_per_product_variant',
            ),
            models.UniqueConstraint(
                fields=['product'],
                condition=models.Q(product__isnull=False) & models.Q(variant__isnull=True),
                name='unique_bom_per_product_no_variant',
            ),
        ]

    def __str__(self):
        if self.product_id:
            label = self.product.nama + (f" ({self.variant.nama_varian})" if self.variant_id else "")
            return f"BoM: {label}"
        if self.product_price_id:
            return f"BoM: {self.product_price.nama_produk} ({self.product_price.material or ''})"
        return f"BoM: {self.nama}"


class BoMItem(models.Model):
    bom = models.ForeignKey(BillOfMaterials, on_delete=models.CASCADE, related_name='items')
    inventory_item = models.ForeignKey(InventoryItem, on_delete=models.CASCADE)
    qty_required_per_unit = models.FloatField(default=1.0, help_text="Jumlah bahan baku per unit / m2 produk jadi")

    def __str__(self):
        return f"{self.bom.product.nama_produk} <- {self.inventory_item.nama} ({self.qty_required_per_unit} {self.inventory_item.satuan})"

# ---------------------------------------------------------
# 14. Shift Timing (POS V1)
# ---------------------------------------------------------
class ShiftTiming(models.Model):
    judul = models.CharField(max_length=100)
    jam_mulai = models.TimeField()
    jam_berakhir = models.TimeField()

    def __str__(self):
        return f"{self.judul}: {self.jam_mulai} - {self.jam_berakhir}"

# ---------------------------------------------------------
# 15. POS Antrian Device
# ---------------------------------------------------------
class POSAntrianDevice(models.Model):
    serial_perangkat = models.CharField(max_length=150, unique=True)
    prefix = models.CharField(max_length=50, blank=True, null=True)

    def __str__(self):
        return f"{self.serial_perangkat} ({self.prefix or ''})"

# ---------------------------------------------------------
# 16. Saldo Kas Harian (V1)
# ---------------------------------------------------------
class SaldoKasHarian(models.Model):
    # localdate (bukan timezone.now) — DateField harus diberi date, bukan datetime.
    # Dengan timezone.now, membuat record tanpa `tanggal` membuat serializer DRF
    # gagal ("Expected a date, but got a datetime") sehingga buka shift error 500.
    tanggal = models.DateField(default=timezone.localdate)
    kasir = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='saldo_kas_harian')
    shift = models.CharField(max_length=150)
    kas_awal = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    kas_akhir = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True)
    # Jejak waktu & catatan penutupan. Sebelumnya dikirim frontend tapi tidak ada
    # di model, sehingga dibuang diam-diam oleh serializer.
    waktu_buka = models.DateTimeField(null=True, blank=True)
    waktu_tutup = models.DateTimeField(null=True, blank=True, help_text="Terisi saat shift ditutup")
    catatan = models.TextField(blank=True, default='')

    def __str__(self):
        return f"{self.tanggal} - {self.kasir.username} - {self.shift} (Awal: {self.kas_awal}, Akhir: {self.kas_akhir})"

# ---------------------------------------------------------
# 18. Metode Pembayaran POS (Pengaturan POS > Pembayaran)
# ---------------------------------------------------------
# Import new models from product_models
from .product_models import *
from .purchase_workflow_models import PurchaseActivityLog
from . import signals_bahan_baku  # noqa: F401  (registrasi sinyal sinkron stok bahan baku)
from . import signals_hpp_order  # noqa: F401  (jurnal HPP mutasi stok Order)

# Import new models from marketing_models
from .marketing_models import *

# Import new models from customer_models
from .customer_models import *

# Import new models from production_models
from .production_models import *

# Import new models from finance_models (Pendapatan/Pengeluaran)
from .finance_models import *

# Model POS. Sebelumnya hanya ikut terdaftar lewat api/urls.py -> pos_views,
# sehingga tidak ada saat models.py dimuat. JobBoard.pos_sale_item merujuk
# POSSaleItem, jadi registrasinya harus pasti — bukan efek samping impor URL.
from .pos_models import *

# Model integrasi eksternal (mis. FrappeProductSync -- sinkronisasi Product
# satu arah ke Frappe, fase 1, 2026-09-09).
from .integration_models import *

# Import model Penggunaan Mesin (Mesin, PenggunaanMesin, MaintenanceMesin)
from .machine_models import *

# Laporan Produksi SPV: target & kendala operasional per periode (lihat
# laporan_produksi_models.py -- beda dari production_models.py yang soal
# biaya produksi/BOM).
from .laporan_produksi_models import *

# Laporan Kerja Harian Admin/SPV Finance: target & kendala operasional
# lingkup keuangan (lihat laporan_keuangan_models.py, pola sama dengan
# LaporanTargetProduksi tapi tanpa divisi produksi).
from .laporan_keuangan_models import *

# Model Permintaan Bahan (Material Requisition) -- alur Kordiv/SPV -> gudang,
# tidak mengubah stok/jurnal (lihat requisition_models.py).
from .requisition_models import *

# Order yang dibuat Sales dari CRM (jembatan CRM -> Bintang, 2026-09-26).
from .crm_order_models import *

# Notifikasi stok minimum (2026-09-26, UAT INV-06).
from .notifikasi_stok_models import *
from .reorder_models import *  # noqa: F401,F403
# Pengembalian pekerjaan ke tahap sebelumnya (PRD-05 UAT, 2026-09-29).
from .pengembalian_job_models import *  # noqa: F401,F403
from .insentif_models import *  # noqa: F401,F403
# Struk online + survei kepuasan pelanggan (2026-10-06).
from .survei_models import *  # noqa: F401,F403
# Pesanan sesi foto StarFoto (2026-10-11).
from .starfoto_models import *  # noqa: F401,F403
# Dinas luar staff (2026-10-11).
from .dinas_models import *  # noqa: F401,F403
# Order kasir dikirim ke CRM (2026-10-12).
from .crm_push_models import *  # noqa: F401,F403
# Langganan notifikasi Web Push per perangkat (2026-10-21).
from .webpush_models import *
# Serah terima SPK antar shift (2026-12-20, F1 approved).
from .serah_terima_models import *  # noqa: F401,F403
