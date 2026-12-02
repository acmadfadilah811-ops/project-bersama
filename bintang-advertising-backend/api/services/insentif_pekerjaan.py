"""Rincian insentif per SPK (2026-09-30). Aturan:

- Baris otomatis dibuat dari master JenisInsentif (aktif, divisi target =
  divisi tahap SPK) saat SPK terbit. Idempotent: (job, jenis) unik, nominal
  yang sudah dikustom Manager tidak ditimpa saat SPK diterbitkan ulang.
- JobBoard.insentif = jumlah semua baris (satu-satunya angka yang dibaca
  timecard/slip gaji/kinerja HR), disinkronkan setiap ada perubahan.
- Ubah manual (tambah/ubah/hapus) hanya untuk SPK yang belum selesai --
  begitu selesai insentifnya terkunci supaya gaji yang sudah dihitung tidak
  bergeser diam-diam.
"""
from django.db import transaction
from django.db.models import Q, Sum
from rest_framework.exceptions import ValidationError

from ..insentif_models import InsentifPekerjaan, InsentifProduk, JenisInsentif
from ..models import JobBoard

NAMA_MANUAL = 'Insentif manual'
PESAN_TERKUNCI = 'SPK ini sudah selesai, insentifnya terkunci dan tidak bisa diubah lagi.'


def sinkron_total(job):
    total = job.rincian_insentif.aggregate(t=Sum('nominal'))['t'] or 0
    if job.insentif != total:
        JobBoard.objects.filter(pk=job.pk).update(insentif=total)
        job.insentif = total
    return total


def _pastikan_bisa_diubah(job):
    if job.status_pekerjaan == 'selesai':
        raise ValidationError({'error': PESAN_TERKUNCI})


def _sumber_item(job):
    """(product_id, qty, luas_m2_total, nilai_jual) dari baris pesanan/kasir SPK ini.
    nilai_jual = harga jual baris (OrderItem.harga_jual / POSSaleItem.subtotal), dasar insentif persen.

    qty & luas pakai job.qty_dikerjakan (porsi JOB INI) kalau sudah dibagi ke
    operator lain (2026-11-24, lihat services/split_job.py) -- supaya insentif
    "per qty"/"per m2" prorata sesuai porsi masing-masing operator, bukan dobel
    (tiap baris JobBoard hasil split menunjuk order_item/pos_sale_item yang sama,
    qty totalnya tetap dari sana). nilai_jual (dasar insentif persen) SENGAJA
    tidak diprorata -- di luar scope qty/m2, tidak diminta user."""
    if job.order_item_id:
        item, nilai = job.order_item, job.order_item.harga_jual
    elif job.pos_sale_item_id:
        item, nilai = job.pos_sale_item, job.pos_sale_item.subtotal
    else:
        return None, 0, 0, 0
    # product_id boleh kosong (item bebas/paket): insentif persen tetap butuh nilai jualnya.
    qty = float(job.qty_dikerjakan) if job.qty_dikerjakan is not None else float(item.qty or 0)
    luas = float(item.panjang or 0) * float(item.lebar or 0) * qty
    return item.product_id, qty, luas, float(nilai or 0)


def nominal_jenis(jenis, nilai_jual):
    """Nominal baris dari Jenis Insentif umum: tetap, atau persen dari harga jual item."""
    if jenis.cara_hitung == JenisInsentif.CARA_PERSEN:
        return int(round(nilai_jual * float(jenis.persen) / 100))
    return jenis.nominal_default


def nominal_aturan_produk(aturan, qty, luas, nilai_jual=0):
    if aturan.cara_hitung == InsentifProduk.CARA_PERSEN:
        return int(round(nilai_jual * float(aturan.persen) / 100))
    if aturan.cara_hitung == InsentifProduk.CARA_FLAT:
        return aturan.nominal
    if aturan.cara_hitung == InsentifProduk.CARA_M2:
        return int(round(aturan.nominal * luas))
    return int(round(aturan.nominal * qty))


