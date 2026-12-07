from django.conf import settings
from django.db import models


class CustomerGroup(models.Model):
    """Tipe Pelanggan (Pelanggan & Supplier > Tipe Pelanggan) — pengelompokan pelanggan
    (mis. Reseller, VIP) beserta diskon khusus per grup.

    Diskon Khusus otomatis diterapkan saat checkout Order & POS berdasarkan
    tipe pelanggan yang tertaut (lihat `hitung_diskon()`, dipakai
    api/pos_services.py dan Order.save()/update_totals() di api/models.py) --
    sebelumnya field ini tersimpan & tampil di form tapi TIDAK PERNAH benar-
    benar dipakai di mana pun (bug ditemukan audit 2026-09-08)."""
    TIPE_DISKON_CHOICES = [
        ('persen', 'Persentase (%)'),
        ('nominal', 'Nominal (Rp)'),
    ]

    nama = models.CharField(max_length=100, unique=True)
    tipe_diskon = models.CharField(max_length=10, choices=TIPE_DISKON_CHOICES, default='persen')
    diskon_persen = models.DecimalField(max_digits=5, decimal_places=2, default=0, help_text="Dipakai kalau tipe_diskon='persen'.")
    diskon_nominal = models.IntegerField(default=0, help_text="Dipakai kalau tipe_diskon='nominal'.")
    is_active = models.BooleanField(default=True)
    dibuat_oleh = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='customer_groups')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['nama']

    def __str__(self):
        return self.nama

    def hitung_diskon(self, subtotal):
        """Nominal diskon (Rp) untuk `subtotal` ini, sesuai tipe_diskon. Tidak
        pernah melebihi subtotal (mencegah total transaksi jadi negatif)."""
        if not self.is_active or not subtotal or subtotal <= 0:
            return 0
        if self.tipe_diskon == 'nominal':
            nilai = int(self.diskon_nominal or 0)
        else:
            nilai = int(round(float(subtotal) * float(self.diskon_persen or 0) / 100.0))
        return max(0, min(nilai, int(subtotal)))


class Customer(models.Model):
    """Pelanggan (Pelanggan & Supplier > Pelanggan) — entitas pelanggan mandiri, terpisah dari
    Contact (kontak WhatsApp/Order) sesuai keputusan agar tidak bercampur dengan alur order WA."""
    GENDER_CHOICES = [('L', 'Laki-laki'), ('P', 'Perempuan')]

    nama = models.CharField(max_length=255)
    kode_pelanggan = models.CharField(max_length=50, blank=True, default='')
    # Label unit bisnis (StarFoto / Star Advertising) -- murni penanda supaya
    # kasir input data pelanggan dengan benar & laporan lebih rapi. TIDAK
    # membatasi visibilitas -- satu pelanggan bisa saja transaksi di kedua
    # unit, jadi ini tidak dipakai di scoped_by_unit_bisnis().
    unit_bisnis = models.ForeignKey('UnitBisnis', on_delete=models.SET_NULL, null=True, blank=True, related_name='customers')
    customer_group = models.ForeignKey(CustomerGroup, on_delete=models.SET_NULL, null=True, blank=True, related_name='customers')
    handphone = models.CharField(max_length=20, blank=True, default='')
    email = models.EmailField(blank=True, default='')
    password = models.CharField(max_length=128, blank=True, default='', help_text="Opsional — login Toko Online/Pesan Online. Disimpan ter-hash.")
    jenis_kelamin = models.CharField(max_length=1, choices=GENDER_CHOICES, blank=True, default='')
    tanggal_lahir = models.DateField(null=True, blank=True)
    nama_perusahaan = models.CharField(max_length=255, blank=True, default='')
    batas_kredit = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    deposit = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    loyalty_points = models.PositiveIntegerField(default=0)
    terima_buletin = models.BooleanField(default=False)
    bekukan = models.BooleanField(default=False, help_text="Bekukan: pelanggan tidak bisa dipilih di POS")
    tanggal_berakhir = models.DateField(null=True, blank=True, help_text="Masa berlaku membership, kosongkan jika tidak ada")
    tanggal_bergabung = models.DateField(null=True, blank=True, help_text="Tanggal pelanggan pertama bergabung — manual atau dari import data lama, beda dari created_at (kapan record dibuat di sistem ini)")
    transaksi_terakhir = models.DateField(null=True, blank=True, help_text="Tanggal transaksi terakhir tercatat — termasuk histori sebelum migrasi sistem, diisi manual/import")
    catatan = models.TextField(blank=True, default='')
    alamat = models.TextField(blank=True, default='')
    negara = models.CharField(max_length=100, blank=True, default='')
    provinsi = models.CharField(max_length=100, blank=True, default='')
    kota = models.CharField(max_length=100, blank=True, default='')
    kecamatan = models.CharField(max_length=100, blank=True, default='')
    kode_pos = models.CharField(max_length=20, blank=True, default='')
    is_active = models.BooleanField(default=True)
    dibuat_oleh = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='customers')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.nama


