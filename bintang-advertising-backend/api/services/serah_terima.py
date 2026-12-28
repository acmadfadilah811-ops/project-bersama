"""Serah terima SPK antar shift (2026-12-20, desain F1 disetujui).

Lihat koordinasi/Desain Serah Terima Pekerjaan Antar Shift.md §6-7. Prinsip:
pembagian insentif = MEMECAH JOB (pola yang sama dengan services/split_job.py)
karena slip gaji/timecard membaca InsentifPekerjaan per `pic_staff` job --
tidak ada tabel insentif kedua. Job porsi A yang ditutup (`diserahkan=True`,
status_pekerjaan='selesai') SENGAJA diubah langsung lewat model (bukan lewat
JobBoardViewSet.perform_update) supaya efek samping penyelesaian produksi
(potong bahan, forward ke tahap berikut, tutup pesanan 'ready') TIDAK
terpicu dua kali -- itu semua akan terpicu wajar nanti saat job_baru milik B
benar-benar diselesaikan lewat Papan Kerja seperti biasa.
"""
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from ..models import CustomUser, JobBoard, OrderActivityLog
from ..permissions import get_subordinate_divisi_ids, get_subordinate_user_ids
from ..serah_terima_models import SerahTerimaJob
from . import insentif_pekerjaan
from .split_job import _operator_valid, _qty_saat_ini, bagi_ke_operator
from .web_push import kirim_ke_user

BATAS_NOTIFIKASI_SPV_JAM = 1
STATUS_AKTIF = ('antrean', 'dikerjakan')
TAUTAN = '/produksi'


def _beri_tahu(users, judul, pesan):
    kirim_ke_user([u for u in users if u], judul, pesan, TAUTAN, 'serah-terima')


def _catat(titipan, user, tindakan, keterangan):
    """Jejak di riwayat pesanan (SPK dari POS tidak punya Order, dilewati)."""
    job = titipan.job
    if not job.order_item_id:
        return
    OrderActivityLog.objects.create(
        order=job.order_item.order, user=user, tindakan=tindakan,
        keterangan=(
            f"{keterangan} {_nama_job(job)} dari '{titipan.dari.username if titipan.dari else '-'}' "
            f"ke '{titipan.ke.username if titipan.ke else '-'}', progres {titipan.progres_persen}%. "
            f"Catatan: {titipan.catatan}"
        ),
    )


def _nama_job(job):
    return f"SPK #{job.pk} {job.tahap.nama if job.tahap_id else ''}".strip()


def atasan_terkait(titipan):
    """SPV/Kordiv di rantai atasan pengirim/penerima; kalau struktur atasan belum
    diisi, SPV/Kordiv yang berdivisi sama dengan tahap SPK."""
    hasil = {}
    for orang in (titipan.dari, titipan.ke):
        atasan, langkah = getattr(orang, 'atasan', None), 0
        while atasan is not None and langkah < 10:
            if atasan.role in ('spv', 'kordiv') and atasan.is_active:
                hasil[atasan.pk] = atasan
            atasan, langkah = atasan.atasan, langkah + 1
    if not hasil and titipan.job.tahap_id:
        for u in CustomUser.anggota_divisi(titipan.job.tahap.divisi_id).filter(role__in=('spv', 'kordiv'), is_active=True):
            hasil[u.pk] = u
    return list(hasil.values())


def _jenis_foto(job):
    """'sesi' | 'edit' | None -- tahap pesanan foto StarFoto punya alur sendiri."""
    from .starfoto import _tahap_id_sesi, pengaturan, pesanan_dari_job
    if not job.tahap_id or not pesanan_dari_job(job):
        return None
    if job.tahap_id in _tahap_id_sesi():
        return 'sesi'
    return 'edit' if str(job.tahap_id) == str(pengaturan().get('tahap_edit_id')) else None


