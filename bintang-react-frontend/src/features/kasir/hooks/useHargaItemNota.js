import { useEffect } from 'react';
import { fetchHargaKatalog } from '../utils/orderCatalogPricing';
import { cocokkanProdukPesanan, pilihVarian } from '../utils/cocokkanProdukPesanan';
import { normalisasiUkuran } from '../utils/ukuranPesanan';

const hargaPertamaValid = (...kandidat) =>
  kandidat.map(Number).find((nilai) => Number.isFinite(nilai) && nilai > 0) ?? 0;

// Item pesanan online yang masih Rp 0 dan bisa dicoba dihitung otomatis.
const perluDihitung = (item) =>
  !item.hargaOtomatis && !(Number(item.harga_satuan) > 0) && !item.paket && !String(item.id).startsWith('new-');

/** Perhitungan harga item nota antrean: otomatis saat nota dibuka, serta saat
 * kasir mengganti produk/varian/paket/ukuran. Harga otomatis hanya mengisi form;
 * baru tersimpan (dan terlihat di luar kasir) kalau kasir menyimpan nota. */
export default function useHargaItemNota({ editItems, setEditItems, products, packages, nomorWa }) {
  const ubahBaris = (index, perubahan) =>
    setEditItems((prev) => prev.map((item, i) => (i === index ? { ...item, ...perubahan } : item)));

  const hitung = (product, variant, { qty, panjang, lebar }) =>
    fetchHargaKatalog(product.id, {
      variantId: variant?.id,
      qty,
      panjang,
      lebar,
      // P x L yang diisi selalu jadi pengali harga, apa pun price_type produknya.
      paksaPerM2: product.price_type !== 'per_m2' && panjang > 0 && lebar > 0,
      nomorWa,
    });

  useEffect(() => {
    if (products.length === 0) return;
    const target = editItems.filter(perluDihitung);
    if (target.length === 0) return;
    // Ukuran cm diubah ke meter dulu (hanya di form; kasir diberi label untuk memeriksa).
    const siap = new Map(
      target.map((item) => {
        const ukuran = normalisasiUkuran(item.panjang, item.lebar);
        const ubahan =
          ukuran?.status === 'cm'
            ? { panjang: ukuran.panjang, lebar: ukuran.lebar, ukuranAsal: ukuran.asal }
            : {};
        return [item.id, { ...item, ...ubahan, hargaOtomatis: 'proses', ukuranJanggal: ukuran?.status === 'janggal' }];
      }),
    );
    setEditItems((prev) => prev.map((i) => siap.get(i.id) || i));

    siap.forEach(async (item) => {
      let isi = { hargaOtomatis: 'gagal' };
      try {
        let cocok = null;
        if (item.product) {
          const product = products.find((p) => String(p.id) === String(item.product));
          const varian = product?.variants?.find((v) => String(v.id) === String(item.variant));
          const pilihan = varian ? { variant: varian } : product && pilihVarian(product, []);
          const bawaan = product?.variants?.find((v) => v.pilihan_default);
          if (product) cocok = { product, variant: pilihan ? pilihan.variant : bawaan };
        } else {
          cocok = cocokkanProdukPesanan(item, products);
        }
        // Produk per meter tanpa ukuran tidak ditebak (1x1 akan menyesatkan).
        const tanpaUkuran = cocok?.product.price_type === 'per_m2' && !(item.panjang > 0 && item.lebar > 0);
        if (item.ukuranJanggal) {
          isi = { hargaOtomatis: 'ukuran' };
        } else if (cocok && !tanpaUkuran) {
          const harga = await hitung(cocok.product, cocok.variant, item);
          if (Number(harga) > 0) {
            isi = {
              hargaOtomatis: 'ok',
              product: cocok.product.id,
              variant: cocok.variant?.id || null,
              harga_satuan: harga,
            };
          }
        }
      } catch (err) {
        console.error('[useHargaItemNota] Gagal hitung otomatis:', err);
      }
      // Jangan menimpa kalau kasir sudah mengisi/mengganti sendiri selama menunggu.
      setEditItems((prev) =>
        prev.map((i) =>
          i.id === item.id && i.hargaOtomatis === 'proses' && i.product === item.product && !(Number(i.harga_satuan) > 0)
            ? { ...i, ...isi }
            : i,
        ),
      );
    });
    // hitung/setEditItems stabil secara perilaku; pemicu cukup isi nota & katalog.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [editItems, products]);

  const handlePackageChange = (index, packageId) => {
    const paket = packages.find((item) => String(item.id) === String(packageId));
    if (!paket) {
      ubahBaris(index, { paket: null });
      return;
    }
    ubahBaris(index, {
      paket: paket.id,
      product: null,
      variant: null,
      jenis_produk: paket.nama,
      harga_satuan: hargaPertamaValid(paket.harga_jual_online, paket.harga_jual_offline),
      panjang: 0,
      lebar: 0,
    });
  };

  const handleProductChange = async (index, productId) => {
    const product = products.find((item) => String(item.id) === String(productId));
    if (!product) {
      ubahBaris(index, { product: null, variant: null });
      return;
    }
    const variant = (product.variants || []).find((item) => item.pilihan_default) || product.variants?.[0];
    const current = editItems[index]; // P x L lama dipertahankan (ganti produk tanpa hilang ukuran)
    const perM2 = product.price_type === 'per_m2';
    const panjang = current.panjang || (perM2 ? 1 : 0);
    const lebar = current.lebar || (perM2 ? 1 : 0);

    let hargaSatuan = 0;
    try {
      hargaSatuan = await hitung(product, variant, { qty: current.qty || 1, panjang, lebar });
    } catch (err) {
      console.error('[useHargaItemNota] Gagal hitung harga produk:', err);
    }
    ubahBaris(index, {
      product: product.id,
      variant: variant?.id || null,
      paket: null,
      jenis_produk: variant ? `${product.nama} - ${variant.nama_varian}` : product.nama,
      harga_satuan: hargaSatuan,
      panjang,
      lebar,
      hargaOtomatis: 'manual',
    });
  };

  const handleVariantChange = async (index, variantId) => {
    const current = editItems[index];
    const product = products.find((item) => String(item.id) === String(current.product));
    const variant = product?.variants?.find((item) => String(item.id) === String(variantId));
    if (!product || !variant) return;

    let hargaSatuan = current.harga_satuan || 0;
    try {
      hargaSatuan = await hitung(product, variant, current);
    } catch (err) {
      console.error('[useHargaItemNota] Gagal hitung harga varian:', err);
    }
    ubahBaris(index, {
      variant: variant.id,
      jenis_produk: `${product.nama} - ${variant.nama_varian}`,
      harga_satuan: hargaSatuan,
      hargaOtomatis: 'manual',
    });
  };

  // onBlur P x L / Qty -- hitung ulang harga, apa pun price_type produknya.
  const recalculateHargaKatalog = async (index) => {
    const current = editItems[index];
    const product = products.find((item) => String(item.id) === String(current?.product));
    if (!product) return;
    try {
      const hargaSatuan = await hitung(product, { id: current.variant }, current);
      ubahBaris(index, { harga_satuan: hargaSatuan });
    } catch (err) {
      // Ukuran tidak valid, dsb -- biarkan kasir isi manual, jangan timpa diam-diam.
      console.error('[useHargaItemNota] Gagal hitung ulang harga:', err);
    }
  };

  return { handlePackageChange, handleProductChange, handleVariantChange, recalculateHargaKatalog };
}
