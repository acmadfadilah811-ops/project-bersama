"""Logika Permintaan Bahan (Material Requisition): Kordiv ajukan -> Supervisor
setuju -> SPV Finance teruskan ke Owner -> Owner acc final -> gudang memproses
pengadaan -> pemohon menerima. View hanya memanggil fungsi di sini.

TIDAK mengubah stok (InventoryItem.stok) maupun jurnal -- lihat requisition_models.py.

Alur persetujuan berjenjang (2026-12-19, permintaan user):
    diajukan -> disetujui_spv -> disetujui_finance -> disetujui_owner -> disiapkan -> diterima
Bisa ditolak di tahap SPV/Finance/Owner manapun -> 'ditolak'.

Siapa boleh apa (Owner & Manager override di SEMUA tahap persetujuan -- pola yang
sama dengan alur lama, supaya kewenangan atasan tidak pernah terkunci):
- Mengajukan       : kordiv, spv (manager/owner boleh atas nama sendiri).
- Setuju tahap SPV     : role spv (hanya utk permintaan BAWAHANNYA, bukan miliknya
  sendiri -- pola sama dgn scoping Papan Kerja, get_subordinate_user_ids) + owner/manager.
- Setuju tahap Finance : role spv_finance + owner/manager.
- Setuju tahap Owner   : role owner + manager.
- Menyiapkan (pengadaan): admin (gudang), manager, owner.
- Menerima         : pemohon sendiri.
- Membatalkan      : pemohon (selama masih 'diajukan'); owner/manager/spv_finance
  di status aktif manapun sebelum diterima.
"""

from decimal import Decimal, InvalidOperation

from django.db import IntegrityError, transaction
from django.utils import timezone

from api.models import InventoryItem, JobBoard, MaterialRequisition, MaterialRequisitionItem
from api.permissions import get_subordinate_user_ids

MAKS_ITEM = 30
ROLE_PEMOHON = ('kordiv', 'spv', 'manager', 'owner')
ROLE_GUDANG = ('admin', 'manager', 'owner', 'spv_finance')
ROLE_LIHAT_SEMUA = ('owner', 'manager', 'admin', 'spv_finance')
ROLE_OVERRIDE = ('owner', 'manager')
# Tahap pembatalan oleh atasan (bukan pemohon) -- sama dgn ROLE_OVERRIDE + spv_finance
# (pola lama: SPV Finance ikut berwenang membatalkan, warisan alur 1-tahap).
ROLE_PEMBATAL_ATASAN = ('owner', 'manager', 'spv_finance')
ROLE_BOLEH_AKSES = ('owner', 'manager', 'admin', 'spv', 'kordiv', 'spv_finance')
STATUS_AKTIF = ('diajukan', 'disetujui_spv', 'disetujui_finance', 'disetujui_owner', 'disiapkan')

# Tahap persetujuan: status saat ini -> (role utama yang berwenang, status berikutnya bila setuju)
_TAHAP_SETUJU = {
    'diajukan': ('spv', 'disetujui_spv'),
    'disetujui_spv': ('spv_finance', 'disetujui_finance'),
    'disetujui_finance': ('owner', 'disetujui_owner'),
}


class RequisitionError(Exception):
    """Aturan alur dilanggar (status salah, qty tidak valid, dsb) -> HTTP 400."""


class RequisitionForbidden(Exception):
    """Pengguna tidak berhak melakukan aksi ini -> HTTP 403."""


def _role(user):
    return getattr(user, 'role', '')


def queryset_untuk(user):
    """Permintaan yang boleh DILIHAT pengguna (scoping di sisi server)."""
    qs = MaterialRequisition.objects.select_related(
        'pemohon', 'divisi', 'job', 'disetujui_oleh', 'disiapkan_oleh',
        'disetujui_spv_oleh', 'disetujui_finance_oleh',
    ).prefetch_related('items__item')
    role = _role(user)
    if role in ROLE_LIHAT_SEMUA:
        return qs
    if role == 'spv':
        return qs.filter(pemohon_id__in=get_subordinate_user_ids(user))
    if role == 'kordiv':
        return qs.filter(pemohon=user)
    return qs.none()


def boleh_tahap(user, req, role_utama):
    """Berwenang bertindak (setuju/tolak) pada tahap yang memerlukan `role_utama`.
    Owner & Manager override di semua tahap. SPV hanya utk bawahannya sendiri."""
    role = _role(user)
    # Pemisahan tugas: tak seorang pun menyetujui permintaannya sendiri (kecuali Owner).
    if req.pemohon_id == user.id and role != 'owner':
        return False
    if role in ROLE_OVERRIDE:
        return True
    if role != role_utama:
        return False
    if role == 'spv':
        return req.pemohon_id in get_subordinate_user_ids(user)
    return True