def _cek_bisa_diserahkan(job, progres_persen):
    if job.status_pekerjaan not in STATUS_AKTIF:
        raise ValidationError({'error': "Hanya SPK berstatus 'Antrean' atau 'Dikerjakan' yang bisa diserahkan."})
    jenis = _jenis_foto(job)
    if jenis == 'sesi':
        raise ValidationError({'error': 'Sesi foto tidak bisa diserahkan lewat papan kerja. Minta kasir mengubah petugas sesi.'})
    if jenis == 'edit' and progres_persen > 0:
        raise ValidationError({'error': 'SPK Edit Foto hanya bisa diserahkan utuh (progres 0%).'})


def batalkan_yang_basi():
    """Titipan yang SPK-nya sudah selesai/batal/gagal (mis. pesanan di-void) atau
    sudah pindah tangan otomatis dibatalkan."""
    from django.db.models import F, Q
    basi = SerahTerimaJob.objects.filter(status=SerahTerimaJob.Status.MENUNGGU).filter(
        ~Q(job__status_pekerjaan__in=STATUS_AKTIF) | Q(job__pic_staff__isnull=True) | ~Q(job__pic_staff=F('dari'))
    )
    SerahTerimaJob.objects.filter(pk__in=list(basi.values_list('pk', flat=True))).update(
        status=SerahTerimaJob.Status.DIBATALKAN, direspon_pada=timezone.now(),
    )


def _progres_valid(progres):
    try:
        progres = int(progres)
    except (TypeError, ValueError):
        raise ValidationError({'error': 'Progres harus berupa angka 0-100.'})
    if not (0 <= progres <= 100):
        raise ValidationError({'error': 'Progres harus antara 0 dan 100.'})
    return progres


@transaction.atomic
def ajukan(job, ke, user, *, catatan, progres_persen=0, qty_selesai=None):
    """A mengajukan titipan job ke B (rekan satu divisi). Job TETAP milik A
    (pic_staff tidak berubah) sampai B menekan Terima (K2)."""
    batalkan_yang_basi()
    progres_persen = _progres_valid(progres_persen)
    _cek_bisa_diserahkan(job, progres_persen)
    if job.pic_staff_id != user.pk:
        raise ValidationError({'error': 'Hanya pemegang SPK ini yang bisa menyerahkannya.'})
    if SerahTerimaJob.objects.filter(job=job, status=SerahTerimaJob.Status.MENUNGGU).exists():
        raise ValidationError({'error': 'SPK ini sudah punya titipan yang masih menunggu. Batalkan dulu sebelum menitipkan ulang.'})
    _operator_valid(job, ke, user)  # satu divisi (K1), bukan diri sendiri, harus staff
    if not str(catatan or '').strip():
        raise ValidationError({'error': 'Catatan serah terima wajib diisi.'})

    if progres_persen > 0 and job.status_pekerjaan != 'dikerjakan':
        raise ValidationError({'error': "Progres > 0 hanya untuk SPK yang sedang 'Dikerjakan'."})

    qty_decimal = None
    if qty_selesai not in (None, ''):
        try:
            qty_decimal = Decimal(str(qty_selesai))
        except (InvalidOperation, TypeError, ValueError):
            raise ValidationError({'error': 'Qty selesai harus berupa angka.'})
        if qty_decimal < 0:
            raise ValidationError({'error': 'Qty selesai tidak boleh negatif.'})

    if progres_persen >= 100:
        raise ValidationError({'error': 'Progres 100%: selesaikan SPK-nya, tidak perlu diserahkan.'})
    if progres_persen > 0 and _pakai_qty(job):
        if qty_decimal is None or not 0 < qty_decimal < _qty_saat_ini(job):
            raise ValidationError({'error': f'Isi qty yang sudah selesai (lebih dari 0, kurang dari {_qty_saat_ini(job)}).'})

    titipan = SerahTerimaJob.objects.create(
        job=job, dari=user, ke=ke, catatan=str(catatan).strip(),
        progres_persen=progres_persen, qty_selesai=qty_decimal,
    )
    _catat(titipan, user, 'SERAH_AJUKAN', 'Dititipkan:')
    _beri_tahu([ke], 'Titipan pekerjaan baru', f'{user.username} menitipkan {_nama_job(job)}')
    return titipan


