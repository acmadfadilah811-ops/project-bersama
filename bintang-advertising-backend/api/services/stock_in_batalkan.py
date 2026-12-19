"""Pembatalan Stok Masuk manual yang sudah posting (status `selesai`).

Sebelumnya tidak ada jalur membatalkan Stok Masuk setelah posting --
`destroy`/`cancel` di StockInDocumentViewSet cuma berlaku untuk dokumen
`draft`. Dibuat 2026-12-19 atas permintaan user (kolom "Pengembalian" di
Pergerakan Stok perlu menampilkan pembatalan input). Desain disetujui manager
sebelum koding (F1 Aturan Engineering): dibatasi sengaja -- lihat validasi di
bawah -- supaya pembalikan qty & harga rata-rata (HPP) akurat 100%, bukan
perkiraan.
"""
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from ..product_models import Product, ProductStockMovement, ProductVariant, StockLayer

ZERO = Decimal('0')


def batalkan_stock_in_document(document, actor):
    """Batalkan dokumen Stok Masuk manual yang sudah `selesai`.

    Mengembalikan qty_stok & harga rata-rata produk/varian ke kondisi sebelum
    posting, menghapus lapisan FIFO yang dibuat dokumen ini (harus masih utuh,
    belum terpakai), mencatat movement baru tipe 'pengembalian', dan membalik
    jurnal 'Stok Masuk' lewat jurnal pembalik (M7 -- jurnal `posted` tidak
    pernah diedit/dihapus).

    Hanya mengizinkan kalau mutasi dokumen ini adalah mutasi TERAKHIR untuk
    tiap produk/varian yang terlibat: harga rata-rata berjalan (`owner.harga_beli`)
    tidak disimpan historisnya per-mutasi, cuma nilai terkini -- kalau sudah
    ada mutasi lain sesudahnya, pembalikan yang akurat tidak mungkin dihitung
    ulang tanpa menebak.
    """
    if document.status != 'selesai':
        raise ValidationError('Hanya dokumen berstatus Selesai yang bisa dibatalkan.')
    if document.purchase_id:
        raise ValidationError('Stok Masuk dari Pembelian dibatalkan lewat Retur Pembelian, bukan di sini.')

    movements = list(document.movements.select_related('product', 'variant').order_by('id'))
    if not movements:
        raise ValidationError('Dokumen ini tidak punya mutasi stok untuk dibatalkan.')

    with transaction.atomic():
        for mv in movements:
            owner_model = ProductVariant if mv.variant_id else Product
            owner = owner_model.objects.select_for_update().get(pk=mv.variant_id or mv.product_id)

            if ProductStockMovement.objects.filter(
                product_id=mv.product_id, variant_id=mv.variant_id, id__gt=mv.id,
            ).exists():
                raise ValidationError(
                    f"'{owner}' sudah punya transaksi stok lain setelah Stok Masuk ini -- "
                    "tidak bisa dibatalkan supaya harga rata-rata tidak rusak."
                )
            if owner.qty_stok != mv.stok_akhir:
                raise ValidationError(
                    f"Qty stok '{owner}' saat ini tidak cocok dengan catatan mutasi ini -- dibatalkan demi keamanan data."
                )

            layers = list(StockLayer.objects.select_for_update().filter(
                product_id=mv.product_id, variant_id=mv.variant_id,
                sumber_tipe='stock_in', sumber_nomor=document.nomor,
            ))
            if any(layer.sisa_qty != layer.qty_masuk for layer in layers):
                raise ValidationError(
                    f"Sebagian stok '{owner}' dari dokumen ini sudah terpakai -- tidak bisa dibatalkan."
                )

            stok_awal = mv.stok_awal
            qty = mv.qty
            if stok_awal <= 0:
                harga_beli_sebelum = ZERO
            elif not mv.harga_beli:
                # Posting tidak menyentuh harga rata-rata saat harga_beli kosong/0.
                harga_beli_sebelum = owner.harga_beli
            else:
                total_sebelum = owner.harga_beli * mv.stok_akhir - qty * mv.harga_beli
                harga_beli_sebelum = (total_sebelum / stok_awal).quantize(Decimal('0.01'))

            owner.qty_stok = stok_awal
            owner.harga_beli = harga_beli_sebelum
            owner.save(update_fields=['qty_stok', 'harga_beli'])

            for layer in layers:
                layer.delete()

            ProductStockMovement.objects.create(
                product_id=mv.product_id, variant_id=mv.variant_id, user=actor,
                tipe='pengembalian', qty=qty, stok_awal=mv.stok_akhir, stok_akhir=stok_awal,
                catatan=f'Pembatalan Stok Masuk {document.nomor}',
                tanggal=timezone.localdate(), stock_in_document=document,
            )

        document.status = 'batal'
        document.save(update_fields=['status'])

        _balikkan_jurnal_stock_in(document, actor)

    return document


def _balikkan_jurnal_stock_in(document, actor):
    from accounting.models import JournalAuditLog, JournalEntry
    from accounting.services.journal import create_journal_entry

    original = JournalEntry.objects.filter(
        source_type=JournalEntry.SourceType.STOCK_IN, source_id=document.id,
        status=JournalEntry.Status.POSTED,
    ).prefetch_related('lines').first()
    if not original:
        return None

    existing = JournalEntry.objects.filter(reversed_entry=original, status=JournalEntry.Status.POSTED).first()
    if existing:
        return existing

    lines = [
        {
            'account': line.account, 'debit': line.kredit, 'kredit': line.debit,
            'description': f'Pembalikan {original.entry_number}: {line.description}',
            'external_document_no': line.external_document_no,
        }
        for line in original.lines.all()
    ]
    reversal = create_journal_entry(
        date=timezone.localdate(), lines=lines,
        description=f'Pembalikan Stok Masuk {document.nomor} ({original.entry_number})',
        source_type=JournalEntry.SourceType.STOCK_IN, source_id=None,
        created_by=actor, status=JournalEntry.Status.POSTED,
    )
    reversal.reversed_entry = original
    reversal.save(update_fields=['reversed_entry'])
    JournalAuditLog.objects.create(
        journal_entry=reversal, action=JournalAuditLog.Action.REVERSED, actor=actor,
        note=f'Pembalikan jurnal Stok Masuk {document.nomor} (dokumen dibatalkan)',
    )
    return reversal
