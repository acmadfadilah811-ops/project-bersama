import { X, UserCheck, Ruler, Clipboard, Link2, AlertCircle, StickyNote, Palette, History } from 'lucide-react';
import DeadlineBadge from '../DeadlineBadge';

/**
 * Rincian order dari Antrean Global -- hanya baca. Staff bisa melihat isi
 * order (produk, ukuran, bahan, finishing, catatan CS, catatan order, file
 * pelanggan, catatan tahap sebelumnya) SEBELUM memutuskan mengklaim.
 *
 * Sengaja TIDAK menampilkan harga/diskon/biaya (ada di `detail` item, tapi
 * bukan urusan staff produksi).
 */

const parseDetail = (detail) => {
  if (!detail) return [];
  try {
    const arr = typeof detail === 'string' ? JSON.parse(detail) : detail;
    return Array.isArray(arr) ? arr : [];
  } catch {
    return [];
  }
};

const getKonsepDesain = (rows) => {
  const found = rows.find((d) => d && (d.key === 'Konsep Desain' || d.key === 'konsep_desain'));
  return found && found.value && typeof found.value === 'object' ? found.value : null;
};

// Finishing/catatan finishing per baris spesifikasi (bukan baris Konsep Desain).
const getSpesifikasi = (rows) =>
  rows.filter((d) => d && !d.key && (d.finishing || d.catatan));

const Baris = ({ label, children }) => (
  <div className="flex gap-2 text-[11px]">
    <span className="w-24 shrink-0 font-extrabold text-slate-400 uppercase tracking-wide text-[9.5px] pt-0.5">{label}</span>
    <span className="font-semibold text-slate-800 min-w-0 break-words whitespace-pre-wrap">{children}</span>
  </div>
);