def _pakai_qty(job):
    """Dibagi berdasarkan qty hanya bila insentifnya memang dari aturan per qty/m2."""
    from ..insentif_models import InsentifProduk
    return insentif_pekerjaan.bisa_dibagi_qty(job) and job.rincian_insentif.filter(
        aturan_produk__cara_hitung__in=[InsentifProduk.CARA_QTY, InsentifProduk.CARA_M2],
    ).exists()


def _bagi_baris(job, job_baru, baris_a, pembilang, penyebut, user):
    """Pecah tiap baris insentif: pengirim dapat pembilang/penyebut (dibulatkan ke
    bawah), sisanya milik penerima -- total tidak berubah. Baris ditandai manual
    supaya tidak dihitung ulang otomatis."""
    for baris in baris_a:
        porsi_a = int(baris.nominal * pembilang // penyebut)
        sisa = baris.nominal - porsi_a
        job_baru.rincian_insentif.create(
            jenis=baris.jenis, aturan_produk=baris.aturan_produk, nama=baris.nama,
            nominal=sisa, catatan=baris.catatan, dibuat_oleh=user,
        )
        baris.nominal = porsi_a
        baris.otomatis = False
        baris.save(update_fields=['nominal', 'otomatis', 'diubah_pada'])


def _tutup_porsi_pengirim(job, *, user):
    """Tutup job A sebagai bukti serah terima -- TIDAK lewat perform_update
    (lihat docstring modul): tidak memicu potong bahan/forward tahap/cek
    pesanan ready, karena itu baru relevan saat job_baru B benar2 selesai."""
    job.status_pekerjaan = 'selesai'
    job.diserahkan = True
    if not job.waktu_selesai:
        job.waktu_selesai = timezone.now()
    job.otp_code = ''
    job.otp_requested = False
    job.otp_sent = False
    job.save(update_fields=['status_pekerjaan', 'diserahkan', 'waktu_selesai', 'otp_code', 'otp_requested', 'otp_sent'])


@transaction.atomic
def terima(titipan, user):
    """B menekan Terima (K2) -- IsClockedIn dicek di view. Mengembalikan
    (titipan, job_pengirim_atau_None, job_baru_atau_None)."""
    titipan = SerahTerimaJob.objects.select_for_update(of=('self',)).get(pk=titipan.pk)
    if titipan.status != SerahTerimaJob.Status.MENUNGGU:
        raise ValidationError({'error': 'Titipan ini sudah tidak menunggu lagi.'})
    if titipan.ke_id != user.pk:
        raise ValidationError({'error': 'Titipan ini bukan untuk Anda.'})

    job = JobBoard.objects.select_for_update(of=('self',)).get(pk=titipan.job_id)
    if job.pic_staff_id != titipan.dari_id:
        raise ValidationError({'error': 'SPK ini sudah berpindah tangan, titipan tidak berlaku lagi.'})
    _cek_bisa_diserahkan(job, titipan.progres_persen)

    titipan.direspon_pada = timezone.now()

    if titipan.progres_persen <= 0:
        # Belum dikerjakan sama sekali -- job pindah UTUH ke B, tidak dipecah (§6).
        job.pic_staff = titipan.ke
        job.dipilih_tetap_pegang_pada = None
        job.save(update_fields=['pic_staff', 'dipilih_tetap_pegang_pada'])
        titipan.status = SerahTerimaJob.Status.DITERIMA
        titipan.save(update_fields=['status', 'direspon_pada'])
        _catat(titipan, user, 'SERAH_TERIMA', 'Diterima:')
        _beri_tahu([titipan.dari], 'Titipan diterima', f'{user.username} menerima {_nama_job(job)}')
        return titipan, None, None

    if job.status_pekerjaan != 'dikerjakan':
        raise ValidationError({'error': "SPK ini tidak lagi berstatus 'Dikerjakan', titipan tidak berlaku lagi."})

    if _pakai_qty(job):
        if titipan.qty_selesai is None:
            raise ValidationError({'error': 'Qty selesai belum diisi untuk SPK insentif per qty/m2.'})
        qty_sekarang = _qty_saat_ini(job)
        qty_sisa = qty_sekarang - titipan.qty_selesai
        if qty_sisa <= 0:
            raise ValidationError({'error': 'Qty selesai harus kurang dari qty SPK saat ini.'})
        # Baris di luar aturan per qty (mis. bonus manual) ikut porsi qty.
        lain = list(job.rincian_insentif.exclude(aturan_produk__cara_hitung__in=['qty', 'm2']))
        job, job_baru = bagi_ke_operator(job, titipan.ke, qty_sisa, titipan.dari)
        _bagi_baris(job, job_baru, lain, titipan.qty_selesai, qty_sekarang, user)
    else:
        baris_a = list(job.rincian_insentif.all())
        job_baru = JobBoard.objects.create(
            order_item=job.order_item, pos_sale_item=job.pos_sale_item, tahap=job.tahap,
            pic_staff=titipan.ke, status_pekerjaan='antrean', qty_dikerjakan=job.qty_dikerjakan,
            deadline=job.deadline, deadline_jam=job.deadline_jam,
        )
        # SPK baru otomatis mendapat insentif penuh lagi -- buang, lalu isi
        # dengan sisa porsi dari SPK asal (total tetap).
        job_baru.rincian_insentif.all().delete()
        _bagi_baris(job, job_baru, baris_a, titipan.progres_persen, 100, user)
    insentif_pekerjaan.sinkron_total(job)
    insentif_pekerjaan.sinkron_total(job_baru)

    _tutup_porsi_pengirim(job, user=titipan.dari)
    titipan.job_baru = job_baru
    titipan.status = SerahTerimaJob.Status.DITERIMA
    titipan.save(update_fields=['status', 'direspon_pada', 'job_baru'])
    _catat(titipan, user, 'SERAH_TERIMA', 'Diterima:')
    _beri_tahu([titipan.dari], 'Titipan diterima', f'{user.username} menerima {_nama_job(job)}')
    return titipan, job, job_baru


@transaction.atomic
def tolak(titipan, user, *, alasan):
    if titipan.status != SerahTerimaJob.Status.MENUNGGU:
        raise ValidationError({'error': 'Titipan ini sudah tidak menunggu lagi.'})
    if titipan.ke_id != user.pk:
        raise ValidationError({'error': 'Titipan ini bukan untuk Anda.'})
    titipan.status = SerahTerimaJob.Status.DITOLAK
    titipan.alasan_tolak = str(alasan or '').strip()
    titipan.direspon_pada = timezone.now()
    titipan.save(update_fields=['status', 'alasan_tolak', 'direspon_pada'])
    _catat(titipan, user, 'SERAH_TOLAK', f'Ditolak ({titipan.alasan_tolak or "tanpa alasan"}):')
    _beri_tahu(
        [titipan.dari, *atasan_terkait(titipan)], 'Titipan ditolak',
        f'{user.username} menolak {_nama_job(titipan.job)}: {titipan.alasan_tolak or "tanpa alasan"}',
    )
    return titipan


@transaction.atomic
def batalkan(titipan, user):
    if titipan.status != SerahTerimaJob.Status.MENUNGGU:
        raise ValidationError({'error': 'Titipan ini sudah tidak menunggu lagi.'})
    if titipan.dari_id != user.pk:
        raise ValidationError({'error': 'Hanya yang menitipkan yang bisa membatalkan.'})
    titipan.status = SerahTerimaJob.Status.DIBATALKAN
    titipan.direspon_pada = timezone.now()
    titipan.save(update_fields=['status', 'direspon_pada'])
    return titipan


@transaction.atomic
def alihkan(job, ke, user, *, alasan, progres_persen=0, qty_selesai=None):
    """SPV/Kordiv mengalihkan job yang SUDAH dipegang staff ke staff lain
    satu divisi (A tidak sempat menyerahkan sendiri -- sakit/lupa). Beda
    dengan assign-staff (cuma untuk job yang BELUM dipegang siapa pun)."""
    if not str(alasan or '').strip():
        raise ValidationError({'error': 'Alasan pengalihan wajib diisi.'})
    if not job.pic_staff_id:
        raise ValidationError({'error': "Job ini belum dipegang siapa pun, gunakan 'Tugaskan Staff' biasa."})
    pengirim = job.pic_staff
    _operator_valid(job, ke, pengirim)

    batalkan_yang_basi()
    for lama in SerahTerimaJob.objects.filter(job=job, status=SerahTerimaJob.Status.MENUNGGU):
        batalkan(lama, lama.dari)
    titipan = ajukan(
        job, ke, pengirim, catatan=f'Dialihkan oleh {user.username}: {alasan.strip()}',
        progres_persen=progres_persen, qty_selesai=qty_selesai,
    )
    return terima(titipan, ke)[0]


def info_serah(job):
    """Data formulir Serahkan/Alihkan."""
    return {
        'qty': str(_qty_saat_ini(job)),
        'insentif': job.insentif,
        'pakai_qty': _pakai_qty(job),
        'boleh_progres': job.status_pekerjaan == 'dikerjakan' and _jenis_foto(job) is None,
        'rekan': [
            {'id': u.id, 'username': u.username}
            for u in CustomUser.anggota_divisi(job.tahap.divisi_id if job.tahap_id else None)
            .filter(role='staff', is_active=True).exclude(pk=job.pic_staff_id).order_by('username')
        ],
    }


def untuk_tim(user):
    """SPV/Kordiv/manajemen: titipan yang perlu tindakan dan SPK yang sedang dipegang tim."""
    batalkan_yang_basi()
    from django.db.models import Exists, F, OuterRef, Q
    dipegang = JobBoard.objects.filter(status_pekerjaan__in=STATUS_AKTIF, pic_staff__role='staff')
    titipan = SerahTerimaJob.objects.filter(
        Q(status=SerahTerimaJob.Status.MENUNGGU)
        | Q(status=SerahTerimaJob.Status.DITOLAK, job__status_pekerjaan__in=STATUS_AKTIF, job__pic_staff=F('dari')),
    )
    # Penolakan lama tidak relevan lagi bila SPK itu sudah punya titipan yang lebih baru.
    lebih_baru = SerahTerimaJob.objects.filter(job=OuterRef('job'), pk__gt=OuterRef('pk'))
    titipan = titipan.exclude(Q(status=SerahTerimaJob.Status.DITOLAK) & Exists(lebih_baru))
    if user.role in ('spv', 'kordiv'):
        tim = get_subordinate_user_ids(user)
        dipegang = dipegang.filter(pic_staff_id__in=tim, tahap__divisi_id__in=get_subordinate_divisi_ids(user))
        titipan = titipan.filter(job__tahap__divisi_id__in=get_subordinate_divisi_ids(user))
    return (
        titipan.select_related('job', 'job__tahap', 'dari', 'ke'),
        dipegang.select_related('tahap', 'pic_staff').order_by('pic_staff__username', 'deadline', 'pk')[:200],
    )


def _acuan_batas(titipan):
    """K4: hitungan mulai dari jam masuk penerima (atau waktu titipan bila penerima
    sudah masuk lebih dulu); penerima tidak masuk hari itu -> batas absen hari itu."""
    from hr.models import Absensi, DailyAttendanceSession
    tanggal = timezone.localtime(titipan.dibuat_pada).date()
    jam_masuk = (
        Absensi.objects.filter(staff_id=titipan.ke_id, tanggal=tanggal, jam_masuk__isnull=False)
        .exclude(status='alpha').order_by('jam_masuk').values_list('jam_masuk', flat=True).first()
    )
    if jam_masuk:
        return max(jam_masuk, titipan.dibuat_pada)
    sesi = DailyAttendanceSession.objects.filter(tanggal=tanggal).first()
    return max(sesi.batas_maksimal, titipan.dibuat_pada) if sesi else None


def beritahu_lewat_batas():
    """Dipanggil saat aplikasi memuat daftar titipan (tidak ada penjadwal di server):
    SPV/Kordiv diberi tahu SEKALI per titipan yang lewat batas."""
    for titipan in titipan_lewat_batas(_acuan_batas):
        if titipan.spv_diberi_tahu_pada:
            continue
        diklaim = SerahTerimaJob.objects.filter(pk=titipan.pk, spv_diberi_tahu_pada__isnull=True).update(
            spv_diberi_tahu_pada=timezone.now(),
        )
        if diklaim:
            _beri_tahu(
                atasan_terkait(titipan), 'Titipan belum direspons',
                f'{titipan.ke.username if titipan.ke else "-"} belum merespons {_nama_job(titipan.job)}',
            )


def titipan_menunggu_untuk(user):
    return SerahTerimaJob.objects.filter(ke=user, status=SerahTerimaJob.Status.MENUNGGU).select_related(
        'job', 'job__tahap', 'dari',
    )


def job_dipegang_belum_dipilih(user):
    """Job yang masih dipegang `user` (antrean/dikerjakan), belum punya
    titipan menunggu, dan belum dipilih 'Tetap Pegang' HARI INI -- dipakai
    gate wajib-pilih saat Selesai Kerja (K5)."""
    from .starfoto import _tahap_id_sesi
    hari_ini = timezone.localdate()
    return JobBoard.objects.exclude(tahap_id__in=_tahap_id_sesi()).filter(
        pic_staff=user, status_pekerjaan__in=('antrean', 'dikerjakan'),
    ).exclude(
        serah_terima__status=SerahTerimaJob.Status.MENUNGGU,
    ).exclude(dipilih_tetap_pegang_pada__date=hari_ini)


@transaction.atomic
def tetap_pegang(job, user, *, alasan=None):
    """K5: staff memilih tetap memegang job ini (lanjut shift berikutnya)
    alih-alih menyerahkan. Dicatat per-hari -- besok harus memilih lagi
    kalau job masih dipegang (terlihat SPV bila berulang tanpa progres)."""
    if job.pic_staff_id != user.pk:
        raise ValidationError({'error': 'Hanya pemegang SPK ini yang bisa memilih tetap pegang.'})
    job.dipilih_tetap_pegang_pada = timezone.now()
    job.save(update_fields=['dipilih_tetap_pegang_pada'])
    if job.order_item_id:
        OrderActivityLog.objects.create(
            order=job.order_item.order, user=user, tindakan='SERAH_TETAP_PEGANG',
            keterangan=f"'{user.username}' tetap memegang {_nama_job(job)}. {str(alasan or '').strip()}".strip(),
        )
    return job


def titipan_lewat_batas(sejak):
    """Titipan `menunggu` yang sudah lewat BATAS_NOTIFIKASI_SPV_JAM jam sejak
    `sejak(titipan)` mengembalikan waktu acuan (jam masuk B hari ini, atau
    waktu titipan dibuat kalau B sudah mulai kerja lebih dulu -- K4)."""
    from datetime import timedelta
    batas = timezone.now() - timedelta(hours=BATAS_NOTIFIKASI_SPV_JAM)
    hasil = []
    for titipan in SerahTerimaJob.objects.filter(status=SerahTerimaJob.Status.MENUNGGU).select_related('job', 'ke', 'dari'):
        acuan = sejak(titipan)
        if acuan and acuan <= batas:
            hasil.append(titipan)
    return hasil
