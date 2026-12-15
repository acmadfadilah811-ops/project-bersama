import { useMemo } from 'react';
import { useNavigate } from 'react-router-dom';

/**
 * Tampilan laporan "Pembayaran yang belum lunas" bergaya Payment Report
 * Olsera: tiap pelanggan satu blok -- kotak Ringkasan (Total Penjualan,
 * Uang Muka, Sisa) lalu tabel pesanannya. Nomor pesanan bisa diklik untuk
 * membuka nota di Penjualan.
 *
 * Dipakai LaporanProduk lewat opsi `tampilan: 'kelompok'` di
 * reportListPembayaran.js. Menerima baris mentah dari
 * GET /api/reports/pembayaran-belum-lunas/ (angka asli, bukan yang sudah
 * diformat).
 */
const BULAN = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des'];

const idr = (v) => `IDR ${Number(v || 0).toLocaleString('id-ID')}`;

function tanggalPendek(iso) {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || '');
  return m ? `${m[3]}-${BULAN[Number(m[2]) - 1]}-${m[1]}` : '-';
}

function tanggalJam(iso) {
  const jam = /[ T](\d{2}:\d{2})/.exec(iso || '');
  return jam ? `${tanggalPendek(iso)} ${jam[1]}` : tanggalPendek(iso);
}

function kelompokkan(rows) {
  const peta = new Map();
  (rows || []).forEach((r) => {
    const kunci = `${r.pelanggan || ''}|${r.id_pelanggan || ''}`;
    if (!peta.has(kunci)) peta.set(kunci, { nama: r.pelanggan || '(Tanpa nama)', baris: [] });
    peta.get(kunci).baris.push(r);
  });
  return [...peta.values()]
    .map((g) => ({
      ...g,
      baris: [...g.baris].sort((a, b) => String(a.waktu || a.tanggal).localeCompare(String(b.waktu || b.tanggal))),
      total: g.baris.reduce((s, r) => s + Number(r.total_penjualan || 0), 0),
      uangMuka: g.baris.reduce((s, r) => s + Number(r.telah_dibayar || 0), 0),
      sisa: g.baris.reduce((s, r) => s + Number(r.sisa || 0), 0),
    }))
    .sort((a, b) => a.nama.localeCompare(b.nama, 'id'));
}

const TH = 'text-left font-bold text-slate-900 px-3 py-2.5 border border-slate-200 bg-white';
const TD = 'px-3 py-2.5 border border-slate-200 text-slate-700';

export default function LaporanKelompok({ rows, loading }) {
  const navigate = useNavigate();
  const kelompok = useMemo(() => kelompokkan(rows), [rows]);

  const bukaNota = (idPesanan) => {
    navigate('/transaksi/penjualan', { state: { tab: 'butuh-diproses', openOrderId: Number(idPesanan) } });
  };

  if (!kelompok.length) {
    return (
      <p className="text-[13px] text-slate-400 px-1 py-6 text-center">
        {loading ? 'Memuat data laporan…' : 'Tidak ada pembayaran yang belum lunas.'}
      </p>
    );
  }

  return (
    <div className="text-[12px]">
      {kelompok.map((g) => (
        <section key={g.nama} className="pt-6 pb-8 border-b border-slate-200 first:pt-1 last:border-b-0">
          <h3 className="text-[12px] text-slate-700 uppercase mb-3">{g.nama}</h3>

          <div className="border border-slate-200 rounded-lg bg-slate-100/70 p-3 mb-5">
            <p className="text-slate-600 mb-2.5">Ringkasan</p>
            <table className="w-full border-collapse bg-white">
              <thead>
                <tr>
                  <th className={TH}>Total Penjualan</th>
                  <th className={TH}>Uang Muka</th>
                  <th className={TH}>Sisa</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td className={TD}>{idr(g.total)}</td>
                  <td className={TD}>{idr(g.uangMuka)}</td>
                  <td className={TD}>{idr(g.sisa)}</td>
                </tr>
              </tbody>
            </table>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full border-collapse">
              <thead>
                <tr>
                  <th className={TH}>No. Pesanan</th>
                  <th className={TH}>Tanggal Jual</th>
                  <th className={TH}>Jatuh Tempo</th>
                  <th className={TH}>Nama</th>
                  <th className={TH}>Total Penjualan</th>
                  <th className={TH}>Uang Muka</th>
                  <th className={TH}>Sisa</th>
                </tr>
              </thead>
              <tbody>
                {g.baris.map((r) => (
                  <tr key={r.no_pesanan}>
                    <td className={TD}>
                      <button
                        type="button"
                        onClick={() => bukaNota(r.no_pesanan)}
                        title="Buka nota"
                        className="text-blue-600 hover:underline cursor-pointer"
                      >
                        {r.no_pesanan}
                      </button>
                    </td>
                    <td className={TD}>{tanggalJam(r.waktu || r.tanggal)}</td>
                    <td className={TD}>{tanggalPendek(r.jatuh_tempo)}</td>
                    <td className={TD}>{r.pelanggan}</td>
                    <td className={TD}>{idr(r.total_penjualan)}</td>
                    <td className={TD}>{idr(r.telah_dibayar)}</td>
                    <td className={TD}>{idr(r.sisa)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ))}
    </div>
  );
}