class CustomerNoteTag(models.Model):
    """Tag bebas untuk Catatan Pelanggan — dibuat otomatis (get-or-create) saat diketik pertama kali."""
    nama = models.CharField(max_length=50, unique=True)

    class Meta:
        ordering = ['nama']

    def __str__(self):
        return self.nama


class CustomerNote(models.Model):
    """Catatan Pelanggan — satu 'kasus'/topik terkait pelanggan (judul, tanggal, tag, lampiran),
    yang bisa memuat banyak entri catatan (CustomerNoteEntry) sebagai log/riwayat."""

    customer = models.ForeignKey(Customer, on_delete=models.SET_NULL, null=True, blank=True, related_name='notes')
    customer_name = models.CharField(max_length=255, blank=True, default='', help_text="Snapshot nama saat dibuat, tetap terisi walau customer dihapus")
    judul = models.CharField(max_length=255, blank=True, default='')
    tanggal = models.DateField(null=True, blank=True)
    jam = models.TimeField(null=True, blank=True)
    tags = models.ManyToManyField(CustomerNoteTag, blank=True, related_name='notes')
    dibuat_oleh = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='customer_notes')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Catatan {self.customer_name or 'Umum'} — {self.judul or '(tanpa judul)'}"


class CustomerNoteEntry(models.Model):
    """Entri catatan berulang (label opsional + isi) di dalam satu CustomerNote, seperti log/riwayat."""
    note = models.ForeignKey(CustomerNote, on_delete=models.CASCADE, related_name='entries')
    label = models.CharField(max_length=100, blank=True, default='')
    content = models.TextField()
    dibuat_oleh = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='customer_note_entries')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"{self.label or 'Catatan'} (note #{self.note_id})"


def customer_note_document_path(instance, filename):
    return f'customer_notes/{instance.note_id}/{filename}'


class CustomerNoteDocument(models.Model):
    """Lampiran dokumen (gambar/PDF, maks. 5 per catatan, maks. 5MB/file)."""
    note = models.ForeignKey(CustomerNote, on_delete=models.CASCADE, related_name='documents')
    file = models.FileField(upload_to=customer_note_document_path)
    original_name = models.CharField(max_length=255, blank=True, default='')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.original_name or self.file.name


class CustomerReview(models.Model):
    """Ulasan Pelanggan — rating & komentar terkait kualitas produk/layanan.

    Sejak 2026-10-06 sebagian besar ulasan berasal otomatis dari saran survei
    struk online (sumber='survei', tertaut ke SurveiKepuasan, tidak bisa
    diubah). Input manual tetap ada untuk ulasan dari luar sistem.
    """
    SUMBER_CHOICES = [
        ('survei', 'Survei Struk Online'),
        ('google', 'Google Maps'),
        ('instagram', 'Instagram'),
        ('langsung', 'Langsung / Lisan'),
        ('lainnya', 'Lainnya'),
    ]
    customer = models.ForeignKey(Customer, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviews')
    sumber = models.CharField(max_length=20, choices=SUMBER_CHOICES, default='langsung')
    survei = models.OneToOneField(
        'api.SurveiKepuasan', on_delete=models.CASCADE, null=True, blank=True, related_name='ulasan',
    )
    nomor_transaksi = models.CharField(max_length=50, blank=True, default='')
    customer_name = models.CharField(max_length=255, blank=True, default='')
    rating = models.PositiveSmallIntegerField(default=5)
    comment = models.TextField()
    dibuat_oleh = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='customer_reviews')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Ulasan {self.customer_name or 'Umum'} ({self.rating} bintang)"


class Supplier(models.Model):
    """Supplier (Pelanggan & Supplier > Supplier) — data pemasok bahan baku/produk."""
    nama = models.CharField(max_length=255)
    kontak_pic = models.CharField(max_length=255, blank=True, default='')
    email = models.EmailField(blank=True, default='')
    phone = models.CharField(max_length=20, blank=True, default='')
    catatan = models.TextField(blank=True, default='')
    negara = models.CharField(max_length=100, blank=True, default='')
    provinsi = models.CharField(max_length=100, blank=True, default='')
    kota = models.CharField(max_length=100, blank=True, default='')
    kode_pos = models.CharField(max_length=20, blank=True, default='')
    alamat = models.TextField(blank=True, default='')
    foto = models.ImageField(upload_to='supplier_photos/', blank=True, null=True)
    is_active = models.BooleanField(default=True)
    akun_hutang = models.ForeignKey(
        'accounting.Account', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='suppliers_akun_hutang',
        help_text='Akun hutang default supplier ini (Pengaturan Supplier).',
    )
    jatuh_tempo_hari = models.PositiveIntegerField(
        null=True, blank=True, help_text='Jatuh tempo pembayaran hutang ke supplier ini, dalam hari.',
    )
    nama_bank = models.CharField(max_length=100, blank=True, default='')
    nomor_rekening = models.CharField(max_length=50, blank=True, default='')
    nama_pemilik_rekening = models.CharField(max_length=255, blank=True, default='')
    dibuat_oleh = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='suppliers')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.nama
