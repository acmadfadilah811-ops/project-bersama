import { Search } from 'lucide-react';

export default function OpnameAddProductModal(props) {
  const { addModalCategories, addModalCategory, addModalResults, addModalSearch, addModalSearching, addModalSelected, addModalTime, bulkAdding, handleBulkAdd, setAddModalCategory, setAddModalSearch, setAddModalTime, setShowAddProductModal, toggleAddModalSelect } = props;
  return (
        <div style={{ position: 'fixed', inset: 0, zIndex: 9999, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '20px' }}>
          <div onClick={() => setShowAddProductModal(false)} style={{ position: 'absolute', inset: 0, background: 'rgba(15, 23, 42, 0.4)', backdropFilter: 'blur(4px)' }}></div>
          <div style={{ position: 'relative', width: '100%', maxWidth: '640px', maxHeight: '85vh', background: '#ffffff', borderRadius: '12px', border: '1px solid #cbd5e1', boxShadow: '0 20px 25px -5px rgba(0,0,0,0.1)', overflow: 'hidden', margin: 'auto', display: 'flex', flexDirection: 'column' }}>
            <div style={{ padding: '16px 20px', borderBottom: '1px solid #cbd5e1', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <h3 style={{ fontSize: '15px', fontWeight: 'bold', color: '#1e293b', margin: 0 }}>Tambah Produk</h3>
              <div style={{ display: 'flex', gap: '8px' }}>
                <button onClick={() => setShowAddProductModal(false)} style={{ background: '#ffffff', border: '1px solid #cbd5e1', borderRadius: '6px', padding: '6px 16px', fontSize: '13px', fontWeight: '600', color: '#475569', cursor: 'pointer' }}>Batal</button>
                <button
                  onClick={handleBulkAdd}
                  disabled={addModalSelected.length === 0 || bulkAdding}
                  style={{ background: (addModalSelected.length === 0 || bulkAdding) ? '#86efac' : '#22c55e', border: 0, borderRadius: '6px', padding: '6px 16px', fontSize: '13px', fontWeight: 'bold', color: '#ffffff', cursor: (addModalSelected.length === 0 || bulkAdding) ? 'not-allowed' : 'pointer' }}
                >
                  {bulkAdding ? 'Menambah...' : `Tambah (${addModalSelected.length})`}
                </button>
              </div>
            </div>

            <div style={{ padding: '14px 20px', display: 'flex', gap: '10px', borderBottom: '1px solid #f1f5f9' }}>
              <div style={{ position: 'relative', width: '130px', flexShrink: 0 }}>
                <input type="time" step="1" value={addModalTime} onChange={(e) => setAddModalTime(e.target.value)} style={{ width: '100%', border: '1px solid #cbd5e1', borderRadius: '6px', padding: '8px 10px', fontSize: '13px', outline: 'none', boxSizing: 'border-box' }} />
              </div>
              <select value={addModalCategory} onChange={(e) => setAddModalCategory(e.target.value)} style={{ width: '160px', flexShrink: 0, border: '1px solid #cbd5e1', borderRadius: '6px', padding: '8px 10px', fontSize: '13px', outline: 'none', color: addModalCategory ? '#1e293b' : '#94a3b8' }}>
                <option value="">Kategori</option>
                {addModalCategories.map((c) => (
                  <option key={c.id} value={c.id}>{c.nama}</option>
                ))}
              </select>
              <div style={{ position: 'relative', flex: 1 }}>
                <Search size={14} style={{ position: 'absolute', left: '10px', top: '50%', transform: 'translateY(-50%)', color: '#94a3b8' }} />
                <input
                  type="text"
                  placeholder="Cari Produk / SKU / Barcode"
                  value={addModalSearch}
                  onChange={(e) => setAddModalSearch(e.target.value)}
                  style={{ width: '100%', border: '1px solid #cbd5e1', borderRadius: '6px', padding: '8px 10px 8px 32px', fontSize: '13px', outline: 'none', boxSizing: 'border-box' }}
                />
              </div>
            </div>

            <div style={{ padding: '10px 20px', background: '#eff6ff', color: '#1e3a8a', fontSize: '12px', borderBottom: '1px solid #f1f5f9' }}>
              ⓘ Maksimal 500 produk terpilih tiap penambahan
            </div>

            <div style={{ flex: 1, overflowY: 'auto', padding: '8px 20px 20px' }}>
              {addModalSearching ? (
                <div style={{ padding: '40px 0', textAlign: 'center', color: '#64748b', fontSize: '13px' }}>Mencari...</div>
              ) : addModalResults.length === 0 ? (
                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', padding: '40px 0' }}>
                  <span style={{ fontSize: '14px', color: '#64748b', marginTop: '16px', fontWeight: 'bold' }}>Belum ada produk</span>
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column' }}>
                  {addModalResults.map((p) => {
                    const checked = addModalSelected.some((sel) => sel.key === p.key);
                    return (
                      <label key={p.key} style={{ display: 'flex', alignItems: 'center', gap: '12px', padding: '10px 4px', borderBottom: '1px solid #f1f5f9', cursor: 'pointer' }}>
                        <input type="checkbox" checked={checked} onChange={() => toggleAddModalSelect(p)} />
                        <div style={{ flex: 1, minWidth: 0 }}>
                          <div style={{ fontSize: '13px', fontWeight: '600', color: '#1e293b', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{p.labelNama || p.nama}</div>
                          <div style={{ fontSize: '11px', color: '#94a3b8' }}>{p.sku ? `SKU: ${p.sku}` : 'Tanpa SKU'}</div>
                        </div>
                        <div style={{ fontSize: '12px', color: '#64748b', flexShrink: 0 }}>Stok: {p.qty_stok} {p.satuan}</div>
                      </label>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
        </div>
  );
}
