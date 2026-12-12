// Mencocokkan teks pesanan online ("Jenis Produk" + "Bahan") ke katalog, untuk
// hitung harga otomatis di nota kasir. Sengaja ketat: kalau bisa berarti lebih
// dari satu produk/varian, hasilnya null supaya kasir yang memilih.
const normal = (teks) => String(teks || '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
const kata = (teks) => normal(teks).split(' ').filter(Boolean);
const memuat = (label, dicari) => {
  const isi = new Set(kata(label));
  return dicari.length > 0 && dicari.every((k) => isi.has(k));
};

export function pilihVarian(product, dicari) {
  const varian = product.variants || [];
  if (varian.length === 0) return { variant: null };
  if (varian.length === 1) return { variant: varian[0] };
  const cocok = varian.filter((v) => memuat(`${product.nama} ${v.nama_varian}`, dicari));
  if (cocok.length === 1) return { variant: cocok[0] };
  // Teks pesanan hanya menyebut nama produk: pakai varian bawaan katalog bila ada.
  const bawaan = varian.find((v) => v.pilihan_default);
  return memuat(product.nama, dicari) && bawaan ? { variant: bawaan } : null;
}

export function cocokkanProdukPesanan(item, products) {
  const jenis = normal(item.jenis_produk);
  if (!jenis || jenis === 'umum') return null;
  const lengkap = normal(`${item.jenis_produk} ${item.bahan || ''}`);
  const dicari = kata(lengkap);

  let kandidat = products.filter((p) => normal(p.nama) === lengkap);
  if (kandidat.length === 0) {
    kandidat = products.filter((p) =>
      (p.variants?.length ? p.variants : [{ nama_varian: '' }]).some((v) => memuat(`${p.nama} ${v.nama_varian}`, dicari)),
    );
  }
  if (kandidat.length !== 1) return null;
  const hasil = pilihVarian(kandidat[0], dicari);
  return hasil ? { product: kandidat[0], variant: hasil.variant } : null;
}