def _ke_decimal(nilai, nama):
    try:
        d = Decimal(str(nilai).replace(',', '.'))
    except (InvalidOperation, ValueError, TypeError):
        raise RequisitionError(f'Qty untuk {nama} tidak valid.')
    if d.is_nan() or d.is_infinite():
        raise RequisitionError(f'Qty untuk {nama} tidak valid.')
    return d


def _nomor_baru():
    prefix = f"MR{timezone.localdate().strftime('%y%m%d')}-"
    last = MaterialRequisition.objects.filter(nomor__startswith=prefix).order_by('-nomor').first()
    urut = 1
    if last:
        try:
            urut = int(last.nomor[len(prefix):]) + 1
        except ValueError:
            urut = 1
    return f'{prefix}{urut:04d}'


def _ambil_terkunci(req_id):
    try:
        return MaterialRequisition.objects.select_for_update().get(pk=req_id)
    except MaterialRequisition.DoesNotExist:
        raise RequisitionError('Permintaan tidak ditemukan.')


def buat_permintaan(user, *, keperluan='', items=None, job_id=None):
    if _role(user) not in ROLE_PEMOHON:
        raise RequisitionForbidden('Hanya Kordiv atau SPV yang dapat mengajukan permintaan bahan.')
    items = items or []
    if not items:
        raise RequisitionError('Tambahkan minimal satu bahan.')
    if len(items) > MAKS_ITEM:
        raise RequisitionError(f'Maksimal {MAKS_ITEM} bahan per permintaan.')

    baris = []
    dilihat = set()
    for entri in items:
        item_id = str((entri or {}).get('item_id') or '').strip()
        if not item_id:
            raise RequisitionError('Setiap baris wajib memilih bahan.')
        if item_id in dilihat:
            raise RequisitionError('Satu bahan hanya boleh muncul sekali per permintaan.')
        dilihat.add(item_id)
        qty = _ke_decimal(entri.get('qty'), item_id)
        if qty <= 0:
            raise RequisitionError('Qty harus lebih besar dari 0.')
        baris.append((item_id, qty, str(entri.get('catatan') or '').strip()[:255]))

    bahan = {b.id: b for b in InventoryItem.objects.filter(pk__in=[b[0] for b in baris])}
    hilang = [b[0] for b in baris if b[0] not in bahan]
    if hilang:
        raise RequisitionError(f"Bahan tidak ditemukan: {', '.join(hilang)}.")

    job = None
    if job_id:
        job = JobBoard.objects.filter(pk=job_id).first()
        if not job:
            raise RequisitionError('Pekerjaan terkait tidak ditemukan.')

    for percobaan in range(5):
        try:
            with transaction.atomic():
                req = MaterialRequisition.objects.create(
                    nomor=_nomor_baru(), pemohon=user, divisi=user.divisi, job=job,
                    keperluan=(keperluan or '').strip(),
                )
                MaterialRequisitionItem.objects.bulk_create([
                    MaterialRequisitionItem(requisition=req, item=bahan[i], qty_diminta=q, catatan=c)
                    for i, q, c in baris
                ])
            return req
        except IntegrityError:
            # Dua permintaan bersamaan dapat nomor yang sama -> coba lagi dgn nomor baru.
            if percobaan == 4:
                raise
    return req  # pragma: no cover


def _qty_per_item(req, peta, dasar, nama_dasar):
    """Kembalikan {item_row.id: Decimal}: nilai dari `peta` (item_id -> qty) atau
    default `dasar`(row); wajib 0 <= qty <= batas."""
    hasil = {}
    peta = {str(k): v for k, v in (peta or {}).items()}
    for row in req.items.all():
        batas = dasar(row)
        qty = _ke_decimal(peta[row.item_id], row.item_id) if row.item_id in peta else batas
        if qty < 0 or qty > batas:
            raise RequisitionError(
                f'Qty {row.item.nama} harus antara 0 dan {batas.normalize():f} ({nama_dasar}).'
            )
        hasil[row.id] = qty
    return hasil


# Tahap -> (field FK aktor, field waktu aktor) -- dipakai setujui() & tolak() utk
# mencatat siapa bertindak di tahap itu, baik menyetujui maupun menolak.
_FIELD_TAHAP = {
    'diajukan': ('disetujui_spv_oleh', 'disetujui_spv_pada'),
    'disetujui_spv': ('disetujui_finance_oleh', 'disetujui_finance_pada'),
    'disetujui_finance': ('disetujui_oleh', 'disetujui_pada'),  # tahap Owner, field lama dipakai ulang
}


