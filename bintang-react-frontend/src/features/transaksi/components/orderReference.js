const CATEGORY_CODES = {
  'butuh-diproses': 'OPN',
  proses: 'OPN',
  review: 'OPN',
  draft: 'OPN',
  quotation: 'OPN',
  desain: 'OPN',
  ready: 'OPN',
  selesai: 'CMP',
  pengembalian: 'RTN',
  retur: 'RTN',
  dibatalkan: 'CNL',
  batal: 'CNL',
};

function rawOrderId(orderOrId) {
  const id = typeof orderOrId === 'object' ? orderOrId?.id : orderOrId;
  return String(id ?? '').replace(/^ORD-/i, '');
}

/** Ambil 4 karakter unik terakhir dari id asli (ORD-YYYYMMDD-XXXX) --
 * tanggalnya sudah tampil sendiri di kolom Tanggal, jadi tak perlu diulang. */
function shortSuffix(raw) {
  const parts = raw.split('-');
  return parts[parts.length - 1] || raw;
}

// Nomor baru (2026-12-15): ORD-<kode unit>-<DDMMYYYY>-<urutan>. Sudah ringkas dan unik, tampil utuh.
const NOMOR_BARU = /^\d{2}-\d{8}-\d{3,}$/;

export function formatOrderReference(orderOrId, category) {
  const raw = rawOrderId(orderOrId);
  if (!raw) return '';
  if (NOMOR_BARU.test(raw)) return `ORD-${raw}`;
  const code = CATEGORY_CODES[category] || 'ORDER';
  return `${code}-${shortSuffix(raw)}`;
}

export function normalizeOrderSearch(value) {
  const query = String(value ?? '').trim();
  // Terima alias lama (penuh "ORD-...-...") maupun format ringkas saat ini
  // ("CODE-XXXX") supaya nomor yang sudah terlanjur disalin/dibookmark tetap
  // ditemukan -- cukup ambil segmen terakhir untuk dicocokkan via icontains.
  const match = query.match(/^(?:ORD-)?(?:OPN|CMP|RTN|CNL|ORDER|PROSES|SELESAI|RETUR|BATAL)-(.+)$/i);
  return match ? match[1] : query;
}
