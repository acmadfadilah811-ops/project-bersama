import { useEffect, useState } from 'react';
import { X } from 'lucide-react';
import apiClient from '../../../api/apiClient';

/**
 * Rincian order/transaksi yang diminta di-void, dibuka dari Antrean Void
 * Request (VoidRequestQueue.jsx) supaya SPV Finance bisa memeriksa isi nota
 * sebelum menyetujui atau menolak. Hanya baca.
 *
 * Pesanan -> GET /orders/{id}/, POS -> GET /pos/sales/{id}/ (keduanya sudah
 * boleh dibaca spv_finance di backend).
 */
const rupiah = (v) => `Rp ${Number(v || 0).toLocaleString('id-ID')}`;
const angka = (v) => Number(v || 0).toLocaleString('id-ID', { maximumFractionDigits: 2 });
const waktu = (iso) => (iso ? new Date(iso).toLocaleString('id-ID', { dateStyle: 'medium', timeStyle: 'short' }) : '-');

function barisOrder(order) {
  const items = (order.items || []).map((it) => {
    const nama = it.paket_nama || it.product_nama || it.jenis_produk || '-';
    const rincian = [
      it.variant_nama,
      it.bahan,
      Number(it.panjang) && Number(it.lebar) ? `${angka(it.panjang)} × ${angka(it.lebar)} m` : null,
    ].filter(Boolean).join(' · ');
    return {
      id: it.id, nama, rincian, catatan: it.keterangan_detail,
      qty: Number(it.qty), harga: Number(it.harga_jual), subtotal: Number(it.harga_jual) * Number(it.qty),
    };
  });
  return {
    judul: order.nama,
    info: [
      ['Waktu', waktu(order.waktu)],
      ['Status', order.status_global || '-'],
      ['Nomor WA', order.nomor_wa || '-'],
      ['Sumber', order.sumber || '-'],
    ],
    items,
    ringkasan: [
      ['Total', rupiah(order.total_harga)],
      ['DP / dibayar', rupiah(order.dp_dibayar)],
      ['Sisa tagihan', rupiah(order.sisa_tagihan)],
    ],
  };
}

function barisPos(sale) {
  const items = (sale.items || []).map((it) => ({
    id: it.id, nama: it.nama_snapshot, rincian: it.uom_kode || '', catatan: it.catatan,
    qty: Number(it.qty), harga: Number(it.harga_snapshot), subtotal: Number(it.subtotal),
  }));
  return {
    judul: sale.nomor,
    info: [
      ['Waktu', waktu(sale.created_at)],
      ['Status', sale.status || '-'],
      ['Kasir', sale.kasir_name || '-'],
      ['Pelanggan', sale.pelanggan_name || '-'],
      ['Metode bayar', sale.metode_bayar || '-'],
    ],
    items,
    ringkasan: [
      ['Subtotal', rupiah(sale.subtotal)],
      ['Diskon', rupiah(sale.diskon)],
      ['Total', rupiah(sale.total)],
      ['Dibayar', rupiah(sale.dibayar)],
    ],
  };
}

export default function RincianVoidModal({ req, onClose }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let batal = false;
    const url = req._tipe === 'order' ? `/orders/${req.order}/` : `/pos/sales/${req.sale}/`;
    apiClient.get(url)
      .then((res) => { if (!batal) setData(req._tipe === 'order' ? barisOrder(res.data) : barisPos(res.data)); })
      .catch(() => { if (!batal) setError('Rincian tidak bisa dimuat. Coba lagi atau minta kasir memeriksanya.'); });
    return () => { batal = true; };
  }, [req]);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/50" onClick={onClose}>
      <div
        className="bg-white rounded-xl shadow-xl w-full max-w-lg max-h-[85vh] flex flex-col"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="px-4 py-3 border-b border-slate-100 flex items-center justify-between">
          <div>
            <p className="text-[10px] uppercase font-bold text-slate-400">
              Rincian {req._tipe === 'order' ? 'Pesanan' : 'Transaksi POS'}
            </p>
            <h3 className="text-sm font-bold text-slate-900 font-mono">{data?.judul || (req._tipe === 'order' ? req.order_nama : req.sale_nomor)}</h3>
          </div>
          <button onClick={onClose} aria-label="Tutup" className="p-1 rounded hover:bg-slate-100">
            <X size={16} />
          </button>
        </div>

        <div className="p-4 overflow-y-auto space-y-3 text-xs">
          <div className="bg-amber-50 border border-amber-100 rounded p-2 text-amber-900">
            <strong>Alasan void ({req.diminta_oleh_nama || '-'}):</strong> {req.alasan}
          </div>
          {error && <p className="text-red-600">{error}</p>}
          {!data && !error && <p className="text-slate-400">Memuat rincian...</p>}
          {data && (
            <>
              <dl className="grid grid-cols-2 gap-x-4 gap-y-1">
                {data.info.map(([k, v]) => (
                  <div key={k} className="flex justify-between gap-2 border-b border-slate-50 py-0.5">
                    <dt className="text-slate-500">{k}</dt>
                    <dd className="font-medium text-slate-800 text-right">{v}</dd>
                  </div>
                ))}
              </dl>
              <table className="w-full">
                <thead>
                  <tr className="text-left text-[10px] uppercase text-slate-400 border-b border-slate-100">
                    <th className="py-1">Item</th>
                    <th className="py-1 text-right">Qty</th>
                    <th className="py-1 text-right">Harga</th>
                    <th className="py-1 text-right">Subtotal</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((it) => (
                    <tr key={it.id} className="border-b border-slate-50 align-top">
                      <td className="py-1.5 pr-2">
                        <div className="font-medium text-slate-800">{it.nama}</div>
                        {it.rincian && <div className="text-[10px] text-slate-500">{it.rincian}</div>}
                        {it.catatan && <div className="text-[10px] text-slate-400 italic">{it.catatan}</div>}
                      </td>
                      <td className="py-1.5 text-right">{angka(it.qty)}</td>
                      <td className="py-1.5 text-right">{rupiah(it.harga)}</td>
                      <td className="py-1.5 text-right font-medium">{rupiah(it.subtotal)}</td>
                    </tr>
                  ))}
                  {data.items.length === 0 && (
                    <tr><td colSpan={4} className="py-3 text-center text-slate-400">Tidak ada item.</td></tr>
                  )}
                </tbody>
              </table>
              <dl className="space-y-0.5">
                {data.ringkasan.map(([k, v]) => (
                  <div key={k} className="flex justify-between">
                    <dt className="text-slate-500">{k}</dt>
                    <dd className="font-bold text-slate-900">{v}</dd>
                  </div>
                ))}
              </dl>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