@transaction.atomic
def setujui(req_id, user, qty_disetujui=None):
    req = _ambil_terkunci(req_id)
    tahap = _TAHAP_SETUJU.get(req.status)
    if not tahap:
        raise RequisitionError('Status permintaan ini tidak dapat disetujui.')
    role_utama, status_berikutnya = tahap
    if not boleh_tahap(user, req, role_utama):
        raise RequisitionForbidden('Anda tidak berwenang menyetujui permintaan pada tahap ini.')

    if req.status == 'diajukan':
        # Qty hanya diatur di tahap Supervisor; tahap Finance & Owner sesudahnya
        # murni sign-off (tolak kembali bila tidak setuju dgn qty yg sudah diatur SPV).
        per_baris = _qty_per_item(req, qty_disetujui, lambda r: r.qty_diminta, 'qty diminta')
        if not any(q > 0 for q in per_baris.values()):
            raise RequisitionError('Semua qty 0 -- gunakan Tolak bila permintaan tidak dipenuhi.')
        for row in req.items.all():
            row.qty_disetujui = per_baris[row.id]
            row.save(update_fields=['qty_disetujui'])

    oleh_field, pada_field = _FIELD_TAHAP[req.status]
    setattr(req, oleh_field, user)
    setattr(req, pada_field, timezone.now())
    req.status = status_berikutnya
    req.save(update_fields=['status', oleh_field, pada_field, 'updated_at'])
    return req


@transaction.atomic
def tolak(req_id, user, alasan):
    req = _ambil_terkunci(req_id)
    tahap = _TAHAP_SETUJU.get(req.status)
    if not tahap:
        raise RequisitionError('Hanya permintaan pada tahap persetujuan yang dapat ditolak.')
    role_utama, _status_berikutnya = tahap
    if not boleh_tahap(user, req, role_utama):
        raise RequisitionForbidden('Anda tidak berwenang menolak permintaan pada tahap ini.')
    alasan = (alasan or '').strip()
    if not alasan:
        raise RequisitionError('Alasan penolakan wajib diisi.')

    oleh_field, pada_field = _FIELD_TAHAP[req.status]
    setattr(req, oleh_field, user)
    setattr(req, pada_field, timezone.now())
    req.status = 'ditolak'
    req.catatan_penolakan = alasan
    req.save(update_fields=['status', 'catatan_penolakan', oleh_field, pada_field, 'updated_at'])
    return req


def _simpan_konversi_satuan(req, konversi):
    """Simpan satuan beli & isi per satuan beli ke InventoryItem master (dipakai
    ulang pengadaan berikutnya) -- dikirim gudang hanya utk bahan yang belum
    punya data konversi (mis. banner 1 roll = 70m, ivory 1 pack = 500 lembar).
    `konversi`: {item_id: {satuan_beli, isi_per_satuan_beli}}."""
    if not konversi:
        return
    item_ids = {row.item_id for row in req.items.all()}
    for item_id, data in konversi.items():
        item_id = str(item_id)
        if item_id not in item_ids:
            continue  # abaikan item di luar dokumen ini
        satuan_beli = str((data or {}).get('satuan_beli') or '').strip()[:20]
        isi_mentah = (data or {}).get('isi_per_satuan_beli')
        isi = None
        if isi_mentah not in (None, ''):
            try:
                isi = float(isi_mentah)
            except (TypeError, ValueError):
                raise RequisitionError(f'Isi per satuan beli untuk {item_id} tidak valid.')
            if isi <= 0:
                raise RequisitionError(f'Isi per satuan beli untuk {item_id} harus lebih besar dari 0.')

        item = InventoryItem.objects.filter(pk=item_id).select_for_update().first()
        if not item:
            continue
        update_fields = []
        if satuan_beli and satuan_beli != item.satuan_beli:
            item.satuan_beli = satuan_beli
            update_fields.append('satuan_beli')
        if isi is not None and isi != item.isi_per_satuan_beli:
            item.isi_per_satuan_beli = isi
            update_fields.append('isi_per_satuan_beli')
        if update_fields:
            item.save(update_fields=update_fields)


