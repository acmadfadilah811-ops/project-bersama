import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { RefreshCw } from 'lucide-react';
import { todayISO } from '../../../utils/date';
import { muatRiwayatGabungan } from '../services/riwayatGabungan';
import { formatOrderReference } from '../components/orderReference';

const rp = (n) => `Rp ${Number(n || 0).toLocaleString('id-ID')}`;

const BADGE_SUMBER = {
  pos: 'bg-blue-50 text-blue-600 border-blue-100',
  order: 'bg-violet-50 text-violet-600 border-violet-100',
};

const BADGE_STATUS = {
  VOID: 'bg-rose-50 text-rose-600 border-rose-100',
  PAID: 'bg-emerald-50 text-emerald-600 border-emerald-100',
  SELESAI: 'bg-emerald-50 text-emerald-600 border-emerald-100',
  HOLD: 'bg-amber-50 text-amber-600 border-amber-100',
};

const TAB_UNTUK_STATUS = (statusGlobal) => {
  if (statusGlobal === 'batal') return 'dibatalkan';
  if (statusGlobal === 'selesai') return 'selesai';
  return 'butuh-diproses';
};

/**
 * "Transaksi & Pembayaran" > Transaksi POS -- tampilan read-only khusus
 * SPV/Admin Finance yang MENGGABUNGKAN transaksi Kasir (POS) dan Pesanan
 * (Order) dalam satu daftar (2026-12-19, permintaan user: "Penjualan" di
 * Transaksi & Pembayaran sebelumnya hanya baca Order, transaksi POS tidak
 * pernah muncul di sana). Data gabungan dipakai ulang dari
 * services/riwayatGabungan.js (sumber yang sama dipakai Riwayat Transaksi
 * kasir) -- halaman ini sengaja TANPA aksi void/retur/SPK/cetak resi, itu
 * tetap domain Kasir; di sini hanya untuk melihat & melompat ke detail
 * Pesanan saat perlu diproses lebih lanjut.
 */