@transaction.atomic
def terapkan_otomatis(job):
    """Tambahkan baris insentif otomatis untuk divisi tahap SPK ini.

    Insentif per produk (2026-10-15) didahulukan: bila produk SPK punya aturan
    aktif untuk divisi ini, Jenis Insentif umum divisi tidak dipakai."""
    divisi_id = job.tahap.divisi_id if job.tahap_id else None
    if divisi_id:
        product_id, qty, luas, nilai_jual = _sumber_item(job)
        aturan = None
        if product_id:
            aturan = InsentifProduk.objects.select_related('product').filter(
                product_id=product_id, divisi_id=divisi_id, aktif=True,
            ).first()
        if aturan is not None:
            InsentifPekerjaan.objects.get_or_create(
                job=job, aturan_produk=aturan,
                defaults={
                    'nama': f'Insentif {aturan.product.nama}'[:100],
                    # Hanya nominal; rumus hitungan tidak ditampilkan di SPK.
                    'nominal': nominal_aturan_produk(aturan, qty, luas, nilai_jual),
                    'otomatis': True,
                },
            )
            return sinkron_total(job)
        # Jenis ber-unit hanya untuk SPK di divisi unit yang sama (2026-10-11).
        unit_id = job.tahap.divisi.unit_bisnis_id
        jenis_qs = JenisInsentif.objects.filter(aktif=True, divisi__id=divisi_id)
        if unit_id:
            jenis_qs = jenis_qs.filter(Q(unit_bisnis__isnull=True) | Q(unit_bisnis_id=unit_id))
        for jenis in jenis_qs:
            InsentifPekerjaan.objects.get_or_create(
                job=job, jenis=jenis,
                defaults={'nama': jenis.nama, 'nominal': nominal_jenis(jenis, nilai_jual), 'otomatis': True},
            )
    return sinkron_total(job)


@transaction.atomic
def resinkron_qty(job):
    """Hitung ulang nominal baris otomatis yang basisnya qty/m2 (InsentifProduk
    cara_hitung qty/m2) sesuai qty_dikerjakan job SAAT INI -- dipakai setelah
    operator membagi sisa qty ke operator lain (services/split_job.py), karena
    job asal yang qty-nya mengecil TIDAK otomatis menyusutkan baris yang sudah
    dibuat (terapkan_otomatis pakai get_or_create, sengaja tidak menimpa nominal
    yang sudah ada -- lihat docstring modul). Baris flat/persen tidak disentuh:
    basisnya bukan qty, di luar scope permintaan split qty ini."""
    _, qty, luas, nilai_jual = _sumber_item(job)
    baris_qs = job.rincian_insentif.filter(
        otomatis=True, aturan_produk__isnull=False,
        aturan_produk__cara_hitung__in=[InsentifProduk.CARA_QTY, InsentifProduk.CARA_M2],
    ).select_related('aturan_produk')
    berubah = False
    for baris in baris_qs:
        baru = nominal_aturan_produk(baris.aturan_produk, qty, luas, nilai_jual)
        if baris.nominal != baru:
            baris.nominal = baru
            baris.save(update_fields=['nominal', 'diubah_pada'])
            berubah = True
    if berubah:
        sinkron_total(job)
    return job.insentif


def bisa_dibagi_qty(job):
    """SPK ini aman dibagi ke operator lain (services/split_job.py) kalau
    aturan insentif otomatis yang match (kalau ada) basisnya qty/m2 --
    resinkron_qty memprorata nominalnya dengan benar. Aturan flat/persen
    (InsentifProduk) atau JenisInsentif umum apa pun TIDAK diprorata (lihat
    resinkron_qty) -- job hasil split akan dapat insentif otomatis penuh lagi
    di atas job asal, jadi dobel. Tidak ada aturan sama sekali juga aman
    (tidak ada insentif otomatis yang bisa dobel). Dicek di backend supaya
    jadi satu-satunya sumber kebenaran untuk tombol "Bagi" di frontend
    maupun endpoint bagi-operator itu sendiri (2026-11-28)."""
    if not job.tahap_id:
        return True
    divisi_id = job.tahap.divisi_id
    product_id = _sumber_item(job)[0]
    if product_id:
        aturan = InsentifProduk.objects.filter(
            product_id=product_id, divisi_id=divisi_id, aktif=True,
        ).first()
        if aturan is not None:
            return aturan.cara_hitung in (InsentifProduk.CARA_QTY, InsentifProduk.CARA_M2)
    unit_id = job.tahap.divisi.unit_bisnis_id
    jenis_qs = JenisInsentif.objects.filter(aktif=True, divisi__id=divisi_id)
    if unit_id:
        jenis_qs = jenis_qs.filter(Q(unit_bisnis__isnull=True) | Q(unit_bisnis_id=unit_id))
    return not jenis_qs.exists()


