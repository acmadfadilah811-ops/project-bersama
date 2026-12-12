// Pelanggan sering menulis ukuran dalam cm (mis. 100x50) padahal kolomnya meter.
const BATAS_METER = 20; // sisi sebesar ini hampir pasti bukan meter
const SISI_CM_MINIMAL = 10; // kedua sisi >= ini: aman dibaca sebagai cm

/** Return {status:'cm', panjang, lebar, asal} bila diubah ke meter,
 * {status:'janggal'} bila besar tapi satuannya tidak jelas (mis. 30x1),
 * atau null bila ukuran wajar. */
export function normalisasiUkuran(panjang, lebar) {
  const p = Number(panjang) || 0;
  const l = Number(lebar) || 0;
  if (Math.max(p, l) < BATAS_METER) return null;
  if (Math.min(p, l) < SISI_CM_MINIMAL) return { status: 'janggal' };
  return { status: 'cm', panjang: p / 100, lebar: l / 100, asal: `${p}×${l} cm` };
}