export default function TransaksiPenjualanPos() {
  const navigate = useNavigate();
  const [dateFrom, setDateFrom] = useState(todayISO());
  const [dateTo, setDateTo] = useState(todayISO());
  const [cariSemua, setCariSemua] = useState(false);
  const [search, setSearch] = useState('');
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const muat = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      setRows(await muatRiwayatGabungan({ dateFrom, dateTo, cariSemua }));
    } catch (err) {
      setError(err.response?.data?.error || 'Gagal memuat transaksi.');
    } finally {
      setLoading(false);
    }
  }, [dateFrom, dateTo, cariSemua]);

  useEffect(() => { muat(); }, [muat]);

  const filteredRows = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return rows;
    return rows.filter((r) => {
      const ref = r.tipe === 'pos' ? r.nomor : formatOrderReference(r.raw || { id: r.id }, r.status_global);
      return (
        String(ref).toLowerCase().includes(q) ||
        (r.pelanggan_name || '').toLowerCase().includes(q) ||
        (r.kasir_name || '').toLowerCase().includes(q)
      );
    });
  }, [rows, search]);

  const totalTransaksi = filteredRows.length;
  const totalNilai = filteredRows.reduce((acc, r) => acc + Number(r.total || 0), 0);

  const bukaDetailOrder = (row) => {
    navigate('/transaksi/penjualan', { state: { tab: TAB_UNTUK_STATUS(row.status_global), openOrderId: Number(row.id) } });
  };

  return (
    <div className="p-6 space-y-5 text-slate-700">
      <div>
        <h1 className="text-lg font-bold text-slate-900">Transaksi POS</h1>
        <p className="text-xs text-slate-500 mt-1">
          Gabungan transaksi Kasir (POS) dan Pesanan (Order) dalam satu daftar, dibaca saja.
          Aksi (bayar/void/retur) tetap dilakukan dari menu Penjualan atau Kasir.
        </p>
      </div>

      <div className="flex flex-wrap items-end gap-3 bg-white border border-slate-200 rounded-xl p-4">
        <label className="text-[11px] font-semibold text-slate-500">
          Dari
          <input
            type="date" value={dateFrom} max={dateTo} disabled={cariSemua}
            onChange={(e) => setDateFrom(e.target.value)}
            className="block mt-1 border border-slate-200 rounded-lg px-3 py-2 text-xs text-slate-700 disabled:bg-slate-50 disabled:text-slate-400"
          />
        </label>
        <label className="text-[11px] font-semibold text-slate-500">
          Sampai
          <input
            type="date" value={dateTo} min={dateFrom} disabled={cariSemua}
            onChange={(e) => setDateTo(e.target.value)}
            className="block mt-1 border border-slate-200 rounded-lg px-3 py-2 text-xs text-slate-700 disabled:bg-slate-50 disabled:text-slate-400"
          />
        </label>
        <label className="flex items-center gap-1.5 text-[11px] font-semibold text-slate-500 pb-2 cursor-pointer select-none">
          <input type="checkbox" checked={cariSemua} onChange={(e) => setCariSemua(e.target.checked)} />
          Semua tanggal
        </label>
        <label className="text-[11px] font-semibold text-slate-500">
          Cari
          <input
            type="text" value={search} onChange={(e) => setSearch(e.target.value)}
            placeholder="No. transaksi / pelanggan / kasir"
            className="block mt-1 border border-slate-200 rounded-lg px-3 py-2 text-xs text-slate-700 w-56"
          />
        </label>
        <button
          type="button" onClick={muat}
          className="inline-flex items-center gap-1.5 border border-slate-200 rounded-lg px-3 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50 cursor-pointer"
        >
          <RefreshCw size={13} /> Muat ulang
        </button>
        <div className="ml-auto text-right text-[11px] text-slate-500">
          <div>{totalTransaksi} transaksi</div>
          <div>Total nilai <b className="text-slate-800">{rp(totalNilai)}</b></div>
        </div>
      </div>

      {error && <div className="text-xs text-rose-600 bg-rose-50 border border-rose-100 rounded-lg px-4 py-3">{error}</div>}

      <div className="bg-white border border-slate-200 rounded-xl overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-500">
            <tr>
              {['Sumber', 'No. Transaksi', 'Tanggal', 'Pelanggan', 'Kasir/Dilayani', 'Metode Bayar', 'Total', 'Sisa Tagihan', 'Status'].map((h) => (
                <th key={h} className="px-4 py-3 font-bold whitespace-nowrap">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {loading && <tr><td colSpan={9} className="px-4 py-8 text-center text-slate-400">Memuat...</td></tr>}
            {!loading && filteredRows.length === 0 && (
              <tr><td colSpan={9} className="px-4 py-8 text-center text-slate-400">Tidak ada transaksi pada rentang ini.</td></tr>
            )}
            {!loading && filteredRows.map((r) => (
              <tr key={`${r.tipe}-${r.id}`} className="border-t border-slate-100 hover:bg-slate-50/60">
                <td className="px-4 py-3">
                  <span className={`px-2 py-0.5 text-[10px] font-bold rounded-full border ${BADGE_SUMBER[r.tipe]}`}>
                    {r.tipe === 'pos' ? 'POS' : 'Pesanan'}
                  </span>
                </td>
                <td className="px-4 py-3 font-mono font-bold">
                  {r.tipe === 'order' ? (
                    <button
                      type="button" onClick={() => bukaDetailOrder(r)}
                      className="text-blue-600 hover:text-blue-800 hover:underline cursor-pointer"
                    >
                      {formatOrderReference(r.raw || { id: r.id }, r.status_global)}
                    </button>
                  ) : (
                    <span className="text-slate-700">{r.nomor}</span>
                  )}
                </td>
                <td className="px-4 py-3 whitespace-nowrap">{r.date_str}</td>
                <td className="px-4 py-3 font-semibold text-slate-800">{r.pelanggan_name || '-'}</td>
                <td className="px-4 py-3">{r.kasir_name || '-'}</td>
                <td className="px-4 py-3">{r.metode_bayar || '-'}</td>
                <td className="px-4 py-3 font-bold">{rp(r.total)}</td>
                <td className={`px-4 py-3 font-bold ${r.sisa_tagihan > 0 ? 'text-rose-600' : 'text-slate-400'}`}>{rp(r.sisa_tagihan)}</td>
                <td className="px-4 py-3 whitespace-nowrap">
                  <span className={`px-2 py-0.5 text-[10px] font-bold rounded-full border ${BADGE_STATUS[r.status] || 'bg-slate-50 text-slate-500 border-slate-100'}`}>
                    {r.status}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