@transaction.atomic
def set_baris_manual(job, nominal, user=None):
    """Satu baris 'Insentif manual' (nominal 0 = hapus). Dipakai jalur lama
    yang mengirim satu angka insentif (penerbitan SPK, ubah insentif SPK)."""
    nominal = max(0, int(nominal or 0))
    qs = job.rincian_insentif.filter(jenis__isnull=True, otomatis=False, nama=NAMA_MANUAL)
    baris = qs.first()
    if nominal == 0:
        qs.delete()
    elif baris:
        if baris.nominal != nominal:
            baris.nominal = nominal
            baris.save(update_fields=['nominal', 'diubah_pada'])
    else:
        InsentifPekerjaan.objects.create(job=job, nama=NAMA_MANUAL, nominal=nominal, dibuat_oleh=user)
    return sinkron_total(job)


@transaction.atomic
def atur_total(job, total, user=None):
    """Jalur lama 'ubah insentif' (satu angka total): baris manual diatur
    sehingga total SPK = angka itu; baris otomatis tidak disentuh. Kalau
    baris otomatis saja sudah melebihi total, total mengikuti baris otomatis."""
    _pastikan_bisa_diubah(job)
    lain = job.rincian_insentif.exclude(nama=NAMA_MANUAL, jenis__isnull=True, otomatis=False).aggregate(t=Sum('nominal'))['t'] or 0
    return set_baris_manual(job, max(0, int(total or 0) - lain), user)


def _angka(nominal):
    try:
        nilai = int(nominal)
    except (TypeError, ValueError):
        raise ValidationError({'nominal': 'Nominal harus berupa angka.'})
    if nilai < 0:
        raise ValidationError({'nominal': 'Nominal tidak boleh negatif.'})
    return nilai


@transaction.atomic
def tambah(job, user, *, jenis_id=None, nama='', nominal=None, catatan=''):
    _pastikan_bisa_diubah(job)
    jenis = None
    if jenis_id:
        jenis = JenisInsentif.objects.filter(pk=jenis_id, aktif=True).first()
        if not jenis:
            raise ValidationError({'jenis_id': 'Jenis insentif tidak ditemukan atau tidak aktif.'})
        if job.rincian_insentif.filter(jenis=jenis).exists():
            raise ValidationError({'jenis_id': f"Jenis '{jenis.nama}' sudah ada di SPK ini."})
        nama = jenis.nama
        if nominal in (None, ''):
            nominal = nominal_jenis(jenis, _sumber_item(job)[3])
    nama = str(nama or '').strip()
    if not nama:
        raise ValidationError({'nama': 'Nama insentif wajib diisi.'})
    baris = InsentifPekerjaan.objects.create(
        job=job, jenis=jenis, nama=nama[:100], nominal=_angka(nominal),
        catatan=str(catatan or '')[:255], dibuat_oleh=user,
    )
    sinkron_total(job)
    return baris


@transaction.atomic
def ubah(baris, *, nominal=None, catatan=None):
    _pastikan_bisa_diubah(baris.job)
    if nominal is not None:
        baris.nominal = _angka(nominal)
    if catatan is not None:
        baris.catatan = str(catatan)[:255]
    baris.save()
    sinkron_total(baris.job)
    return baris


@transaction.atomic
def hapus(baris):
    job = baris.job
    _pastikan_bisa_diubah(job)
    baris.delete()
    sinkron_total(job)