function ItemRincian({ job }) {
  const item = job.order_item_detail || {};
  const rows = parseDetail(item.detail);
  const konsep = getKonsepDesain(rows);
  const spesifikasi = getSpesifikasi(rows);
  const ukuran =
    parseFloat(item.panjang) > 0 && parseFloat(item.lebar) > 0
      ? `${parseFloat(item.panjang)} x ${parseFloat(item.lebar)} m`
      : null;
  const catatanSebelumnya = (Array.isArray(job.catatan_staff) ? job.catatan_staff : [])
    .filter((r) => r && (r.keterangan || r.catatan))
    .filter((r) => !(typeof r.keterangan === 'string' && r.keterangan.startsWith('--- Dari Divisi:')));

  return (
    <div className="px-4 py-3 space-y-2">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 min-w-0">
          <span className="text-[8px] bg-slate-200 text-slate-700 font-extrabold px-1 py-0.5 rounded uppercase tracking-wider shrink-0">
            {job.tahap_nama}
          </span>
          <span className="text-[13px] font-extrabold text-slate-800 break-words">{item.jenis_produk || 'Produk'}</span>
        </div>
        <span className="text-[11px] font-black text-slate-600 shrink-0">{item.qty || 1}x</span>
      </div>

      <div className="space-y-1">
        {ukuran && <Baris label="Ukuran"><span className="inline-flex items-center gap-1"><Ruler size={11} className="text-slate-400" />{ukuran}</span></Baris>}
        {item.bahan && <Baris label="Bahan"><span className="inline-flex items-center gap-1"><Clipboard size={11} className="text-slate-400" />{item.bahan}</span></Baris>}
        {item.estimasi && item.estimasi !== '-' && <Baris label="Estimasi">{item.estimasi}</Baris>}
        <Baris label="Deadline"><DeadlineBadge deadline={job.deadline} jam={job.deadline_jam} /></Baris>
        {item.desain_susulan && (
          <Baris label="File desain"><span className="text-amber-700">Dikirim susulan oleh pelanggan</span></Baris>
        )}
        {item.gdrive_customer_link && (
          <Baris label="File pelanggan">
            <a
              href={item.gdrive_customer_link}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-indigo-600 hover:underline"
            >
              <Link2 size={11} /> Buka link file
            </a>
          </Baris>
        )}
        {spesifikasi.map((s, i) => (
          <Baris key={i} label={spesifikasi.length > 1 ? `Finishing ${i + 1}` : 'Finishing'}>
            {s.finishing || '-'}
            {s.catatan ? <span className="block text-slate-500 font-medium">Catatan: {s.catatan}</span> : null}
          </Baris>
        ))}
      </div>

      {item.keterangan_detail && (
        <div className="flex items-start gap-1.5 px-2 py-1.5 bg-amber-50 text-amber-900 rounded-lg text-[11px] font-semibold whitespace-pre-wrap break-words">
          <AlertCircle size={13} className="text-amber-500 shrink-0 mt-px" />
          <div><span className="block text-[9.5px] font-extrabold uppercase text-amber-600">Catatan CS</span>{item.keterangan_detail}</div>
        </div>
      )}

      {konsep && (
        <div className="px-2 py-1.5 bg-indigo-50 rounded-lg space-y-0.5 text-[11px]">
          <span className="flex items-center gap-1 text-[9.5px] font-extrabold uppercase text-indigo-600"><Palette size={11} /> Konsep desain</span>
          {konsep.tulisan && <div><b>Tulisan:</b> <span className="whitespace-pre-wrap">{konsep.tulisan}</span></div>}
          {konsep.warna_dominan && <div><b>Warna dominan:</b> {konsep.warna_dominan}</div>}
          {konsep.logo_foto && <div><b>Logo / foto:</b> {konsep.logo_foto}</div>}
          {konsep.bentuk && <div><b>Bentuk / layout:</b> {konsep.bentuk}</div>}
        </div>
      )}

      {catatanSebelumnya.length > 0 && (
        <div className="px-2 py-1.5 bg-slate-50 border border-slate-200 rounded-lg text-[11px] space-y-0.5">
          <span className="flex items-center gap-1 text-[9.5px] font-extrabold uppercase text-slate-500"><History size={11} /> Catatan dari tahap sebelumnya</span>
          {catatanSebelumnya.map((r, i) => (
            <div key={i} className="text-slate-700">
              {r.keterangan}{r.jumlah ? ` — ${r.jumlah} ${r.satuan || ''}` : ''}{r.catatan ? ` (${r.catatan})` : ''}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function JobRincianModal({ grup, onClose, onClaim }) {
  if (!grup) return null;
  const catatanOrder = grup.jobs.map((j) => j.catatan_order).find(Boolean);

  return (
    <div
      className="fixed inset-0 z-[9999] flex items-center justify-center p-4 bg-slate-900/50"
      onClick={onClose}
    >
      <div
        className="w-full max-w-lg max-h-[90vh] flex flex-col bg-white rounded-xl shadow-xl border border-slate-200"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-label="Rincian order"
      >
        <div className="flex items-start justify-between gap-2 px-4 py-3 border-b border-slate-100">
          <div className="min-w-0">
            <div className="flex items-center gap-1.5">
              <span className={`text-[8px] font-extrabold px-1.5 py-0.5 rounded uppercase tracking-wider ${grup.sumber === 'pos' ? 'bg-blue-100 text-blue-700' : 'bg-emerald-100 text-emerald-700'}`}>
                {grup.sumber === 'pos' ? 'POS' : 'Order'}
              </span>
              <h3 className="text-sm font-extrabold text-slate-800 truncate">{grup.pelangganNama || 'Pelanggan'}</h3>
            </div>
            <p className="text-[10px] text-slate-400 font-mono truncate">#{grup.nomorSumber}</p>
          </div>
          <button type="button" onClick={onClose} className="p-1 rounded-md text-slate-400 hover:bg-slate-100 cursor-pointer border-none bg-transparent" aria-label="Tutup">
            <X size={16} />
          </button>
        </div>

        <div className="overflow-y-auto divide-y divide-slate-100">
          {catatanOrder && (
            <div className="px-4 py-3">
              <div className="flex items-start gap-1.5 px-2 py-1.5 bg-amber-50 text-amber-900 rounded-lg text-[11px] font-semibold whitespace-pre-wrap break-words">
                <StickyNote size={13} className="text-amber-500 shrink-0 mt-px" />
                <div><span className="block text-[9.5px] font-extrabold uppercase text-amber-600">Catatan pesanan</span>{catatanOrder}</div>
              </div>
            </div>
          )}
          {grup.jobs.map((job) => <ItemRincian key={job.id} job={job} />)}
        </div>

        <div className="flex items-center justify-end gap-2 px-4 py-3 border-t border-slate-100 bg-slate-50 rounded-b-xl">
          <button type="button" onClick={onClose} className="px-3 py-1.5 rounded-md border border-slate-200 bg-white text-[11px] font-bold text-slate-600 hover:bg-slate-50 cursor-pointer">
            Tutup
          </button>
          {onClaim && (
            <button
              type="button"
              onClick={() => { onClaim(grup.jobs.map((j) => j.id)); onClose(); }}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-indigo-600 hover:bg-indigo-500 text-white text-[11px] font-bold cursor-pointer border-none"
            >
              <UserCheck size={13} />
              {grup.jobs.length > 1 ? `Klaim Semua (${grup.jobs.length} Item)` : 'Klaim Pekerjaan'}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
