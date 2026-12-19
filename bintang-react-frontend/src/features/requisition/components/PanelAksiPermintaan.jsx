import { useState } from 'react';

// Panel kecil untuk aksi yang butuh masukan: setujui/siapkan (atur qty per bahan)
// dan tolak (alasan wajib). Aksi tanpa masukan (terima, batalkan) tidak lewat sini.

const JUDUL_SETUJUI_PER_TAHAP = {
  diajukan: 'Setujui permintaan (Supervisor)',
  disetujui_spv: 'Teruskan ke Owner (SPV Finance)',
  disetujui_finance: 'Setujui final (Owner)',
};

const kunciQty = { setujui: 'qty_disetujui', siapkan: 'qty_disiapkan' };
const batasQty = { setujui: 'qty_diminta', siapkan: 'qty_disetujui' };

export default function PanelAksiPermintaan({ permintaan, aksi, sibuk, onKonfirmasi, onBatal }) {
  // Qty hanya diatur di tahap Supervisor (status 'diajukan') -- tahap Finance &
  // Owner sesudahnya murni sign-off, backend mengabaikan qty_disetujui di luar itu.
  const perluQty = (aksi === 'setujui' && permintaan.status === 'diajukan') || aksi === 'siapkan';
  const [qty, setQty] = useState(() =>
    Object.fromEntries(permintaan.items.map((i) => [i.item_id, String(Number(i[batasQty[aksi]] ?? 0))])),
  );
  const [alasan, setAlasan] = useState('');
  // Konversi satuan beli (2026-12-19): hanya utk bahan yg BELUM punya satuan_beli
  // di master -- diisi sekali saat gudang memproses pengadaan, tersimpan permanen.
  const [konversi, setKonversi] = useState({});

  const judul = aksi === 'setujui'
    ? (JUDUL_SETUJUI_PER_TAHAP[permintaan.status] || 'Setujui permintaan')
    : aksi === 'siapkan' ? 'Proses pengadaan bahan' : 'Tolak permintaan';

  const konfirmasi = () => {
    if (aksi === 'tolak') onKonfirmasi({ alasan });
    else if (aksi === 'siapkan') onKonfirmasi({ qty_disiapkan: qty, konversi });
    else onKonfirmasi({ [kunciQty[aksi]]: qty });
  };

  return (
    <div className="mt-2 rounded-lg border border-slate-200 bg-slate-50 p-3 space-y-2">
      <p className="text-xs font-bold text-slate-700">{judul}</p>

      {perluQty &&
        permintaan.items.map((i) => (
          <div key={i.id} className="space-y-1">
            <label className="flex items-center justify-between gap-2 text-xs text-slate-600">
              <span className="truncate">
                {i.item_nama}
                <span className="text-slate-400"> (maks {Number(i[batasQty[aksi]] ?? 0)} {i.satuan})</span>
              </span>
              <input
                type="number"
                min="0"
                step="any"
                value={qty[i.item_id]}
                onChange={(e) => setQty((prev) => ({ ...prev, [i.item_id]: e.target.value }))}
                className="w-24 rounded border border-slate-300 px-2 py-1 text-right text-xs"
              />
            </label>

            {aksi === 'siapkan' && (
              i.satuan_beli ? (
                <p className="text-[10px] text-slate-400 pl-1">
                  &asymp; {(Number(qty[i.item_id] || 0) / i.isi_per_satuan_beli).toFixed(2)} {i.satuan_beli}
                  {' '}(1 {i.satuan_beli} = {i.isi_per_satuan_beli} {i.satuan})
                </p>
              ) : (
                <div className="flex items-center gap-1.5 pl-1">
                  <input
                    type="text"
                    placeholder="Satuan beli (mis. roll, pack)"
                    value={konversi[i.item_id]?.satuan_beli || ''}
                    onChange={(e) => setKonversi((prev) => ({
                      ...prev, [i.item_id]: { ...prev[i.item_id], satuan_beli: e.target.value },
                    }))}
                    className="w-32 rounded border border-slate-300 px-2 py-1 text-[11px]"
                  />
                  <span className="text-[10px] text-slate-400">isi per satuan =</span>
                  <input
                    type="number"
                    min="0"
                    step="any"
                    placeholder={`jml ${i.satuan}`}
                    value={konversi[i.item_id]?.isi_per_satuan_beli || ''}
                    onChange={(e) => setKonversi((prev) => ({
                      ...prev, [i.item_id]: { ...prev[i.item_id], isi_per_satuan_beli: e.target.value },
                    }))}
                    className="w-20 rounded border border-slate-300 px-2 py-1 text-[11px]"
                  />
                  <span className="text-[10px] text-slate-400">{i.satuan}</span>
                </div>
              )
            )}
          </div>
        ))}

      {aksi === 'tolak' && (
        <textarea
          rows={2}
          value={alasan}
          onChange={(e) => setAlasan(e.target.value)}
          placeholder="Alasan penolakan (wajib)"
          className="w-full rounded border border-slate-300 px-2 py-1 text-xs"
        />
      )}

      <div className="flex justify-end gap-2 pt-1">
        <button type="button" onClick={onBatal} className="px-3 py-1 text-xs text-slate-600 hover:bg-slate-200 rounded">
          Batal
        </button>
        <button
          type="button"
          disabled={sibuk || (aksi === 'tolak' && !alasan.trim())}
          onClick={konfirmasi}
          className="px-3 py-1 text-xs font-bold text-white bg-blue-600 hover:bg-blue-700 disabled:opacity-50 rounded"
        >
          Konfirmasi
        </button>
      </div>
    </div>
  );
}