@transaction.atomic
def siapkan(req_id, user, qty_disiapkan=None, konversi=None):
    """Gudang memproses pengadaan bahan (tahap setelah Owner acc). Mengembalikan
    (req, peringatan_stok): peringatan hanya informasi (stok tercatat < qty
    disiapkan) -- TIDAK memblokir dan TIDAK mengubah stok."""
    req = _ambil_terkunci(req_id)
    if req.status != 'disetujui_owner':
        raise RequisitionError('Hanya permintaan yang sudah disetujui Owner yang dapat diproses pengadaannya.')
    if _role(user) not in ROLE_GUDANG:
        raise RequisitionForbidden('Hanya gudang (Admin) yang dapat menyiapkan bahan.')

    per_baris = _qty_per_item(req, qty_disiapkan, lambda r: r.qty_disetujui or Decimal('0'), 'qty disetujui')
    _simpan_konversi_satuan(req, konversi)
    peringatan = []
    for row in req.items.select_related('item'):
        row.qty_disiapkan = per_baris[row.id]
        row.save(update_fields=['qty_disiapkan'])
        stok = Decimal(str(row.item.stok))
        if row.qty_disiapkan > stok:
            peringatan.append({
                'item_id': row.item_id, 'nama': row.item.nama, 'satuan': row.item.satuan,
                'disiapkan': str(row.qty_disiapkan), 'stok_tercatat': str(stok),
            })
    req.status = 'disiapkan'
    req.disiapkan_oleh = user
    req.disiapkan_pada = timezone.now()
    req.save(update_fields=['status', 'disiapkan_oleh', 'disiapkan_pada', 'updated_at'])
    return req, peringatan


@transaction.atomic
def terima(req_id, user):
    req = _ambil_terkunci(req_id)
    if req.status != 'disiapkan':
        raise RequisitionError('Hanya permintaan berstatus Disiapkan yang dapat diterima.')
    if req.pemohon_id != user.id:
        raise RequisitionForbidden('Hanya pemohon yang dapat menandai bahan sudah diterima.')
    req.status = 'diterima'
    req.diterima_pada = timezone.now()
    req.save(update_fields=['status', 'diterima_pada', 'updated_at'])
    return req


@transaction.atomic
def batalkan(req_id, user):
    req = _ambil_terkunci(req_id)
    role = _role(user)
    if role in ROLE_PEMBATAL_ATASAN:
        boleh_status = STATUS_AKTIF
    elif req.pemohon_id == user.id:
        boleh_status = ('diajukan',)
    else:
        raise RequisitionForbidden('Anda tidak berwenang membatalkan permintaan ini.')
    if req.status not in boleh_status:
        raise RequisitionError('Permintaan pada status ini tidak dapat dibatalkan.')
    req.status = 'batal'
    req.save(update_fields=['status', 'updated_at'])
    return req


def aksi_untuk(user, req):
    """Aksi yang boleh dilakukan `user` pada `req` saat ini -- sumber kebenaran tunggal
    yang dipakai UI untuk menampilkan tombol (aturan TIDAK diduplikasi di frontend)."""
    role = _role(user)
    aksi = []
    tahap = _TAHAP_SETUJU.get(req.status)
    if tahap and boleh_tahap(user, req, tahap[0]):
        aksi += ['setujui', 'tolak']
    if req.status == 'disetujui_owner' and role in ROLE_GUDANG:
        aksi.append('siapkan')
    if req.status == 'disiapkan' and req.pemohon_id == user.id:
        aksi.append('terima')
    if (role in ROLE_PEMBATAL_ATASAN and req.status in STATUS_AKTIF) or (
            req.pemohon_id == user.id and req.status == 'diajukan'):
        aksi.append('batalkan')
    return aksi


def ringkasan(user):
    """Angka utk badge/notifikasi -- menghitung HANYA tahap yang jadi tanggung
    jawab UTAMA role ini (Owner/Manager override tahap lain lewat API, tapi
    badge cukup tunjukkan tahap mereka sendiri -- tahap Finance->Owner)."""
    role = _role(user)
    data = {'menunggu_persetujuan': 0, 'menunggu_disiapkan': 0, 'siap_diterima': 0}
    if role == 'spv':
        bawahan = get_subordinate_user_ids(user) - {user.id}
        data['menunggu_persetujuan'] = MaterialRequisition.objects.filter(
            status='diajukan', pemohon_id__in=bawahan).count()
    elif role == 'spv_finance':
        data['menunggu_persetujuan'] = MaterialRequisition.objects.filter(status='disetujui_spv').count()
    elif role in ROLE_OVERRIDE:
        data['menunggu_persetujuan'] = MaterialRequisition.objects.filter(status='disetujui_finance').count()
    if role in ROLE_GUDANG:
        data['menunggu_disiapkan'] = MaterialRequisition.objects.filter(status='disetujui_owner').count()
    if role in ROLE_PEMOHON:
        data['siap_diterima'] = MaterialRequisition.objects.filter(status='disiapkan', pemohon=user).count()
    data['total'] = sum(data.values())
    return data
